"""Seed opcional e idempotente de Stories históricos (CSV Meta Business Suite)."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from src.config import MONOREPO_ROOT
from src.db.schema import DEFAULT_DB_PATH, get_connection, init_warehouse

DEFAULT_RAW_DIR = MONOREPO_ROOT / "data" / "raw"
META_EXPORT_TZ = ZoneInfo("America/Los_Angeles")
BRT_TZ = ZoneInfo("America/Sao_Paulo")


def _parse_int_metric(raw_value: str | None) -> tuple[int | None, bool]:
    """Converte métrica inteira; trata vazio como None e -1 como (None, low_volume=True)."""
    if raw_value is None:
        return None, False
    cleaned = raw_value.strip().replace(",", "")
    if not cleaned:
        return None, False
    try:
        value = int(float(cleaned))
    except ValueError:
        return None, False
    if value < 0:
        return None, True
    return value, False


def _parse_publish_time_to_brt(raw_ts: str | None) -> datetime | None:
    """Converte 'Publish time' do CSV da Meta (America/Los_Angeles ou ISO) para BRT naive."""
    if not raw_ts or not raw_ts.strip():
        return None
    cleaned = raw_ts.strip()

    # Formato padrão do export CSV do Meta Business Suite: MM/DD/YYYY HH:MM
    for fmt in ("%m/%d/%Y %H:%M", "%m/%d/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            naive_dt = datetime.strptime(cleaned, fmt)
            aware_dt = naive_dt.replace(tzinfo=META_EXPORT_TZ)
            return aware_dt.astimezone(BRT_TZ).replace(tzinfo=None)
        except ValueError:
            continue

    # Fallback ISO-8601 com timezone
    try:
        iso_dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        if iso_dt.tzinfo is None:
            iso_dt = iso_dt.replace(tzinfo=META_EXPORT_TZ)
        return iso_dt.astimezone(BRT_TZ).replace(tzinfo=None)
    except ValueError:
        return None


def _is_stories_csv(csv_path: Path) -> bool:
    """Verifica se o CSV possui o cabeçalho esperado de export de Stories da Meta."""
    try:
        with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            header = next(reader, None)
    except OSError:
        return False
    if not header:
        return False
    normalized = {col.strip() for col in header}
    return {"Post ID", "Publish time", "Post type"}.issubset(normalized)


def seed_stories_from_csv(
    raw_dir: Path | None = None,
    db_path: Path | None = None,
) -> int:
    """Importa todos os CSVs de Stories encontrados em data/raw para fact_story_insights."""
    target_raw_dir = raw_dir or DEFAULT_RAW_DIR
    target_db_path = db_path or DEFAULT_DB_PATH

    if not target_raw_dir.exists():
        print(f"[INFO] Diretório {target_raw_dir} não encontrado. Seed de Stories ignorado.")
        return 0

    csv_files = sorted(
        path for path in target_raw_dir.glob("*.csv") if _is_stories_csv(path)
    )
    if not csv_files:
        print(f"[INFO] Nenhum CSV de Stories encontrado em {target_raw_dir}. Seguindo sem seed.")
        return 0

    init_warehouse(target_db_path)

    rows_to_upsert: list[tuple[object, ...]] = []
    for csv_path in csv_files:
        file_rows = 0
        with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, restval="")
            for row in reader:
                post_type = (row.get("Post type") or "").strip().lower()
                if post_type and "story" not in post_type:
                    continue

                story_id = (row.get("Post ID") or "").strip()
                if not story_id:
                    continue

                published_brt = _parse_publish_time_to_brt(row.get("Publish time"))
                duration_sec, _ = _parse_int_metric(row.get("Duration (sec)"))

                views, lv_views = _parse_int_metric(row.get("Views"))
                reach, lv_reach = _parse_int_metric(row.get("Reach"))
                likes, lv_likes = _parse_int_metric(row.get("Likes"))
                shares, lv_shares = _parse_int_metric(row.get("Shares"))
                replies, lv_replies = _parse_int_metric(row.get("Replies"))
                profile_visits, lv_pv = _parse_int_metric(row.get("Profile visits"))
                sticker_taps, lv_st = _parse_int_metric(row.get("Sticker taps"))
                navigation, lv_nav = _parse_int_metric(row.get("Navigation"))
                link_clicks, lv_lc = _parse_int_metric(row.get("Link clicks"))
                follows, lv_fol = _parse_int_metric(row.get("Follows"))

                data_comment = (row.get("Data comment") or "").strip().lower()
                low_volume_flag = any(
                    (
                        lv_views,
                        lv_reach,
                        lv_likes,
                        lv_shares,
                        lv_replies,
                        lv_pv,
                        lv_st,
                        lv_nav,
                        lv_lc,
                        lv_fol,
                        "too low" in data_comment,
                        "fewer than" in data_comment,
                    )
                )

                rows_to_upsert.append(
                    (
                        story_id,
                        published_brt,
                        duration_sec,
                        views,
                        reach,
                        likes,
                        shares,
                        replies,
                        profile_visits,
                        sticker_taps,
                        navigation,
                        link_clicks,
                        follows,
                        low_volume_flag,
                    )
                )
                file_rows += 1
        print(f"[STORIES SEED] Arquivo lido: {csv_path.name} ({file_rows} stories)")

    if not rows_to_upsert:
        print("[INFO] Nenhum registro de Story válido encontrado nos CSVs.")
        return 0

    with get_connection(target_db_path, read_only=False) as conn:
        conn.execute("BEGIN TRANSACTION")
        try:
            conn.executemany(
                """
                INSERT INTO fact_story_insights (
                    story_media_id,
                    published_at_brt,
                    duration_sec,
                    views,
                    reach,
                    likes,
                    shares,
                    replies,
                    profile_visits,
                    sticker_taps,
                    navigation,
                    link_clicks,
                    follows,
                    low_volume_flag
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (story_media_id) DO UPDATE SET
                    published_at_brt = COALESCE(
                        EXCLUDED.published_at_brt, fact_story_insights.published_at_brt
                    ),
                    duration_sec = COALESCE(
                        EXCLUDED.duration_sec, fact_story_insights.duration_sec
                    ),
                    views = COALESCE(EXCLUDED.views, fact_story_insights.views),
                    reach = COALESCE(EXCLUDED.reach, fact_story_insights.reach),
                    likes = COALESCE(EXCLUDED.likes, fact_story_insights.likes),
                    shares = COALESCE(EXCLUDED.shares, fact_story_insights.shares),
                    replies = COALESCE(EXCLUDED.replies, fact_story_insights.replies),
                    profile_visits = COALESCE(
                        EXCLUDED.profile_visits, fact_story_insights.profile_visits
                    ),
                    sticker_taps = COALESCE(
                        EXCLUDED.sticker_taps, fact_story_insights.sticker_taps
                    ),
                    navigation = COALESCE(EXCLUDED.navigation, fact_story_insights.navigation),
                    link_clicks = COALESCE(
                        EXCLUDED.link_clicks, fact_story_insights.link_clicks
                    ),
                    follows = COALESCE(EXCLUDED.follows, fact_story_insights.follows),
                    low_volume_flag = (
                        EXCLUDED.low_volume_flag OR fact_story_insights.low_volume_flag
                    )
                """,
                rows_to_upsert,
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise

    print(
        f"[STORIES SEED] Concluído: {len(rows_to_upsert)} registros upserted em "
        f"fact_story_insights ({len(csv_files)} arquivo(s))."
    )
    return len(rows_to_upsert)


def main() -> None:
    seed_stories_from_csv()


if __name__ == "__main__":
    main()
