"""Testes automatizados de governança, ETL, LGPD, SQL e cache — Pesca ICRJ Analytics."""

from __future__ import annotations

import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import httpx

from src.analytics.stats_engine import (
    classify_reel_quadrant,
    detect_reach_anomalies_stl,
    empirical_bayes_shrinkage,
    iqr_stats,
)
from src.api.cache import FileFingerprintCache
from src.api.services import _load_catalog, build_overview
from src.config import Settings
from src.db.schema import get_connection, init_warehouse
from src.ingest.client import (
    MetaGraphClient,
    MetaTokenExpiredError,
    RunStats,
    extract_total_value,
    parse_buc_header,
    parse_meta_timestamp,
)
from src.ingest.repository import (
    fetch_own_recent_media_for_benchmark,
    persist_media_pipeline_batch,
    scrub_existing_comments_lgpd,
    upsert_account,
    upsert_stories_batch,
    upsert_window_summary,
)
from src.ingest.stories_seed import seed_stories_from_csv
from src.transform.classifier import (
    audit_profile_seo,
    classify_media,
    count_hashtags,
    find_generic_hashtags,
    has_conversation_prompt,
)
from src.transform.lgpd import hash_author_lgpd, scrub_comment_lgpd
from src.transform.nlp import classify_comment_intent, tokenize_clean
from src.transform.strategy_playbook import resolve_account_tier


class TransformAndLgpdTests(unittest.TestCase):
    def test_count_hashtags_ignores_bare_hash(self) -> None:
        self.assertEqual(count_hashtags("Torneio #1 #PescaICRJ #Marlim # ##"), 3)
        self.assertEqual(count_hashtags(None), 0)

    def test_lgpd_hashing_and_scrubbing(self) -> None:
        h1 = hash_author_lgpd({"from": {"id": "123", "username": "Maria"}}, "c1")
        h2 = hash_author_lgpd({"from": {"id": "123", "username": "maria"}}, "c1")
        self.assertEqual(len(h1), 64)
        self.assertEqual(h1, h2)

        text = "Fala @pesca.icrj e @joao.silva meu email e a@b.com CPF 123.456.789-00"
        scrubbed, changed, has_friend = scrub_comment_lgpd(text)
        self.assertTrue(changed)
        self.assertTrue(has_friend)
        assert scrubbed is not None
        self.assertIn("@pesca.icrj", scrubbed)
        self.assertNotIn("@joao.silva", scrubbed)
        self.assertIn("[MENTION_LGPD]", scrubbed)
        self.assertIn("[EMAIL_LGPD]", scrubbed)
        self.assertIn("[CPF_LGPD]", scrubbed)

    def test_nlp_intent_and_tokens(self) -> None:
        self.assertEqual(
            classify_comment_intent("Onde faço a inscrição do torneio?"),
            "Duvida_Regulamento_Inscricao",
        )
        self.assertEqual(
            classify_comment_intent("Bora pescar marlim em Cabo Frio!"),
            "Especie_Tecnica",
        )
        self.assertEqual(
            classify_comment_intent("[MENTION_LGPD] olha isso", has_friend_mention_flag=True),
            "Marcacao_Amigos",
        )
        tokens = tokenize_clean("Parabéns @amigo [EMAIL_LGPD] pesca oceânica no mar!")
        self.assertIn("pesca", tokens)
        self.assertIn("oceanica", tokens)
        self.assertNotIn("amigo", tokens)

    def test_classifier_and_profile_seo(self) -> None:
        res = classify_media(
            caption="Abertura do Torneio Marlin Rio no ICRJ! #pesca #icrj #marlin",
            media_product_type="REELS",
            owner_username="pesca.icrj",
        )
        self.assertEqual(res.editorial_pillar, "1_competicoes_alto_mar")
        self.assertEqual(res.fishing_modality, "Oceanica")
        self.assertEqual(res.hashtag_count, 3)
        self.assertFalse(res.is_external_collab)
        self.assertGreaterEqual(res.seo_score, 60)

        audit = audit_profile_seo(
            name="Pesca Esportiva | ICRJ — Rio de Janeiro",
            biography=(
                "Desde 1934 | Oceânica, Costeira, Open 25, Cais, Submarina | "
                "Urca e Cabo Frio | Inscrições no link"
            ),
            website="https://pescaicrj.com",
        )
        self.assertEqual(audit["score_pct"], 100.0)
        self.assertEqual(audit["total_checks"], 7)

        self.assertEqual(
            find_generic_hashtags("Teste #reels #PescaICRJ #Explore"),
            ["#reels", "#Explore"],
        )
        self.assertTrue(has_conversation_prompt("Qual sua espécie favorita no RJ?"))
        self.assertFalse(has_conversation_prompt("Resultado oficial da 1a etapa."))
        self.assertEqual(resolve_account_tier(3200)["tier"], "1K – 5K")
        self.assertEqual(resolve_account_tier(75000)["tier"], "50K – 100K")


class MetaClientTests(unittest.TestCase):
    def test_parse_buc_and_values(self) -> None:
        raw = (
            '{"12345": [{"type": "instagram", "call_count": 12, '
            '"total_cputime": 8, "total_time": 4}]}'
        )
        entries = parse_buc_header(raw)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].max_pct, 12)
        self.assertEqual(extract_total_value({"total_value": {"value": 42}}), 42)
        self.assertEqual(extract_total_value({"values": [{"value": 15}]}), 15)

        utc_dt, brt_dt = parse_meta_timestamp("2026-12-01T15:00:00+0000")
        assert utc_dt is not None and brt_dt is not None
        self.assertEqual(utc_dt.hour, 15)
        self.assertEqual(brt_dt.hour, 12)

    def test_error_190_aborts_immediately_without_retry(self) -> None:
        settings = Settings(
            meta_api_version="v27.0",
            ig_user_id="999",
            ig_access_token="secret-token-xyz",  # type: ignore[arg-type]
        )
        stats = RunStats()
        req = httpx.Request("GET", "https://graph.facebook.com/v27.0/999")
        resp = httpx.Response(
            status_code=400,
            json={"error": {"code": 190, "message": "Invalid OAuth secret-token-xyz"}},
            request=req,
        )
        with (
            MetaGraphClient(settings, stats) as client,
            patch.object(client._client, "get", return_value=resp) as mock_get,
        ):
            with self.assertRaises(MetaTokenExpiredError) as ctx:
                client.get_json("/999")
            self.assertEqual(mock_get.call_count, 1)
            self.assertNotIn("secret-token-xyz", str(ctx.exception))
            self.assertIn("[REDACTED]", str(ctx.exception))


class WarehouseAndServicesTests(unittest.TestCase):
    def test_snapshot_dedup_window_limit_and_story_seed_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            db_path = tmp / "test_warehouse.duckdb"
            init_warehouse(db_path)

            now_utc = datetime(2026, 12, 2, 12, 0, tzinfo=UTC).replace(tzinfo=None)
            with get_connection(db_path, read_only=False) as conn:
                sk = upsert_account(
                    conn,
                    ig_user_id="100",
                    username="pesca.icrj",
                    name="Pesca ICRJ",
                    biography="Bio",
                    website="https://pescaicrj.com",
                    followers_count=3000,
                    follows_count=200,
                    media_count=10,
                    updated_at_utc=now_utc,
                )

                # Insere 4 janelas de 30d; API deve somar apenas as 3 mais recentes!
                for idx, end_key in enumerate((20260901, 20261001, 20261101, 20261201), start=1):
                    upsert_window_summary(
                        conn,
                        (
                            sk, end_key, 30, now_utc, now_utc,
                            1000 * idx, 2000 * idx, 100, 150, 20, 5, 15, 3,
                            400, 600, 100, 100, 100, 100, 200, 200, 200, 200,
                        ),
                    )

                # Insere 1 mídia com 2 snapshots distintos em fact_media_performance_cohort
                persist_media_pipeline_batch(
                    conn,
                    media_updates=[],
                    media_inserts=[
                        (
                            1, "m1", "pesca.icrj", False, "VIDEO", "REELS",
                            now_utc, now_utc, "ORIGINAL_SOUND", 3, False, True,
                            1, True, 85, "1_competicoes_alto_mar", "Oceanica",
                            "Torneio #pesca", "https://instagram.com/p/1",
                        )
                    ],
                    cohort_rows=[
                        (
                            1, 20261201, "D+1", 1, 500, 400, 30, 2, 5, 4, 0,
                            1, 2, 9500, 100000, 55.0, 500, 30, 2, 0,
                        ),
                        (
                            1, 20261202, "D+7", 7, 1200, 900, 80, 10, 15, 12, 1,
                            4, 8, 10500, 250000, 48.0, 1200, 80, 10, 0,
                        ),
                    ],
                    comment_rows=[
                        ("c1", 1, "a" * 64, "Parabéns @amigo", False, False, 1, now_utc),
                    ],
                )

                # Scrub retroativo deve sanitizar 1 vez e na 2ª retornar 0!
                self.assertEqual(scrub_existing_comments_lgpd(conn), 1)
                self.assertEqual(scrub_existing_comments_lgpd(conn), 0)

                # Benchmark próprio não deve duplicar m1
                own_recent = fetch_own_recent_media_for_benchmark(conn, limit=12)
                self.assertEqual(len(own_recent), 1)
                self.assertEqual(own_recent[0][2], 80)  # likes do snapshot mais recente

                # Story enriquecido pela API com navegação
                upsert_stories_batch(
                    conn,
                    [("st1", now_utc, 100, 90, 5, 1, 2, 3, 20, 10, 4, 3, 2, 1, False)],
                )

            # Seed CSV sobre o mesmo story_id NÃO deve apagar tap_back/tap_exit!
            raw_dir = tmp / "raw"
            raw_dir.mkdir()
            (raw_dir / "stories.csv").write_text(
                "Post ID,Publish time,Post type,Duration (sec),Views,Reach,Likes,Shares,Replies,"
                "Profile visits,Sticker taps,Navigation,Link clicks,Follows,Data comment\n"
                "st1,12/02/2026 09:00,IG story,15,110,95,6,1,2,3,4,22,1,1,\n",
                encoding="utf-8",
            )
            seed_stories_from_csv(raw_dir=raw_dir, db_path=db_path)

            with get_connection(db_path, read_only=True) as conn:
                nav_row = conn.execute(
                    "SELECT duration_sec, tap_back, tap_exit "
                    "FROM fact_story_insights WHERE story_media_id = 'st1'"
                ).fetchone()
                self.assertEqual(nav_row, (15, 4, 3))

                _, catalog = _load_catalog(conn)
                self.assertEqual(len(catalog), 1)
                self.assertEqual(catalog[0]["reach"], 900)

            overview = build_overview(db_path)
            self.assertEqual(len(overview["snapshots"]), 3)
            self.assertEqual(overview["summary_90d"]["total_reach"], 2000 + 3000 + 4000)

    def test_fingerprint_cache_invalidates_on_change(self) -> None:
        cache = FileFingerprintCache()
        calls = 0
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "file.txt"
            target.write_text("v1", encoding="utf-8")

            def _compute() -> int:
                nonlocal calls
                calls += 1
                return calls

            self.assertEqual(cache.get_or_compute("k", (target,), _compute), 1)
            self.assertEqual(cache.get_or_compute("k", (target,), _compute), 1)
            target.write_text("v2-longer", encoding="utf-8")
            self.assertEqual(cache.get_or_compute("k", (target,), _compute), 2)


class StatsEngineTests(unittest.TestCase):
    def test_quadrants_iqr_eb_and_stl(self) -> None:
        q = classify_reel_quadrant(45.0, 10.2)
        assert q is not None
        self.assertEqual(q["code"], "Q1_VENCEDOR")

        iqr = iqr_stats([10, 20, 30, 40, 50, None])
        self.assertEqual(iqr["n"], 5)
        self.assertEqual(iqr["median"], 30.0)

        eb = empirical_bayes_shrinkage({"A": [5.0, 6.0, 7.0], "B": [20.0]})
        self.assertLess(eb["B"]["eb_estimate"], 20.0)

        stl = detect_reach_anomalies_stl(
            [
                {"date_key": 20261100 + i, "full_date": f"2026-11-{i:02d}", "reach": 100}
                for i in range(1, 16)
            ]
        )
        self.assertEqual(len(stl["series"]), 15)


if __name__ == "__main__":
    unittest.main()
