"""Esquema Estrela DuckDB expandido — Pesca ICRJ Analytics (v27.0 + Dossiê 2026)."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import duckdb

from src.config import MONOREPO_ROOT

DEFAULT_DB_PATH = MONOREPO_ROOT / "data" / "warehouse" / "pesca_icrj.duckdb"

# Calendário oficial ICRJ (Dossiê Estratégico pág. 16-19):
# Jan: Cabo Frio Marlin Invitational
# Abr: OWC Costa Rica e Festa Oceânica
# Abr-Jun: Pesca Costeira
# Mai, Jul, Set, Out, Nov: Pesca de Cais (5 etapas)
# Mai-Jun, Ago-Set: Open 25 (Iscas Artificiais & Invitational)
# Jul: Pesca Submarina (Aniversário ICRJ)
# Out: Abertura Oceânica & Marlin Rio
# Nov-Dez: Peixes de Bico, Oceano, Outboard Division & Offshore 27,5'
ICRJ_TOURNAMENT_MONTHS: frozenset[int] = frozenset({1, 4, 5, 6, 7, 8, 9, 10, 11, 12})

# Defesos sazonais RJ (além da proibição permanente de Mero e Lagosta o ano todo):
# Mai-Jun: Robalo (verificar regras estuarinas locais FIPERJ/IBAMA)
# Ago-Set: Grandes Peixes Recifais (Badejos, Garoupa, Caranha)
# Set-Out: Cherne-verdadeiro e Peixe-batata
# Out-Dez: Caranguejo-uçá (machos out-nov; fêmeas out-dez)
DEFESO_ALERT_MONTHS: frozenset[int] = frozenset({5, 6, 8, 9, 10, 11, 12})

DDL_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS dim_account (
        account_sk INTEGER PRIMARY KEY,
        ig_user_id VARCHAR NOT NULL UNIQUE,
        username VARCHAR,
        name VARCHAR,
        biography VARCHAR,
        website VARCHAR,
        followers_count INTEGER,
        follows_count INTEGER,
        media_count INTEGER,
        updated_at TIMESTAMP NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS dim_media (
        media_sk INTEGER PRIMARY KEY,
        ig_media_id VARCHAR NOT NULL UNIQUE,
        owner_username VARCHAR,
        is_external_collab BOOLEAN NOT NULL DEFAULT FALSE,
        media_type VARCHAR,
        media_product_type VARCHAR,
        published_at_utc TIMESTAMP,
        published_at_brt TIMESTAMP,
        media_audio_type VARCHAR,
        hashtag_count INTEGER NOT NULL DEFAULT 0,
        has_location BOOLEAN NOT NULL DEFAULT FALSE,
        is_shared_to_feed BOOLEAN,
        is_ai_generated BOOLEAN,
        carousel_children_count INTEGER,
        boost_eligible BOOLEAN,
        seo_score INTEGER,
        editorial_pillar VARCHAR,
        fishing_modality VARCHAR,
        caption VARCHAR,
        permalink VARCHAR
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS dim_date (
        date_key INTEGER PRIMARY KEY,
        full_date DATE NOT NULL UNIQUE,
        day_of_week INTEGER NOT NULL,
        month INTEGER NOT NULL,
        quarter INTEGER NOT NULL,
        is_weekend BOOLEAN NOT NULL,
        icrj_tournament_flag BOOLEAN NOT NULL,
        defeso_alert_flag BOOLEAN NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fact_account_daily_snapshot (
        account_sk INTEGER NOT NULL,
        date_key INTEGER NOT NULL,
        followers_count INTEGER,
        delta_followers INTEGER,
        reach BIGINT,
        views BIGINT,
        accounts_engaged BIGINT,
        follows BIGINT,
        unfollows BIGINT,
        profile_links_taps BIGINT,
        reach_follower BIGINT,
        reach_non_follower BIGINT,
        PRIMARY KEY (account_sk, date_key)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fact_account_window_summary (
        account_sk INTEGER NOT NULL,
        window_end_date_key INTEGER NOT NULL,
        window_days INTEGER NOT NULL,
        since_utc TIMESTAMP NOT NULL,
        until_utc TIMESTAMP NOT NULL,
        reach BIGINT,
        views BIGINT,
        accounts_engaged BIGINT,
        total_interactions BIGINT,
        follows BIGINT,
        unfollows BIGINT,
        delta_followers BIGINT,
        profile_links_taps BIGINT,
        reach_follower BIGINT,
        reach_non_follower BIGINT,
        reach_reels BIGINT,
        reach_carousel BIGINT,
        reach_post BIGINT,
        reach_story BIGINT,
        views_reels BIGINT,
        views_carousel BIGINT,
        views_post BIGINT,
        views_story BIGINT,
        PRIMARY KEY (account_sk, window_end_date_key, window_days)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fact_online_followers (
        account_sk INTEGER NOT NULL,
        hour_utc INTEGER NOT NULL,
        hour_brt INTEGER NOT NULL,
        avg_online_followers DOUBLE NOT NULL,
        days_sampled INTEGER NOT NULL,
        updated_at TIMESTAMP NOT NULL,
        PRIMARY KEY (account_sk, hour_brt)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fact_media_performance_cohort (
        media_sk INTEGER NOT NULL,
        snapshot_date_key INTEGER NOT NULL,
        cohort_label VARCHAR NOT NULL,
        post_age_days INTEGER NOT NULL,
        views BIGINT,
        reach BIGINT,
        likes BIGINT,
        comments BIGINT,
        shares BIGINT,
        saved BIGINT,
        reposts BIGINT,
        follows BIGINT,
        profile_visits BIGINT,
        bio_link_clicked BIGINT,
        reels_avg_watch_time_ms BIGINT,
        reels_total_view_time_ms BIGINT,
        reels_skip_rate DOUBLE,
        total_views BIGINT,
        total_likes BIGINT,
        total_comments BIGINT,
        paid_views BIGINT,
        PRIMARY KEY (media_sk, snapshot_date_key)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fact_story_insights (
        story_media_id VARCHAR PRIMARY KEY,
        published_at_brt TIMESTAMP,
        duration_sec INTEGER,
        views INTEGER,
        reach INTEGER,
        likes INTEGER,
        shares INTEGER,
        replies INTEGER,
        profile_visits INTEGER,
        sticker_taps INTEGER,
        navigation INTEGER,
        tap_forward INTEGER,
        tap_back INTEGER,
        tap_exit INTEGER,
        swipe_forward INTEGER,
        link_clicks INTEGER,
        follows INTEGER,
        low_volume_flag BOOLEAN NOT NULL DEFAULT FALSE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fact_audience_demographics (
        account_sk INTEGER NOT NULL,
        week_key VARCHAR NOT NULL,
        dimension_type VARCHAR NOT NULL,
        dimension_value VARCHAR NOT NULL,
        count BIGINT NOT NULL,
        PRIMARY KEY (account_sk, week_key, dimension_type, dimension_value)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fact_engaged_demographics (
        account_sk INTEGER NOT NULL,
        week_key VARCHAR NOT NULL,
        dimension_type VARCHAR NOT NULL,
        dimension_value VARCHAR NOT NULL,
        count BIGINT NOT NULL,
        PRIMARY KEY (account_sk, week_key, dimension_type, dimension_value)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fact_media_comments (
        comment_id VARCHAR PRIMARY KEY,
        media_sk INTEGER NOT NULL,
        author_hash_sha256 VARCHAR NOT NULL,
        text VARCHAR,
        pii_scrubbed BOOLEAN NOT NULL DEFAULT FALSE,
        has_friend_mention BOOLEAN NOT NULL DEFAULT FALSE,
        like_count INTEGER,
        published_at_utc TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fact_competitor_benchmark (
        username VARCHAR PRIMARY KEY,
        display_name VARCHAR,
        peer_group VARCHAR NOT NULL,
        followers_count BIGINT,
        media_count BIGINT,
        sampled_posts INTEGER NOT NULL DEFAULT 0,
        posts_per_week DOUBLE,
        median_likes DOUBLE,
        median_comments DOUBLE,
        median_public_eng DOUBLE,
        er_follower_pct DOUBLE,
        reels_share_pct DOUBLE,
        carousel_share_pct DOUBLE,
        image_share_pct DOUBLE,
        updated_at TIMESTAMP NOT NULL
    )
    """,
)

# Migrações incrementais idempotentes para bancos já existentes da Sprint 1
ALTER_MIGRATIONS: tuple[str, ...] = (
    "ALTER TABLE dim_account ADD COLUMN IF NOT EXISTS name VARCHAR",
    "ALTER TABLE dim_account ADD COLUMN IF NOT EXISTS biography VARCHAR",
    "ALTER TABLE dim_account ADD COLUMN IF NOT EXISTS website VARCHAR",
    "ALTER TABLE dim_media ADD COLUMN IF NOT EXISTS is_shared_to_feed BOOLEAN",
    "ALTER TABLE dim_media ADD COLUMN IF NOT EXISTS is_ai_generated BOOLEAN",
    "ALTER TABLE dim_media ADD COLUMN IF NOT EXISTS carousel_children_count INTEGER",
    "ALTER TABLE dim_media ADD COLUMN IF NOT EXISTS boost_eligible BOOLEAN",
    "ALTER TABLE dim_media ADD COLUMN IF NOT EXISTS seo_score INTEGER",
    "ALTER TABLE fact_media_performance_cohort ADD COLUMN IF NOT EXISTS bio_link_clicked BIGINT",
    "ALTER TABLE fact_media_performance_cohort ADD COLUMN IF NOT EXISTS total_likes BIGINT",
    "ALTER TABLE fact_media_performance_cohort ADD COLUMN IF NOT EXISTS total_comments BIGINT",
    "ALTER TABLE fact_media_performance_cohort ADD COLUMN IF NOT EXISTS paid_views BIGINT",
    "ALTER TABLE fact_story_insights ADD COLUMN IF NOT EXISTS tap_forward INTEGER",
    "ALTER TABLE fact_story_insights ADD COLUMN IF NOT EXISTS tap_back INTEGER",
    "ALTER TABLE fact_story_insights ADD COLUMN IF NOT EXISTS tap_exit INTEGER",
    "ALTER TABLE fact_story_insights ADD COLUMN IF NOT EXISTS swipe_forward INTEGER",
    (
        "ALTER TABLE fact_media_comments "
        "ADD COLUMN IF NOT EXISTS pii_scrubbed BOOLEAN DEFAULT FALSE"
    ),
    (
        "ALTER TABLE fact_media_comments "
        "ADD COLUMN IF NOT EXISTS has_friend_mention BOOLEAN DEFAULT FALSE"
    ),
)


def get_connection(
    db_path: Path | None = None,
    *,
    read_only: bool = False,
) -> duckdb.DuckDBPyConnection:
    """Abre conexão DuckDB com o warehouse local."""
    target_path = db_path or DEFAULT_DB_PATH
    if not read_only:
        target_path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(target_path), read_only=read_only)


def seed_dim_date(
    conn: duckdb.DuckDBPyConnection,
    start_date: date = date(2025, 1, 1),
    end_date: date = date(2027, 12, 31),
) -> int:
    """Popula dim_date de forma idempotente no intervalo [start_date, end_date]."""
    expected_days = (end_date - start_date).days + 1
    existing_row = conn.execute(
        "SELECT COUNT(*) FROM dim_date WHERE full_date BETWEEN ? AND ?",
        [start_date, end_date],
    ).fetchone()
    if existing_row and int(existing_row[0]) == expected_days:
        return expected_days

    rows: list[tuple[int, date, int, int, int, bool, bool, bool]] = []
    current = start_date
    while current <= end_date:
        date_key = int(current.strftime("%Y%m%d"))
        day_of_week = current.isoweekday()
        month = current.month
        quarter = (month - 1) // 3 + 1
        is_weekend = day_of_week >= 6
        icrj_tournament_flag = month in ICRJ_TOURNAMENT_MONTHS
        defeso_alert_flag = month in DEFESO_ALERT_MONTHS
        rows.append(
            (
                date_key,
                current,
                day_of_week,
                month,
                quarter,
                is_weekend,
                icrj_tournament_flag,
                defeso_alert_flag,
            )
        )
        current += timedelta(days=1)

    conn.execute("BEGIN TRANSACTION")
    try:
        conn.executemany(
            """
            INSERT INTO dim_date (
                date_key,
                full_date,
                day_of_week,
                month,
                quarter,
                is_weekend,
                icrj_tournament_flag,
                defeso_alert_flag
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (date_key) DO UPDATE SET
                full_date = EXCLUDED.full_date,
                day_of_week = EXCLUDED.day_of_week,
                month = EXCLUDED.month,
                quarter = EXCLUDED.quarter,
                is_weekend = EXCLUDED.is_weekend,
                icrj_tournament_flag = EXCLUDED.icrj_tournament_flag,
                defeso_alert_flag = EXCLUDED.defeso_alert_flag
            """,
            rows,
        )
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return len(rows)


def init_warehouse(db_path: Path | None = None) -> Path:
    """Cria/migra todas as tabelas do Esquema Estrela e popula dim_date (2025-2027)."""
    target_path = db_path or DEFAULT_DB_PATH
    with get_connection(target_path, read_only=False) as conn:
        for ddl in DDL_STATEMENTS:
            conn.execute(ddl)
        for alter_sql in ALTER_MIGRATIONS:
            conn.execute(alter_sql)
        seed_dim_date(conn)
    return target_path


if __name__ == "__main__":
    warehouse_path = init_warehouse()
    print(f"Warehouse DuckDB inicializado/migrado com sucesso em: {warehouse_path}")
