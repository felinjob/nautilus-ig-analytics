"""Serviços de consulta read-only e computação analítica da API Pesca ICRJ."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from typing import Any
from zoneinfo import ZoneInfo

import duckdb

from src.analytics.stats_engine import (
    REEL_QUADRANT_META,
    classify_reel_quadrant,
    compute_frozen_baseline_90d,
    detect_reach_anomalies_stl,
    empirical_bayes_shrinkage,
    estimate_confounder_regression,
    estimate_historical_followers_map,
    evidence_tier,
    iqr_stats,
    kruskal_wallis_groups,
    mann_whitney_bootstrap_ci,
)
from src.api.cache import FileFingerprintCache, open_readonly_with_retry
from src.config import MONOREPO_ROOT
from src.transform.classifier import (
    audit_profile_seo,
    find_generic_hashtags,
    has_conversation_prompt,
)
from src.transform.nlp import INTENT_ORDER, classify_comment_intent, tokenize_clean
from src.transform.strategy_playbook import (
    GOVERNANCE_CADENCE_2026,
    MONTHLY_CALENDAR_ICRJ,
    TOURNAMENT_10_DAY_PLAYBOOK,
    resolve_account_tier,
)

INSIGHTS_MD_PATH = MONOREPO_ROOT / "data" / "warehouse" / "insights_semana.md"
BRT_TZ = ZoneInfo("America/Sao_Paulo")

PILLAR_TARGETS: tuple[tuple[str, str, float], ...] = (
    ("1_competicoes_alto_mar", "Competições & Alto-Mar", 30.0),
    ("2_gente_tradicao_geracoes", "Gente, Tradição & Gerações", 25.0),
    ("3_ciencia_conservacao_legislacao", "Ciência, Conservação & Defesos", 20.0),
    ("4_tecnica_tralha_bastidores", "Técnica, Tralha & Bastidores", 15.0),
    ("5_comunidade_servico_social", "Comunidade, Serviço & Social", 10.0),
)

DURATION_ORDER: tuple[str, ...] = (
    "Estático (0s)",
    "Curto (1-15s)",
    "Médio (16-30s)",
    "Longo (31-60s)",
)

LATEST_3_WINDOWS_30D_SQL = """
WITH latest_30d AS (
    SELECT
        window_end_date_key, window_days,
        reach, views, accounts_engaged, total_interactions,
        follows, unfollows, delta_followers, profile_links_taps,
        reach_follower, reach_non_follower,
        reach_reels, reach_carousel, reach_post, reach_story,
        views_reels, views_carousel, views_post, views_story
    FROM fact_account_window_summary
    WHERE window_days = 30
    ORDER BY window_end_date_key DESC
    LIMIT 3
)
SELECT
    w.window_end_date_key, d.full_date, w.window_days,
    w.reach, w.views, w.accounts_engaged, w.total_interactions,
    w.follows, w.unfollows, w.delta_followers, w.profile_links_taps,
    w.reach_follower, w.reach_non_follower,
    w.reach_reels, w.reach_carousel, w.reach_post, w.reach_story,
    w.views_reels, w.views_carousel, w.views_post, w.views_story
FROM latest_30d w
LEFT JOIN dim_date d ON w.window_end_date_key = d.date_key
ORDER BY w.window_end_date_key ASC
"""

api_cache = FileFingerprintCache()


def _safe_median(values: list[float | int | None]) -> float | None:
    clean = [float(v) for v in values if v is not None]
    if not clean:
        return None
    return round(float(median(clean)), 2)


def _safe_mean(values: list[float | int | None]) -> float | None:
    clean = [float(v) for v in values if v is not None]
    if not clean:
        return None
    return round(sum(clean) / len(clean), 3)


def _iso_or_none(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return str(value.isoformat())
    return str(value)


def _bucket_duration(sec: int | None) -> str:
    if sec is None or sec == 0:
        return "Estático (0s)"
    if sec <= 15:
        return "Curto (1-15s)"
    if sec <= 30:
        return "Médio (16-30s)"
    return "Longo (31-60s)"


def _pack_demographics(
    week_key: str | None,
    rows: list[tuple[Any, Any, Any]],
) -> dict[str, Any]:
    age_list: list[dict[str, Any]] = []
    gender_list: list[dict[str, Any]] = []
    city_list: list[dict[str, Any]] = []
    country_list: list[dict[str, Any]] = []
    for dim_type, dim_val, cnt in rows:
        entry = {"label": str(dim_val), "count": int(cnt)}
        if dim_type == "age":
            age_list.append(entry)
        elif dim_type == "gender":
            gender_list.append(entry)
        elif dim_type == "city":
            city_list.append(entry)
        elif dim_type == "country":
            country_list.append(entry)

    age_list.sort(key=lambda item: item["label"])
    for group in (age_list, gender_list, city_list):
        total = sum(item["count"] for item in group) or 1
        for item in group:
            item["share_pct"] = round(item["count"] / total * 100.0, 1)

    return {
        "week_key": week_key,
        "age": age_list,
        "gender": gender_list,
        "top_cities": city_list[:10],
        "top_countries": country_list[:10],
    }


def _aggregate_group_medians(
    items: list[dict[str, Any]],
    eb_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    mature_items = [m for m in items if m["is_mature"]]
    own = [m for m in mature_items if not m["is_external_collab"] and (m["reach"] or 0) > 0]
    er_fol_vals = [
        m["er_follower_calibrated_pct"]
        for m in mature_items
        if m["er_follower_calibrated_pct"] is not None
    ]
    er_reach_iqr = iqr_stats([m["er_reach_pct"] for m in own])
    reach_iqr = iqr_stats([m["reach"] for m in own])
    return {
        "posts_all": len(items),
        "own_posts": len(own),
        "evidence_tier": evidence_tier(len(own)),
        "med_reach": reach_iqr["median"],
        "q1_reach": reach_iqr["q1"],
        "q3_reach": reach_iqr["q3"],
        "med_views": _safe_median([m["views"] for m in own]),
        "med_likes": _safe_median([m["likes"] for m in own]),
        "med_comments": _safe_median([m["comments"] for m in own]),
        "med_shares": _safe_median([m["shares"] for m in own]),
        "med_saved": _safe_median([m["saved"] for m in own]),
        "med_reposts": _safe_median([m["reposts"] for m in own]),
        "med_er_reach_pct": er_reach_iqr["median"],
        "q1_er_reach_pct": er_reach_iqr["q1"],
        "q3_er_reach_pct": er_reach_iqr["q3"],
        "iqr_er_reach_pct": er_reach_iqr["iqr"],
        "eb_er_reach_pct": eb_info["eb_estimate"] if eb_info else er_reach_iqr["median"],
        "shrinkage_b": eb_info["shrinkage_b"] if eb_info else None,
        "med_er_follower_pct": _safe_median(er_fol_vals),
        "med_sends_per_reach_pct": _safe_median([m["sends_per_reach_pct"] for m in own]),
        "med_save_rate_pct": _safe_median([m["save_rate_pct"] for m in own]),
        "med_seo_score": _safe_median([m["seo_score"] for m in items]),
    }


def _load_catalog(conn: duckdb.DuckDBPyConnection) -> tuple[int, list[dict[str, Any]]]:
    """Carrega catálogo deduplicado usando apenas o snapshot mais recente de cada mídia."""
    fol_row = conn.execute(
        "SELECT followers_count FROM dim_account ORDER BY updated_at DESC LIMIT 1"
    ).fetchone()
    followers_count = int(fol_row[0] or 0) if fol_row else 0

    delta_row = conn.execute(
        """
        SELECT COALESCE(SUM(delta_followers), 0)
        FROM (
            SELECT delta_followers
            FROM fact_account_window_summary
            WHERE window_days = 30
            ORDER BY window_end_date_key DESC
            LIMIT 3
        )
        """
    ).fetchone()
    net_delta_90d = int(delta_row[0] or 0) if delta_row else 0

    daily_rows = conn.execute(
        """
        SELECT d.full_date, s.reach
        FROM fact_account_daily_snapshot s
        JOIN dim_date d ON s.date_key = d.date_key
        ORDER BY d.full_date
        """
    ).fetchall()
    hist_followers = estimate_historical_followers_map(
        [{"full_date": str(r[0]), "reach": r[1]} for r in daily_rows],
        followers_count,
        net_delta_90d,
    )
    earliest_followers = (
        min(hist_followers.values()) if hist_followers else max(1, followers_count - net_delta_90d)
    )
    earliest_date = min(hist_followers.keys()) if hist_followers else ""

    rows = conn.execute(
        """
        WITH latest_cohort AS (
            SELECT
                media_sk, cohort_label, post_age_days,
                views, reach, likes, comments, shares, saved, reposts,
                follows, profile_visits,
                reels_avg_watch_time_ms, reels_total_view_time_ms, reels_skip_rate,
                total_views, paid_views
            FROM fact_media_performance_cohort
            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY media_sk ORDER BY snapshot_date_key DESC
            ) = 1
        )
        SELECT
            m.ig_media_id, m.owner_username, m.is_external_collab,
            m.media_type, m.media_product_type, m.published_at_brt,
            m.media_audio_type, m.hashtag_count,
            m.is_shared_to_feed, m.carousel_children_count, m.boost_eligible, m.seo_score,
            m.editorial_pillar, m.fishing_modality,
            LEFT(REPLACE(COALESCE(m.caption, ''), CHR(10), ' '), 95) AS caption_preview,
            m.permalink,
            c.cohort_label, c.post_age_days,
            c.views, c.reach, c.likes, c.comments, c.shares, c.saved, c.reposts,
            c.follows, c.profile_visits,
            c.reels_avg_watch_time_ms, c.reels_total_view_time_ms, c.reels_skip_rate,
            c.total_views, c.paid_views,
            m.caption
        FROM dim_media m
        JOIN latest_cohort c ON m.media_sk = c.media_sk
        ORDER BY m.published_at_brt DESC
        """
    ).fetchall()

    catalog: list[dict[str, Any]] = []
    for r in rows:
        views = int(r[18]) if r[18] is not None else None
        reach = int(r[19]) if r[19] is not None else None
        likes = int(r[20]) if r[20] is not None else None
        comments = int(r[21]) if r[21] is not None else None
        shares = int(r[22]) if r[22] is not None else None
        saved = int(r[23]) if r[23] is not None else None
        reposts = int(r[24]) if r[24] is not None else None
        follows = int(r[25]) if r[25] is not None else None
        profile_visits = int(r[26]) if r[26] is not None else None
        watch_ms = int(r[27]) if r[27] is not None else None
        skip_rate = float(r[29]) if r[29] is not None else None
        total_views = int(r[30]) if r[30] is not None else views
        paid_views = int(r[31]) if r[31] is not None else 0
        raw_caption = str(r[32] or "")
        caption_length = len(raw_caption.strip())
        has_question_prompt = has_conversation_prompt(raw_caption)
        generic_hashtags_count = len(find_generic_hashtags(raw_caption))
        post_age_days = int(r[17] or 0)
        pub_iso = _iso_or_none(r[5])
        pub_date_key = pub_iso[:10] if pub_iso else ""

        if pub_date_key in hist_followers:
            est_fol_on_date = hist_followers[pub_date_key]
        elif earliest_date and pub_date_key and pub_date_key < earliest_date:
            est_fol_on_date = earliest_followers
        else:
            est_fol_on_date = followers_count

        pub_eng = (likes or 0) + (comments or 0)
        er_fol = round(pub_eng / followers_count * 100.0, 2) if followers_count > 0 else None
        er_fol_cal = (
            round(pub_eng / est_fol_on_date * 100.0, 2) if est_fol_on_date > 0 else er_fol
        )
        avg_watch_sec = round(watch_ms / 1000.0, 2) if watch_ms is not None else None
        quadrant = classify_reel_quadrant(skip_rate, avg_watch_sec)

        er_reach: float | None = None
        sends_pct: float | None = None
        save_pct: float | None = None
        likes_pct: float | None = None
        replay_ratio: float | None = None
        follow_eff_pct: float | None = None

        if reach and reach > 0:
            eng = (likes or 0) + (comments or 0) + (shares or 0) + (saved or 0)
            er_reach = round(eng / reach * 100.0, 2)
            sends_pct = round((shares or 0) / reach * 100.0, 2)
            save_pct = round((saved or 0) / reach * 100.0, 2)
            likes_pct = round((likes or 0) / reach * 100.0, 2)
            if views is not None:
                replay_ratio = round(views / reach, 2)
            if follows is not None:
                follow_eff_pct = round(follows / reach * 100.0, 3)

        catalog.append(
            {
                "ig_media_id": str(r[0]),
                "owner_username": r[1],
                "is_external_collab": bool(r[2]),
                "media_type": r[3],
                "media_product_type": r[4],
                "published_at_brt": pub_iso,
                "media_audio_type": r[6],
                "hashtag_count": int(r[7] or 0),
                "is_shared_to_feed": bool(r[8]) if r[8] is not None else None,
                "carousel_children_count": int(r[9]) if r[9] is not None else None,
                "boost_eligible": bool(r[10]) if r[10] is not None else None,
                "seo_score": int(r[11] or 0),
                "editorial_pillar": str(r[12]),
                "fishing_modality": str(r[13]),
                "caption_preview": r[14] or "",
                "caption_length": caption_length,
                "has_question_prompt": has_question_prompt,
                "generic_hashtags_count": generic_hashtags_count,
                "permalink": r[15],
                "cohort_label": r[16],
                "post_age_days": post_age_days,
                "is_mature": post_age_days >= 2,
                "views": views,
                "total_views": total_views,
                "paid_views": paid_views,
                "reach": reach,
                "likes": likes,
                "comments": comments,
                "shares": shares,
                "saved": saved,
                "reposts": reposts,
                "follows": follows,
                "profile_visits": profile_visits,
                "public_engagement": pub_eng,
                "er_reach_pct": er_reach,
                "er_follower_pct": er_fol,
                "er_follower_calibrated_pct": er_fol_cal,
                "sends_per_reach_pct": sends_pct,
                "save_rate_pct": save_pct,
                "likes_per_reach_pct": likes_pct,
                "follow_efficiency_pct": follow_eff_pct,
                "reels_avg_watch_time_ms": watch_ms,
                "avg_watch_sec": avg_watch_sec,
                "reels_skip_rate": round(skip_rate, 2) if skip_rate is not None else None,
                "replay_ratio": replay_ratio,
                "quadrant": quadrant,
            }
        )
    return followers_count, catalog


def _get_cached_catalog(db_path: Path) -> tuple[int, list[dict[str, Any]]]:
    def _compute() -> tuple[int, list[dict[str, Any]]]:
        with open_readonly_with_retry(db_path) as conn:
            return _load_catalog(conn)

    return api_cache.get_or_compute("catalog", (db_path,), _compute)


def build_overview(db_path: Path) -> dict[str, Any]:
    def _compute() -> dict[str, Any]:
        with open_readonly_with_retry(db_path) as conn:
            acc_row = conn.execute(
                """
                SELECT
                    ig_user_id, username, name, biography, website,
                    followers_count, follows_count, media_count, updated_at
                FROM dim_account
                ORDER BY updated_at DESC
                LIMIT 1
                """
            ).fetchone()
            account = (
                {
                    "ig_user_id": acc_row[0],
                    "username": acc_row[1],
                    "name": acc_row[2],
                    "biography": acc_row[3],
                    "website": acc_row[4],
                    "followers_count": acc_row[5],
                    "follows_count": acc_row[6],
                    "media_count": acc_row[7],
                    "updated_at": _iso_or_none(acc_row[8]),
                }
                if acc_row
                else None
            )

            daily_rows = conn.execute(
                """
                SELECT
                    s.date_key, d.full_date, d.is_weekend, d.icrj_tournament_flag,
                    d.defeso_alert_flag, s.reach, s.follows
                FROM fact_account_daily_snapshot s
                LEFT JOIN dim_date d ON s.date_key = d.date_key
                WHERE s.reach IS NOT NULL
                ORDER BY s.date_key
                """
            ).fetchall()

            daily_series = [
                {
                    "date_key": int(r[0]),
                    "full_date": _iso_or_none(r[1]),
                    "is_weekend": bool(r[2]) if r[2] is not None else False,
                    "icrj_tournament_flag": bool(r[3]) if r[3] is not None else False,
                    "defeso_alert_flag": bool(r[4]) if r[4] is not None else False,
                    "reach": int(r[5] or 0),
                    "follows": int(r[6]) if r[6] is not None else None,
                }
                for r in daily_rows
            ]

            win_rows = conn.execute(LATEST_3_WINDOWS_30D_SQL).fetchall()
            windows_30d: list[dict[str, Any]] = []
            for r in win_rows:
                reach = int(r[3] or 0)
                rf = int(r[11] or 0)
                rnf = int(r[12] or 0)
                taps = int(r[10] or 0)
                bd_total = rf + rnf
                windows_30d.append(
                    {
                        "date_key": int(r[0]),
                        "full_date": _iso_or_none(r[1]),
                        "window_days": int(r[2]),
                        "reach": reach,
                        "views": int(r[4] or 0),
                        "accounts_engaged": int(r[5] or 0),
                        "total_interactions": int(r[6] or 0),
                        "follows": int(r[7] or 0),
                        "unfollows": int(r[8] or 0),
                        "delta_followers": int(r[9] or 0),
                        "profile_links_taps": taps,
                        "reach_follower": rf,
                        "reach_non_follower": rnf,
                        "non_follower_share_pct": (
                            round(rnf / bd_total * 100.0, 1) if bd_total > 0 else 0.0
                        ),
                        "bio_tap_rate_pct": (
                            round(taps / reach * 100.0, 3) if reach > 0 else 0.0
                        ),
                        "reach_reels": int(r[13] or 0),
                        "reach_carousel": int(r[14] or 0),
                        "reach_post": int(r[15] or 0),
                        "reach_story": int(r[16] or 0),
                        "views_reels": int(r[17] or 0),
                        "views_carousel": int(r[18] or 0),
                        "views_post": int(r[19] or 0),
                        "views_story": int(r[20] or 0),
                    }
                )

            online_rows = conn.execute(
                """
                SELECT hour_brt, avg_online_followers, days_sampled
                FROM fact_online_followers
                ORDER BY hour_brt
                """
            ).fetchall()
            online_hours = [
                {
                    "hour_brt": int(r[0]),
                    "hour_label": f"{int(r[0]):02d}h",
                    "avg_online_followers": round(float(r[1]), 1),
                    "days_sampled": int(r[2]),
                }
                for r in online_rows
            ]

            week_row = conn.execute(
                "SELECT MAX(week_key) FROM fact_audience_demographics"
            ).fetchone()
            latest_week = str(week_row[0]) if (week_row and week_row[0]) else None
            demo_rows = (
                conn.execute(
                    """
                    SELECT dimension_type, dimension_value, count
                    FROM fact_audience_demographics
                    WHERE week_key = ?
                    ORDER BY dimension_type, count DESC
                    """,
                    [latest_week],
                ).fetchall()
                if latest_week
                else []
            )

            eng_week_row = conn.execute(
                "SELECT MAX(week_key) FROM fact_engaged_demographics"
            ).fetchone()
            latest_eng_week = str(eng_week_row[0]) if (eng_week_row and eng_week_row[0]) else None
            eng_demo_rows = (
                conn.execute(
                    """
                    SELECT dimension_type, dimension_value, count
                    FROM fact_engaged_demographics
                    WHERE week_key = ?
                    ORDER BY dimension_type, count DESC
                    """,
                    [latest_eng_week],
                ).fetchall()
                if latest_eng_week
                else []
            )

        stl_result = detect_reach_anomalies_stl(daily_series)
        total_reach = sum(w["reach"] for w in windows_30d)
        total_views = sum(w["views"] for w in windows_30d)
        total_engaged = sum(w["accounts_engaged"] for w in windows_30d)
        total_follows = sum(w["follows"] for w in windows_30d)
        total_unfollows = sum(w["unfollows"] for w in windows_30d)
        total_delta = sum(w["delta_followers"] for w in windows_30d)
        total_taps = sum(w["profile_links_taps"] for w in windows_30d)
        total_rf = sum(w["reach_follower"] for w in windows_30d)
        total_rnf = sum(w["reach_non_follower"] for w in windows_30d)
        bd_sum = total_rf + total_rnf

        followers_now = int((account or {}).get("followers_count") or 0)
        base_90d_ago = max(1, followers_now - total_delta)
        annualized_growth_pct = round((total_delta / base_90d_ago) * (365.0 / 90.0) * 100.0, 1)

        surface_breakdown = {
            "views_reels": sum(w["views_reels"] for w in windows_30d),
            "views_story": sum(w["views_story"] for w in windows_30d),
            "views_carousel": sum(w["views_carousel"] for w in windows_30d),
            "views_post": sum(w["views_post"] for w in windows_30d),
            "reach_reels": sum(w["reach_reels"] for w in windows_30d),
            "reach_story": sum(w["reach_story"] for w in windows_30d),
            "reach_carousel": sum(w["reach_carousel"] for w in windows_30d),
            "reach_post": sum(w["reach_post"] for w in windows_30d),
        }

        peak_online = (
            max(online_hours, key=lambda h: h["avg_online_followers"]) if online_hours else None
        )

        return {
            "account": account,
            "summary_90d": {
                "total_reach": total_reach,
                "reach_non_additive_note": (
                    "Soma de 3 janelas de 30d (reach não é aditivo entre janelas; "
                    "use a mediana diária como referência de piso)."
                ),
                "median_window_30d_reach": _safe_median([w["reach"] for w in windows_30d]),
                "total_views": total_views,
                "total_accounts_engaged": total_engaged,
                "total_follows": total_follows,
                "total_unfollows": total_unfollows,
                "total_delta_followers": total_delta,
                "annualized_growth_pct": annualized_growth_pct,
                "total_bio_taps": total_taps,
                "total_reach_follower": total_rf,
                "total_reach_non_follower": total_rnf,
                "non_follower_share_pct": (
                    round(total_rnf / bd_sum * 100.0, 1) if bd_sum > 0 else 0.0
                ),
                "bio_tap_rate_pct": (
                    round(total_taps / total_reach * 100.0, 3) if total_reach > 0 else 0.0
                ),
                "median_daily_reach": _safe_median([d["reach"] for d in daily_series]),
                "peak_online_hour_brt": peak_online["hour_label"] if peak_online else None,
                "peak_online_followers": (
                    peak_online["avg_online_followers"] if peak_online else None
                ),
            },
            "surface_breakdown": surface_breakdown,
            "snapshots": windows_30d,
            "daily_series": stl_result["series"],
            "anomalies": {
                "spikes_count": stl_result["spikes_count"],
                "drops_count": stl_result["drops_count"],
                "mad_valid": stl_result["mad_valid"],
                "threshold": stl_result["threshold"],
                "anomalous_days": stl_result["anomalous_days"][:10],
            },
            "online_hours": online_hours,
            "demographics": _pack_demographics(latest_week, demo_rows),
            "engaged_demographics": _pack_demographics(latest_eng_week, eng_demo_rows),
        }

    return api_cache.get_or_compute("overview", (db_path,), _compute)


def build_editorial(db_path: Path) -> dict[str, Any]:
    def _compute() -> dict[str, Any]:
        followers_count, catalog = _get_cached_catalog(db_path)

        mature_catalog = [m for m in catalog if m["is_mature"]]
        immature_count = len(catalog) - len(mature_catalog)
        mature_own = [
            m for m in mature_catalog if not m["is_external_collab"] and (m["reach"] or 0) > 0
        ]

        pillar_eb_map = empirical_bayes_shrinkage(
            {
                p_key: [
                    float(m["er_reach_pct"])
                    for m in mature_own
                    if m["editorial_pillar"] == p_key and m["er_reach_pct"] is not None
                ]
                for p_key, _, _ in PILLAR_TARGETS
            }
        )
        modality_keys = sorted({m["fishing_modality"] for m in catalog})
        modality_eb_map = empirical_bayes_shrinkage(
            {
                mod: [
                    float(m["er_reach_pct"])
                    for m in mature_own
                    if m["fishing_modality"] == mod and m["er_reach_pct"] is not None
                ]
                for mod in modality_keys
            }
        )

        total_posts = len(catalog) or 1
        pillars_vs_target: list[dict[str, Any]] = []
        for pillar_key, label, target_pct in PILLAR_TARGETS:
            grp = [m for m in catalog if m["editorial_pillar"] == pillar_key]
            real_pct = round(len(grp) / total_posts * 100.0, 1)
            agg = _aggregate_group_medians(grp, pillar_eb_map.get(pillar_key))
            pillars_vs_target.append(
                {
                    "pillar": pillar_key,
                    "label": label,
                    "real_share_pct": real_pct,
                    "target_share_pct": target_pct,
                    "delta_share_pct": round(real_pct - target_pct, 1),
                    **agg,
                }
            )

        modalities = [
            {
                "fishing_modality": mod,
                **_aggregate_group_medians(
                    [m for m in catalog if m["fishing_modality"] == mod],
                    modality_eb_map.get(mod),
                ),
            }
            for mod in modality_keys
        ]
        modalities.sort(key=lambda x: x["eb_er_reach_pct"] or 0.0, reverse=True)

        format_keys = sorted(
            {(m["media_product_type"] or "OTHER", m["media_type"] or "OTHER") for m in catalog}
        )
        formats = [
            {
                "format_key": f"{prod} / {mtype}",
                "media_product_type": prod,
                "media_type": mtype,
                **_aggregate_group_medians(
                    [
                        m
                        for m in catalog
                        if (m["media_product_type"] or "OTHER") == prod
                        and (m["media_type"] or "OTHER") == mtype
                    ]
                ),
            }
            for prod, mtype in format_keys
        ]
        formats.sort(key=lambda x: x["med_er_reach_pct"] or 0.0, reverse=True)

        solo_items = [m for m in mature_catalog if not m["is_external_collab"]]
        collab_items = [m for m in mature_catalog if m["is_external_collab"]]
        solo_med_eng = _safe_median([m["public_engagement"] for m in solo_items]) or 0.0
        collab_med_eng = _safe_median([m["public_engagement"] for m in collab_items]) or 0.0
        solo_med_likes = _safe_median([m["likes"] for m in solo_items]) or 0.0
        collab_med_likes = _safe_median([m["likes"] for m in collab_items]) or 0.0
        solo_med_comments = _safe_median([m["comments"] for m in solo_items]) or 0.0
        collab_med_comments = _safe_median([m["comments"] for m in collab_items]) or 0.0

        collab_mw = mann_whitney_bootstrap_ci(
            [float(m["public_engagement"]) for m in solo_items],
            [float(m["public_engagement"]) for m in collab_items],
        )
        format_kw = kruskal_wallis_groups(
            {
                f"{prod}/{mtype}": [
                    float(m["er_reach_pct"])
                    for m in mature_own
                    if (m["media_product_type"] or "OTHER") == prod
                    and (m["media_type"] or "OTHER") == mtype
                    and m["er_reach_pct"] is not None
                ]
                for prod, mtype in format_keys
            }
        )
        pillar_kw = kruskal_wallis_groups(
            {
                p_key: [
                    float(m["er_reach_pct"])
                    for m in mature_own
                    if m["editorial_pillar"] == p_key and m["er_reach_pct"] is not None
                ]
                for p_key, _, _ in PILLAR_TARGETS
            }
        )
        confounder_reg = estimate_confounder_regression(mature_catalog)

        reels = [
            m
            for m in mature_catalog
            if m["media_product_type"] == "REELS"
            and not m["is_external_collab"]
            and m["reels_skip_rate"] is not None
        ]
        skip_vals = [float(r["reels_skip_rate"]) for r in reels if r["reels_skip_rate"] is not None]
        last10_skip = [
            float(r["reels_skip_rate"]) for r in reels[:10] if r["reels_skip_rate"] is not None
        ]
        watch_vals = [
            float(r["reels_avg_watch_time_ms"])
            for r in reels
            if r["reels_avg_watch_time_ms"] is not None
        ]
        replay_vals = [float(r["replay_ratio"]) for r in reels if r["replay_ratio"] is not None]
        skip_iqr = iqr_stats(skip_vals)
        watch_sec_iqr = iqr_stats([v / 1000.0 for v in watch_vals])

        quadrant_counts: Counter[str] = Counter()
        for r in reels:
            if r["quadrant"]:
                quadrant_counts[r["quadrant"]["code"]] += 1
        total_q = len(reels) or 1
        reel_quadrants_summary = [
            {
                "code": code,
                "label": meta["label"],
                "action": meta["action"],
                "count": quadrant_counts[code],
                "share_pct": round(quadrant_counts[code] / total_q * 100.0, 1),
            }
            for code, meta in REEL_QUADRANT_META.items()
        ]
        q2_reedit_queue = sorted(
            [
                r
                for r in reels
                if r["quadrant"] and r["quadrant"]["code"] == "Q2_MIOLO_FORTE_GANCHO_FRACO"
            ],
            key=lambda r: (-(r["avg_watch_sec"] or 0.0), -(r["reels_skip_rate"] or 0.0)),
        )

        paid_posts = [m for m in solo_items if (m["paid_views"] or 0) > 0]
        total_paid_views = sum(int(m["paid_views"] or 0) for m in paid_posts)

        reels_summary = {
            "count": len(reels),
            "median_skip_rate": skip_iqr["median"],
            "q1_skip_rate": skip_iqr["q1"],
            "q3_skip_rate": skip_iqr["q3"],
            "last10_median_skip_rate": _safe_median(last10_skip),
            "median_watch_time_ms": _safe_median(watch_vals),
            "median_watch_sec": watch_sec_iqr["median"] or 0.0,
            "q1_watch_sec": watch_sec_iqr["q1"],
            "q3_watch_sec": watch_sec_iqr["q3"],
            "median_replay_ratio": _safe_median(replay_vals),
            "pct_below_60": (
                round(sum(1 for v in skip_vals if v < 60.0) / len(skip_vals) * 100.0, 1)
                if skip_vals
                else 0.0
            ),
            "pct_elite_50": (
                round(sum(1 for v in skip_vals if v < 50.0) / len(skip_vals) * 100.0, 1)
                if skip_vals
                else 0.0
            ),
            "pct_watch_above_8_5s": (
                round(sum(1 for v in watch_vals if v > 8500.0) / len(watch_vals) * 100.0, 1)
                if watch_vals
                else 0.0
            ),
            "paid_or_cross_views_total": total_paid_views,
            "posts_with_extra_views": len(paid_posts),
        }

        maturity_summary = {
            "total_posts": len(catalog),
            "mature_posts": len(mature_catalog),
            "immature_excluded_lt_48h": immature_count,
            "cohorts": [
                {
                    "label": "< 48h (Latência API)",
                    "count": sum(1 for m in catalog if m["post_age_days"] < 2),
                },
                {
                    "label": "D+2 a D+6",
                    "count": sum(1 for m in catalog if 2 <= m["post_age_days"] <= 6),
                },
                {
                    "label": "D+7 a D+29",
                    "count": sum(1 for m in catalog if 7 <= m["post_age_days"] <= 29),
                },
                {
                    "label": "D+30+ (Cauda Longa)",
                    "count": sum(1 for m in catalog if m["post_age_days"] >= 30),
                },
            ],
        }

        # Breakout (>= 2x mediana de alcance próprio — estudo Eden/Buffer 2026)
        own_median_reach = _safe_median([m["reach"] for m in mature_own]) or 0.0
        breakout_threshold = round(own_median_reach * 2.0, 1)
        tier_bench = resolve_account_tier(followers_count)

        def _fmt_bucket(
            key: str,
            label: str,
            items: list[dict[str, Any]],
            bench_reach_rate: float,
        ) -> dict[str, Any]:
            med_r = _safe_median([m["reach"] for m in items])
            breakouts = (
                sum(1 for m in items if (m["reach"] or 0) >= breakout_threshold)
                if breakout_threshold > 0
                else 0
            )
            reach_rate_pct = (
                round(med_r / followers_count * 100.0, 2)
                if (med_r is not None and followers_count > 0)
                else None
            )
            return {
                "format_key": key,
                "label": label,
                "n_posts": len(items),
                "med_reach": med_r,
                "breakout_count": breakouts,
                "breakout_rate_pct": round(breakouts / len(items) * 100.0, 1) if items else 0.0,
                "reach_rate_of_followers_pct": reach_rate_pct,
                "benchmark_reach_rate_pct": bench_reach_rate,
                "med_save_rate_pct": _safe_median([m["save_rate_pct"] for m in items]),
                "med_er_reach_pct": _safe_median([m["er_reach_pct"] for m in items]),
            }

        own_reels = [m for m in mature_own if m["media_product_type"] == "REELS"]
        own_carousels = [
            m
            for m in mature_own
            if m["media_product_type"] != "REELS" and m["media_type"] == "CAROUSEL_ALBUM"
        ]
        own_images = [
            m
            for m in mature_own
            if m["media_product_type"] != "REELS" and m["media_type"] == "IMAGE"
        ]
        format_breakout_analysis = {
            "account_tier": tier_bench["tier"],
            "own_median_reach": own_median_reach,
            "breakout_threshold_reach": breakout_threshold,
            "formats": [
                _fmt_bucket("REELS", "Reels", own_reels, tier_bench["reels_reach_rate_pct"]),
                _fmt_bucket(
                    "CAROUSEL_ALBUM",
                    "Carrosséis",
                    own_carousels,
                    tier_bench["carousel_reach_rate_pct"],
                ),
                _fmt_bucket(
                    "IMAGE", "Imagens Únicas", own_images, tier_bench["image_reach_rate_pct"]
                ),
            ],
        }

        # Profundidade de Carrosséis (2–5 vs 6–10 vs 11–20 slides — Eden 655k carrosséis 2026)
        carousel_bands = [
            ("2–5 slides", lambda c: 2 <= c <= 5),
            ("6–10 slides", lambda c: 6 <= c <= 10),
            ("11–20 slides (Breakout 2026)", lambda c: c >= 11),
        ]
        carousel_depth_analysis = []
        for band_label, pred in carousel_bands:
            grp = [
                m
                for m in own_carousels
                if m["carousel_children_count"] is not None
                and pred(int(m["carousel_children_count"]))
            ]
            b_cnt = (
                sum(1 for m in grp if (m["reach"] or 0) >= breakout_threshold)
                if breakout_threshold > 0
                else 0
            )
            carousel_depth_analysis.append(
                {
                    "band": band_label,
                    "n_posts": len(grp),
                    "med_reach": _safe_median([m["reach"] for m in grp]),
                    "med_save_rate_pct": _safe_median([m["save_rate_pct"] for m in grp]),
                    "med_er_reach_pct": _safe_median([m["er_reach_pct"] for m in grp]),
                    "breakout_rate_pct": round(b_cnt / len(grp) * 100.0, 1) if grp else 0.0,
                }
            )

        # Sinais de Legenda 2026 (Perguntas/CTA + Legendas 400+ chars + Hashtags Genéricas)
        with_prompt = [m for m in mature_own if m["has_question_prompt"]]
        without_prompt = [m for m in mature_own if not m["has_question_prompt"]]
        med_c_prompt = _safe_median([m["comments"] for m in with_prompt])
        med_c_no_prompt = _safe_median([m["comments"] for m in without_prompt])
        deep_captions = [m for m in mature_own if m["caption_length"] >= 400]
        short_captions = [m for m in mature_own if m["caption_length"] < 140]
        caption_engagement_signals = {
            "with_prompt_count": len(with_prompt),
            "without_prompt_count": len(without_prompt),
            "med_comments_with_prompt": med_c_prompt,
            "med_comments_without_prompt": med_c_no_prompt,
            "prompt_comment_multiplier": (
                round(med_c_prompt / med_c_no_prompt, 2)
                if (med_c_prompt is not None and med_c_no_prompt and med_c_no_prompt > 0)
                else None
            ),
            "deep_caption_400_plus_count": len(deep_captions),
            "deep_caption_med_reach": _safe_median([m["reach"] for m in deep_captions]),
            "short_caption_med_reach": _safe_median([m["reach"] for m in short_captions]),
            "generic_hashtags_posts_count": sum(
                1 for m in mature_own if m["generic_hashtags_count"] > 0
            ),
        }

        return {
            "maturity_summary": maturity_summary,
            "pillars_vs_target": pillars_vs_target,
            "modalities": modalities,
            "formats": formats,
            "format_breakout_analysis": format_breakout_analysis,
            "carousel_depth_analysis": carousel_depth_analysis,
            "caption_engagement_signals": caption_engagement_signals,
            "collab_comparison": {
                "solo": {
                    "posts": len(solo_items),
                    "med_likes": solo_med_likes,
                    "med_comments": solo_med_comments,
                    "med_public_eng": solo_med_eng,
                },
                "collab": {
                    "posts": len(collab_items),
                    "med_likes": collab_med_likes,
                    "med_comments": collab_med_comments,
                    "med_public_eng": collab_med_eng,
                },
                "multiplier_public_eng": (
                    round(collab_med_eng / solo_med_eng, 2) if solo_med_eng > 0 else None
                ),
                "multiplier_likes": (
                    round(collab_med_likes / solo_med_likes, 2) if solo_med_likes > 0 else None
                ),
            },
            "statistical_validation": {
                "collab_mann_whitney": collab_mw,
                "format_kruskal_wallis": format_kw,
                "pillar_kruskal_wallis": pillar_kw,
                "confounder_regression": confounder_reg,
            },
            "reels_summary": reels_summary,
            "reel_quadrants_summary": reel_quadrants_summary,
            "q2_reedit_queue": q2_reedit_queue,
            "reels": reels,
            "media_catalog": catalog,
        }

    return api_cache.get_or_compute("editorial", (db_path,), _compute)


def build_stories_comments(db_path: Path) -> dict[str, Any]:
    def _compute() -> dict[str, Any]:
        with open_readonly_with_retry(db_path) as conn:
            story_rows = conn.execute(
                """
                SELECT
                    story_media_id, published_at_brt, duration_sec, views, reach,
                    replies, sticker_taps, link_clicks, navigation, low_volume_flag,
                    tap_forward, tap_back, tap_exit, swipe_forward
                FROM fact_story_insights
                WHERE reach IS NOT NULL AND reach > 0
                """
            ).fetchall()

            comment_rows = conn.execute(
                """
                SELECT
                    c.text,
                    COALESCE(c.pii_scrubbed, FALSE),
                    COALESCE(c.has_friend_mention, FALSE),
                    m.editorial_pillar
                FROM fact_media_comments c
                JOIN dim_media m ON c.media_sk = m.media_sk
                WHERE c.text IS NOT NULL
                """
            ).fetchall()

        stories_parsed: list[dict[str, Any]] = []
        nav_api_stories = 0
        nav_views_sum = 0
        tap_fwd_sum = 0
        tap_back_sum = 0
        tap_exit_sum = 0
        swipe_fwd_sum = 0

        for r in story_rows:
            pub_brt = r[1]
            hour_brt = int(pub_brt.hour) if pub_brt is not None else 0
            reach = int(r[4])
            views = int(r[3]) if r[3] is not None else None
            replies = int(r[5] or 0)
            sticker_taps = int(r[6]) if r[6] is not None else None
            link_clicks = int(r[7]) if r[7] is not None else None
            t_fwd, t_back, t_exit, s_fwd = r[10], r[11], r[12], r[13]
            if any(v is not None for v in (t_fwd, t_back, t_exit, s_fwd)):
                nav_api_stories += 1
                nav_views_sum += views or reach
                tap_fwd_sum += int(t_fwd or 0)
                tap_back_sum += int(t_back or 0)
                tap_exit_sum += int(t_exit or 0)
                swipe_fwd_sum += int(s_fwd or 0)

            stories_parsed.append(
                {
                    "bucket": _bucket_duration(int(r[2]) if r[2] is not None else None),
                    "hour_brt": hour_brt,
                    "views": views,
                    "reach": reach,
                    "replies": replies,
                    "sticker_taps": sticker_taps,
                    "link_clicks": link_clicks,
                    "reply_rate_pct": replies / reach * 100.0,
                    "sticker_rate_pct": (
                        sticker_taps / reach * 100.0 if sticker_taps is not None else None
                    ),
                    "link_rate_pct": (
                        link_clicks / reach * 100.0 if link_clicks is not None else None
                    ),
                }
            )

        total_story_reach = sum(s["reach"] for s in stories_parsed) or 1
        total_story_replies = sum(s["replies"] for s in stories_parsed)
        stories_with_replies = sum(1 for s in stories_parsed if s["replies"] >= 1)
        weighted_reply_rate = round(total_story_replies / total_story_reach * 100.0, 3)
        active_reply_share = (
            round(stories_with_replies / len(stories_parsed) * 100.0, 1) if stories_parsed else 0.0
        )

        by_duration = []
        for bucket in DURATION_ORDER:
            grp = [s for s in stories_parsed if s["bucket"] == bucket]
            grp_reach = sum(s["reach"] for s in grp) or 1
            grp_replies = sum(s["replies"] for s in grp)
            grp_active = sum(1 for s in grp if s["replies"] >= 1)
            by_duration.append(
                {
                    "bucket": bucket,
                    "stories": len(grp),
                    "med_reach": _safe_median([s["reach"] for s in grp]) or 0.0,
                    "mean_reply_pct": _safe_mean([s["reply_rate_pct"] for s in grp]) or 0.0,
                    "weighted_reply_pct": (
                        round(grp_replies / grp_reach * 100.0, 3) if grp else 0.0
                    ),
                    "active_reply_share_pct": (
                        round(grp_active / len(grp) * 100.0, 1) if grp else 0.0
                    ),
                    "med_sticker_pct": _safe_median([s["sticker_rate_pct"] for s in grp]),
                    "med_link_pct": _safe_median([s["link_rate_pct"] for s in grp]),
                }
            )

        by_hour: list[dict[str, Any]] = []
        for hour in range(24):
            grp = [s for s in stories_parsed if s["hour_brt"] == hour]
            if not grp:
                continue
            grp_reach = sum(s["reach"] for s in grp) or 1
            grp_replies = sum(s["replies"] for s in grp)
            by_hour.append(
                {
                    "hour_brt": hour,
                    "hour_label": f"{hour:02d}h",
                    "stories": len(grp),
                    "med_reach": _safe_median([s["reach"] for s in grp]) or 0.0,
                    "mean_reply_pct": _safe_mean([s["reply_rate_pct"] for s in grp]) or 0.0,
                    "weighted_reply_pct": round(grp_replies / grp_reach * 100.0, 3),
                    "med_sticker_pct": _safe_median([s["sticker_rate_pct"] for s in grp]),
                }
            )

        valid_hours = [h for h in by_hour if h["stories"] >= 5]
        best_hour = (
            max(valid_hours, key=lambda h: (h["weighted_reply_pct"], h["med_reach"]))
            if valid_hours
            else None
        )
        best_duration = max(by_duration, key=lambda d: d["med_reach"]) if by_duration else None

        intent_counter: Counter[str] = Counter()
        pillar_intent_map: dict[str, Counter[str]] = {}
        unigram_counter: Counter[str] = Counter()
        bigram_counter: Counter[str] = Counter()
        pii_scrubbed_count = 0
        friend_mentions_scrubbed = 0

        for text, pii_flag, has_friend_flag, pillar in comment_rows:
            if pii_flag:
                pii_scrubbed_count += 1
            if has_friend_flag:
                friend_mentions_scrubbed += 1
            intent = classify_comment_intent(
                str(text), has_friend_mention_flag=bool(has_friend_flag)
            )
            intent_counter[intent] += 1
            pillar_key = str(pillar)
            pillar_intent_map.setdefault(pillar_key, Counter())[intent] += 1

            tokens = tokenize_clean(str(text))
            unigram_counter.update(tokens)
            for i in range(len(tokens) - 1):
                bigram_counter[f"{tokens[i]} {tokens[i + 1]}"] += 1

        total_comments = len(comment_rows) or 1
        comment_intents = [
            {
                "intent": intent,
                "count": intent_counter[intent],
                "share_pct": round(intent_counter[intent] / total_comments * 100.0, 1),
            }
            for intent in INTENT_ORDER
        ]

        intent_by_pillar = [
            {
                "editorial_pillar": pillar_key,
                "label": label,
                **{
                    intent: pillar_intent_map.get(pillar_key, Counter())[intent]
                    for intent in INTENT_ORDER
                },
            }
            for pillar_key, label, _ in PILLAR_TARGETS
        ]

        nav_denom = nav_views_sum or 1
        return {
            "stories_summary": {
                "total_stories": len(stories_parsed),
                "median_reach": _safe_median([s["reach"] for s in stories_parsed]),
                "median_views": _safe_median([s["views"] for s in stories_parsed]),
                "weighted_reply_rate_pct": weighted_reply_rate,
                "active_reply_share_pct": active_reply_share,
                "stories_with_replies": stories_with_replies,
                "best_duration_bucket": best_duration["bucket"] if best_duration else None,
                "best_hour_brt": best_hour["hour_label"] if best_hour else None,
                "best_hour_reply_pct": best_hour["weighted_reply_pct"] if best_hour else None,
            },
            "story_navigation_breakdown": {
                "api_stories_with_nav": nav_api_stories,
                "tap_forward": tap_fwd_sum,
                "tap_back": tap_back_sum,
                "tap_exit": tap_exit_sum,
                "swipe_forward": swipe_fwd_sum,
                "tap_back_rate_pct": (
                    round(tap_back_sum / nav_denom * 100.0, 2) if nav_api_stories else None
                ),
                "tap_exit_rate_pct": (
                    round(tap_exit_sum / nav_denom * 100.0, 2) if nav_api_stories else None
                ),
                "swipe_forward_rate_pct": (
                    round(swipe_fwd_sum / nav_denom * 100.0, 2) if nav_api_stories else None
                ),
            },
            "stories_by_duration": by_duration,
            "stories_by_hour": by_hour,
            "comments_summary": {
                "total_comments": len(comment_rows),
                "lgpd_anonymized": True,
                "pii_scrubbed_count": pii_scrubbed_count,
                "friend_mentions_scrubbed_count": friend_mentions_scrubbed,
            },
            "comment_intents": comment_intents,
            "intent_by_pillar": intent_by_pillar,
            "top_terms": [{"term": t, "count": c} for t, c in unigram_counter.most_common(15)],
            "top_bigrams": [{"bigram": b, "count": c} for b, c in bigram_counter.most_common(12)],
        }

    return api_cache.get_or_compute("stories_comments", (db_path,), _compute)


def build_strategy(db_path: Path) -> dict[str, Any]:
    def _compute() -> dict[str, Any]:
        followers_count, catalog = _get_cached_catalog(db_path)

        with open_readonly_with_retry(db_path) as conn:
            acc_row = conn.execute(
                """
                SELECT username, name, biography, website, followers_count, media_count
                FROM dim_account
                ORDER BY updated_at DESC
                LIMIT 1
                """
            ).fetchone()

            win_rows = conn.execute(
                """
                SELECT
                    SUM(reach), SUM(views), SUM(follows), SUM(unfollows),
                    SUM(delta_followers), SUM(profile_links_taps),
                    SUM(reach_follower), SUM(reach_non_follower)
                FROM (
                    SELECT
                        reach, views, follows, unfollows,
                        delta_followers, profile_links_taps,
                        reach_follower, reach_non_follower
                    FROM fact_account_window_summary
                    WHERE window_days = 30
                    ORDER BY window_end_date_key DESC
                    LIMIT 3
                )
                """
            ).fetchone()

            bench_rows = conn.execute(
                """
                SELECT
                    username, display_name, peer_group, followers_count, media_count,
                    sampled_posts, posts_per_week, median_likes, median_comments,
                    median_public_eng, er_follower_pct,
                    reels_share_pct, carousel_share_pct, image_share_pct, updated_at
                FROM fact_competitor_benchmark
                ORDER BY er_follower_pct DESC NULLS LAST
                """
            ).fetchall()

        website_url = acc_row[3] if acc_row else None
        has_https = bool(website_url and str(website_url).strip().startswith("https://"))
        profile_seo = audit_profile_seo(
            name=acc_row[1] if acc_row else None,
            biography=acc_row[2] if acc_row else None,
            website=website_url,
        )

        own_posts = [m for m in catalog if not m["is_external_collab"] and (m["reach"] or 0) > 0]
        reels = [
            m
            for m in own_posts
            if m["media_product_type"] == "REELS" and m["reels_skip_rate"] is not None
        ]
        carousels = [m for m in own_posts if m["media_type"] == "CAROUSEL_ALBUM"]
        images = [m for m in own_posts if m["media_type"] == "IMAGE"]

        med_skip = _safe_median([m["reels_skip_rate"] for m in reels]) or 0.0
        last10_skip = _safe_median([m["reels_skip_rate"] for m in reels[:10]]) or med_skip
        med_watch_s = _safe_median([m["avg_watch_sec"] for m in reels]) or 0.0
        med_replay = _safe_median([m["replay_ratio"] for m in reels]) or 0.0
        med_sends_pct = _safe_median([m["sends_per_reach_pct"] for m in own_posts]) or 0.0
        med_save_carousel = _safe_median([m["save_rate_pct"] for m in carousels]) or 0.0
        med_save_image = _safe_median([m["save_rate_pct"] for m in images]) or 0.0
        med_er_reach = _safe_median([m["er_reach_pct"] for m in own_posts]) or 0.0
        med_er_fol = _safe_median([m["er_follower_pct"] for m in catalog]) or 0.0
        med_seo_score = _safe_median([m["seo_score"] for m in own_posts]) or 0.0

        posts_90d = [m for m in catalog if m["post_age_days"] <= 90]
        cadence_90d = round(len(posts_90d) / (90.0 / 7.0), 2)

        total_delta = int((win_rows[4] if win_rows else 0) or 0)
        total_taps = int((win_rows[5] if win_rows else 0) or 0)
        rf_total = int((win_rows[6] if win_rows else 0) or 0)
        rnf_total = int((win_rows[7] if win_rows else 0) or 0)
        nf_pct = (
            round(rnf_total / (rf_total + rnf_total) * 100.0, 1) if (rf_total + rnf_total) else 0.0
        )
        base_90d = max(1, followers_count - total_delta)
        annual_growth_pct = round((total_delta / base_90d) * (365.0 / 90.0) * 100.0, 1)

        boost_eligible_cnt = sum(1 for m in own_posts if m["boost_eligible"] is True)
        music_blocked_cnt = sum(1 for m in own_posts if m["media_audio_type"] == "MUSIC")
        elite_pct_int = round(
            sum(1 for r in reels if (r["reels_skip_rate"] or 99) < 50) / max(1, len(reels)) * 100
        )

        watch_diff_pct = round((med_watch_s / 8.5 - 1) * 100) if med_watch_s > 0 else -100
        sports_ratio = round(med_er_fol / 1.30, 1) if med_er_fol > 0 else 0.0
        ssl_note = "site em HTTPS ativo" if has_https else "site em HTTP sem SSL"
        cadence_note = (
            f"cadência atual ({cadence_90d}/sem) dentro da meta de 3–5 posts/sem."
            if 3.0 <= cadence_90d <= 5.0
            else f"cadência atual ({cadence_90d}/sem) fora da faixa ideal de 3–5 posts/sem."
        )
        growth_sign = "+" if annual_growth_pct >= 0 else ""

        tier_bench = resolve_account_tier(followers_count)
        med_reach_reels = _safe_median([m["reach"] for m in reels])
        med_reach_carousels = _safe_median([m["reach"] for m in carousels])
        med_reach_images = _safe_median([m["reach"] for m in images])
        account_tier_benchmark = {
            "tier": tier_bench["tier"],
            "followers_count": followers_count,
            "recommended_mix": tier_bench["recommended_mix"],
            "implication": tier_bench["implication"],
            "avg_skip_rate_benchmark_pct": tier_bench["avg_skip_rate_pct"],
            "own_skip_rate_pct": med_skip,
            "formats": [
                {
                    "format": "Reels",
                    "own_reach_rate_pct": (
                        round(med_reach_reels / followers_count * 100.0, 2)
                        if (med_reach_reels is not None and followers_count > 0)
                        else None
                    ),
                    "benchmark_reach_rate_pct": tier_bench["reels_reach_rate_pct"],
                    "n_posts": len(reels),
                },
                {
                    "format": "Carrosséis",
                    "own_reach_rate_pct": (
                        round(med_reach_carousels / followers_count * 100.0, 2)
                        if (med_reach_carousels is not None and followers_count > 0)
                        else None
                    ),
                    "benchmark_reach_rate_pct": tier_bench["carousel_reach_rate_pct"],
                    "n_posts": len(carousels),
                },
                {
                    "format": "Imagens Únicas",
                    "own_reach_rate_pct": (
                        round(med_reach_images / followers_count * 100.0, 2)
                        if (med_reach_images is not None and followers_count > 0)
                        else None
                    ),
                    "benchmark_reach_rate_pct": tier_bench["image_reach_rate_pct"],
                    "n_posts": len(images),
                },
            ],
        }

        decision_matrix = [
            {
                "id": "hook_strength",
                "objective": "1. Força do Gancho (Reels 3s)",
                "kpi_label": "Skip Rate Mediano",
                "current_value": f"{med_skip:.1f}% (últ. 10: {last10_skip:.1f}%)",
                "benchmark": (
                    f"Meta < 60% | Elite < 50% "
                    f"(Mercado {tier_bench['tier']}: {tier_bench['avg_skip_rate_pct']:.1f}%)"
                ),
                "status": "green" if med_skip < 50 else ("amber" if med_skip <= 60.5 else "red"),
                "diagnosis": (
                    f"Mediana em {med_skip:.1f}% frente à referência {tier_bench['tier']} "
                    f"({tier_bench['avg_skip_rate_pct']:.1f}%), com {elite_pct_int}% na faixa "
                    "elite (<50%)."
                ),
                "action": (
                    "Auditar curva de retenção no app Edits; abrir no 1ºs com movimento visual "
                    "+ texto em tela e validar ganchos em 1–2 Trial Reels/semana."
                ),
            },
            {
                "id": "narrative_retention",
                "objective": "2. Retenção Narrativa (Watch Time)",
                "kpi_label": "Avg Watch Time + Replay",
                "current_value": f"{med_watch_s:.2f}s · Replay {med_replay:.2f}x",
                "benchmark": "Meta > 8,5s | Janela ótima: 30s–179s (<3 min p/ descoberta)",
                "status": "green" if med_watch_s >= 8.5 else "red",
                "diagnosis": (
                    f"Retenção média em {med_watch_s:.2f}s "
                    f"({'+' if watch_diff_pct >= 0 else ''}{watch_diff_pct}% vs. meta de 8,5s). "
                    "Reels entre 45s–179s maximizam alcance; acima de 180s cai -49,3% em não-seg."
                    if med_watch_s >= 8.5
                    else (
                        f"Retenção em {med_watch_s:.2f}s abaixo da meta de 8,5s — "
                        "inserir 2–3 quebras narrativas e evitar introduções lentas."
                    )
                ),
                "action": (
                    "Operar Reels de descoberta entre 30s e 179s (sem cruzar 3 min) "
                    "com 2–3 pattern interrupts e áudio original do mar."
                ),
            },
            {
                "id": "unconnected_expansion",
                "objective": "3. Expansão Não-Seguidores (Dark Social / DM)",
                "kpi_label": "Sends/Reach + % Não-Seguidor",
                "current_value": f"{med_sends_pct:.2f}% sends · {nf_pct:.1f}% não-seg.",
                "benchmark": "Sinal nº 1 Mosseri (out/2026) · 84% usam DM no BR",
                "status": "green" if nf_pct >= 65 and med_sends_pct >= 0.8 else "amber",
                "diagnosis": (
                    f"{nf_pct:.1f}% do alcance vem de fora da base, impulsionado por "
                    "encaminhamentos privados (Dark Social) em grupos de tripulações."
                ),
                "action": (
                    "Submeter cada pauta ao teste: 'Qual comandante, marinheiro ou sócio "
                    "encaminharia este post no Direct?'"
                ),
            },
            {
                "id": "mid_funnel_saves",
                "objective": "4. Profundidade & Salvamentos (Carrosséis 2026)",
                "kpi_label": "Save Rate & Mix Carrossel",
                "current_value": (
                    f"Carrossel {med_save_carousel:.2f}% vs. Imagem {med_save_image:.2f}% "
                    f"({len(carousels)} álbuns)"
                ),
                "benchmark": "9× mais saves · 11–20 slides geram 32,2% breakout (Eden 2026)",
                "status": "green" if len(carousels) >= 15 and med_save_carousel >= 1.0 else "amber",
                "diagnosis": (
                    f"{len(carousels)} Carrosséis na amostra própria frente a {len(reels)} Reels — "
                    + (
                        "mix saudável; avançar guias completos para 11–20 slides."
                        if len(carousels) >= 15
                        else "subutilizando o formato campeão de salvamentos e breakout."
                    )
                ),
                "action": (
                    "Publicar Carrossel 3:4 (1080×1440) ou 4:5 com 8–14 slides (até 20 em guias) "
                    "+ 2º gancho no slide 2 e trilha sonora p/ entrar na aba Reels."
                ),
            },
            {
                "id": "dual_engagement",
                "objective": "5. Engajamento Duplo (Alcance & Seguidor)",
                "kpi_label": "ER/Alcance · ER/Seguidor",
                "current_value": f"{med_er_reach:.2f}% reach · {med_er_fol:.2f}% seg.",
                "benchmark": "ER/Reach ≥ 5,5% (Carrossel 6,9% Buffer) | ER/Seg. ≥ 1,30%",
                "status": "green" if med_er_reach >= 5.5 and med_er_fol >= 1.3 else "amber",
                "diagnosis": (
                    f"ER/Seguidor em {med_er_fol:.2f}% ({sports_ratio:.1f}× a mediana esportiva "
                    f"de 1,30%) e ER/Alcance em {med_er_reach:.2f}%."
                ),
                "action": (
                    "Responder comentários (+21% engajamento Buffer 2026) e incluir perguntas "
                    "autênticas na legenda (+37% comentários Metricool)."
                ),
            },
            {
                "id": "qualified_growth",
                "objective": "6. Aquisição & Cadência Sustentável",
                "kpi_label": "Crescimento Anualizado & Posts/Sem.",
                "current_value": (
                    f"{growth_sign}{annual_growth_pct:.1f}% a.a. · {cadence_90d} posts/sem."
                ),
                "benchmark": "+17% a +22% a.a. | Meta: 3 a 5 posts/sem (dobra ritmo Buffer)",
                "status": "green" if annual_growth_pct >= 17 and cadence_90d >= 3.0 else "amber",
                "diagnosis": (
                    f"Crescimento anualizado em {growth_sign}{annual_growth_pct:.1f}% "
                    f"(90% das contas BR postam ≤1×/sem), com {cadence_note}"
                ),
                "action": (
                    "Estabilizar grade 3–5×/sem: Segunda (Carrossel 8–14+ slides), "
                    "Quarta (Reel técnico/ciência) e Sexta (bastidor/prévia + Trial Reel)."
                ),
            },
            {
                "id": "direct_conversion",
                "objective": "7. Conversão DM, Social SEO & GEO (Google/IA)",
                "kpi_label": "Bio Taps (90d) + SEO Score",
                "current_value": f"{total_taps} cliques bio · SEO {med_seo_score:.0f}/100",
                "benchmark": "Comment-to-DM (2 passos) + Search Console + Bio GEO",
                "status": "red" if total_taps == 0 else ("green" if has_https else "amber"),
                "diagnosis": (
                    f"{total_taps} cliques na bio em 90d (link na bio sofre 80–90% de abandono), "
                    f"{ssl_note} e Perfil com {profile_seo['passed_count']}/"
                    f"{profile_seo['total_checks']} itens de SEO/GEO."
                ),
                "action": (
                    "Migrar conversão ativa para Comment-to-DM (API oficial, pedindo contato "
                    "digitado pós-fim do quick-reply em out/2026), conectar Google Search Console "
                    "e manter https://pescaicrj.com na Bio."
                ),
            },
            {
                "id": "boost_and_collab",
                "objective": "8. Collabs Aceitas, Elegibilidade Ads & Direitos Musicais",
                "kpi_label": "Elegíveis Boost vs. Bloqueio MUSIC",
                "current_value": f"{boost_eligible_cnt} elegíveis · {music_blocked_cnt} c/ MUSIC",
                "benchmark": "2–4 Collabs/mês (Emplifi) | 0 faixas MUSIC comerciais",
                "status": "amber" if music_blocked_cnt > 0 else "green",
                "diagnosis": (
                    f"{boost_eligible_cnt} posts próprios prontos para Ads/Partnership Ads"
                    + (
                        f", porém {music_blocked_cnt} Reels usam trilha MUSIC (bloqueio comercial)."
                        if music_blocked_cnt > 0
                        else " e zero bloqueios por trilha MUSIC."
                    )
                ),
                "action": (
                    "Priorizar Collabs aceitas de criadores/equipes, guardar export sem música "
                    "e usar apenas áudio original ou Meta Sound Collection."
                ),
            },
        ]

        benchmarks = [
            {
                "username": r[0],
                "display_name": r[1],
                "peer_group": r[2],
                "followers_count": int(r[3]) if r[3] is not None else None,
                "media_count": int(r[4]) if r[4] is not None else None,
                "sampled_posts": int(r[5] or 0),
                "posts_per_week": float(r[6]) if r[6] is not None else None,
                "median_likes": float(r[7] or 0),
                "median_comments": float(r[8] or 0),
                "median_public_eng": float(r[9] or 0),
                "er_follower_pct": float(r[10]) if r[10] is not None else None,
                "reels_share_pct": float(r[11] or 0),
                "carousel_share_pct": float(r[12] or 0),
                "image_share_pct": float(r[13] or 0),
                "updated_at": _iso_or_none(r[14]),
            }
            for r in bench_rows
        ]

        now_brt = datetime.now(BRT_TZ)
        cur_month = now_brt.month
        next_month = 1 if cur_month == 12 else cur_month + 1

        return {
            "decision_matrix": decision_matrix,
            "account_tier_benchmark": account_tier_benchmark,
            "frozen_baseline_90d": compute_frozen_baseline_90d(catalog),
            "profile_seo": profile_seo,
            "caption_seo_summary": {
                "median_seo_score": med_seo_score,
                "posts_excellent_75_plus": sum(1 for m in own_posts if m["seo_score"] >= 75),
                "posts_weak_below_50": sum(1 for m in own_posts if m["seo_score"] < 50),
                "total_own_posts": len(own_posts),
            },
            "cadence_summary": {
                "posts_last_90d": len(posts_90d),
                "posts_per_week": cadence_90d,
                "target_min": 3.0,
                "target_max": 5.0,
                "market_median_rival_iq": 3.7,
            },
            "seasonal_radar": {
                "current_month": {"month": cur_month, **MONTHLY_CALENDAR_ICRJ[cur_month]},
                "next_month": {"month": next_month, **MONTHLY_CALENDAR_ICRJ[next_month]},
                "full_calendar": [
                    {"month": m, **MONTHLY_CALENDAR_ICRJ[m]} for m in range(1, 13)
                ],
                "tournament_10d_playbook": list(TOURNAMENT_10_DAY_PLAYBOOK),
            },
            "competitor_benchmarks": benchmarks,
            "dm_attribution_templates": [
                {
                    "channel": "Link na Bio (Inscrições)",
                    "url": "https://ig.me/m/pesca.icrj?ref=src=bio_camp=inscricoes2026",
                },
                {
                    "channel": "Story Sticker (Torneio Oceânica)",
                    "url": "https://ig.me/m/pesca.icrj?ref=src=story_camp=oceanica2026",
                },
                {
                    "channel": "QR Code no Cais (Urca / Cabo Frio)",
                    "url": "https://ig.me/m/pesca.icrj?ref=src=qrcode_cais_camp=etapa",
                },
            ],
        }

    return api_cache.get_or_compute(f"strategy:{datetime.now(BRT_TZ).month}", (db_path,), _compute)


def build_compliance(db_path: Path) -> dict[str, Any]:
    def _compute() -> dict[str, Any]:
        with open_readonly_with_retry(db_path) as conn:
            rows = conn.execute(
                """
                SELECT
                    ig_media_id, published_at_brt, media_product_type, is_external_collab,
                    hashtag_count, media_audio_type, seo_score, boost_eligible,
                    editorial_pillar, fishing_modality, permalink
                FROM dim_media
                WHERE hashtag_count > 5 OR media_audio_type = 'MUSIC'
                ORDER BY published_at_brt DESC
                """
            ).fetchall()

        alerts: list[dict[str, Any]] = []
        hashtag_alerts = 0
        music_alerts = 0
        own_music_alerts = 0
        collab_hashtag_alerts = 0

        for r in rows:
            is_collab = bool(r[3])
            h_count = int(r[4] or 0)
            audio = r[5]
            reasons: list[str] = []
            if h_count > 5:
                hashtag_alerts += 1
                if is_collab:
                    collab_hashtag_alerts += 1
                reasons.append(f"Hashtags ({h_count} > 5)")
            if audio == "MUSIC":
                music_alerts += 1
                if not is_collab:
                    own_music_alerts += 1
                reasons.append("Áudio MUSIC")

            alerts.append(
                {
                    "ig_media_id": str(r[0]),
                    "published_at_brt": _iso_or_none(r[1]),
                    "media_product_type": r[2],
                    "is_external_collab": is_collab,
                    "hashtag_count": h_count,
                    "media_audio_type": audio,
                    "seo_score": int(r[6] or 0),
                    "boost_eligible": bool(r[7]) if r[7] is not None else None,
                    "editorial_pillar": r[8],
                    "fishing_modality": r[9],
                    "permalink": r[10],
                    "reasons": reasons,
                }
            )

        insights_md = ""
        insights_updated_at: str | None = None
        if INSIGHTS_MD_PATH.exists():
            insights_md = INSIGHTS_MD_PATH.read_text(encoding="utf-8")
            mtime = datetime.fromtimestamp(INSIGHTS_MD_PATH.stat().st_mtime, tz=UTC)
            insights_updated_at = mtime.isoformat()

        return {
            "summary": {
                "total_alerts": len(alerts),
                "hashtag_alerts": hashtag_alerts,
                "music_alerts": music_alerts,
                "own_music_alerts": own_music_alerts,
                "collab_hashtag_alerts": collab_hashtag_alerts,
            },
            "alerts": alerts,
            "governance_cadence": list(GOVERNANCE_CADENCE_2026),
            "insights_markdown": insights_md,
            "insights_updated_at": insights_updated_at,
        }

    return api_cache.get_or_compute("compliance", (db_path, INSIGHTS_MD_PATH), _compute)
