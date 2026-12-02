"""Camada de persistência DuckDB em lote (Esquema Estrela Pesca ICRJ)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Any

import duckdb

from src.transform.lgpd import scrub_comment_lgpd


@contextmanager
def transaction(conn: duckdb.DuckDBPyConnection) -> Iterator[duckdb.DuckDBPyConnection]:
    """Executa operações de escrita agrupadas em uma única transação DuckDB."""
    conn.execute("BEGIN TRANSACTION")
    try:
        yield conn
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise


def upsert_account(
    conn: duckdb.DuckDBPyConnection,
    *,
    ig_user_id: str,
    username: str | None,
    name: str | None,
    biography: str | None,
    website: str | None,
    followers_count: int | None,
    follows_count: int | None,
    media_count: int | None,
    updated_at_utc: datetime,
) -> int:
    row = conn.execute(
        "SELECT account_sk FROM dim_account WHERE ig_user_id = ?",
        [ig_user_id],
    ).fetchone()
    if row is not None:
        account_sk = int(row[0])
        conn.execute(
            """
            UPDATE dim_account
            SET username = ?,
                name = ?,
                biography = ?,
                website = ?,
                followers_count = ?,
                follows_count = ?,
                media_count = ?,
                updated_at = ?
            WHERE account_sk = ?
            """,
            [
                username,
                name,
                biography,
                website,
                followers_count,
                follows_count,
                media_count,
                updated_at_utc,
                account_sk,
            ],
        )
        return account_sk

    next_sk_row = conn.execute(
        "SELECT COALESCE(MAX(account_sk), 0) + 1 FROM dim_account"
    ).fetchone()
    account_sk = int(next_sk_row[0]) if next_sk_row else 1
    conn.execute(
        """
        INSERT INTO dim_account (
            account_sk, ig_user_id, username, name, biography, website,
            followers_count, follows_count, media_count, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            account_sk,
            ig_user_id,
            username,
            name,
            biography,
            website,
            followers_count,
            follows_count,
            media_count,
            updated_at_utc,
        ],
    )
    return account_sk


DAILY_SNAPSHOT_UPSERT_SQL = """
INSERT INTO fact_account_daily_snapshot (
    account_sk, date_key, followers_count, delta_followers,
    reach, views, accounts_engaged, follows, unfollows,
    profile_links_taps, reach_follower, reach_non_follower
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (account_sk, date_key) DO UPDATE SET
    followers_count = COALESCE(
        EXCLUDED.followers_count, fact_account_daily_snapshot.followers_count
    ),
    delta_followers = COALESCE(
        EXCLUDED.delta_followers, fact_account_daily_snapshot.delta_followers
    ),
    reach = COALESCE(EXCLUDED.reach, fact_account_daily_snapshot.reach),
    views = COALESCE(EXCLUDED.views, fact_account_daily_snapshot.views),
    accounts_engaged = COALESCE(
        EXCLUDED.accounts_engaged, fact_account_daily_snapshot.accounts_engaged
    ),
    follows = COALESCE(EXCLUDED.follows, fact_account_daily_snapshot.follows),
    unfollows = COALESCE(EXCLUDED.unfollows, fact_account_daily_snapshot.unfollows),
    profile_links_taps = COALESCE(
        EXCLUDED.profile_links_taps, fact_account_daily_snapshot.profile_links_taps
    ),
    reach_follower = COALESCE(
        EXCLUDED.reach_follower, fact_account_daily_snapshot.reach_follower
    ),
    reach_non_follower = COALESCE(
        EXCLUDED.reach_non_follower, fact_account_daily_snapshot.reach_non_follower
    )
"""


def upsert_account_daily_snapshots_batch(
    conn: duckdb.DuckDBPyConnection,
    rows: list[tuple[Any, ...]],
) -> int:
    if not rows:
        return 0
    with transaction(conn):
        conn.executemany(DAILY_SNAPSHOT_UPSERT_SQL, rows)
    return len(rows)


def reset_daily_snapshot_metrics_from(
    conn: duckdb.DuckDBPyConnection,
    account_sk: int,
    min_date_key: int,
) -> None:
    """Limpa métricas apenas dentro da janela de backfill, preservando histórico mais antigo."""
    conn.execute(
        """
        UPDATE fact_account_daily_snapshot
        SET reach = NULL, views = NULL, accounts_engaged = NULL,
            follows = NULL, unfollows = NULL, profile_links_taps = NULL,
            reach_follower = NULL, reach_non_follower = NULL, delta_followers = NULL
        WHERE account_sk = ? AND date_key >= ?
        """,
        [account_sk, min_date_key],
    )


def upsert_window_summary(conn: duckdb.DuckDBPyConnection, row: tuple[Any, ...]) -> None:
    conn.execute(
        """
        INSERT OR REPLACE INTO fact_account_window_summary (
            account_sk, window_end_date_key, window_days, since_utc, until_utc,
            reach, views, accounts_engaged, total_interactions,
            follows, unfollows, delta_followers, profile_links_taps,
            reach_follower, reach_non_follower,
            reach_reels, reach_carousel, reach_post, reach_story,
            views_reels, views_carousel, views_post, views_story
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        list(row),
    )


def upsert_online_followers(
    conn: duckdb.DuckDBPyConnection,
    rows: list[tuple[int, int, int, float, int, datetime]],
) -> int:
    if not rows:
        return 0
    with transaction(conn):
        conn.executemany(
            """
            INSERT OR REPLACE INTO fact_online_followers (
                account_sk, hour_utc, hour_brt, avg_online_followers, days_sampled, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
    return len(rows)


def upsert_demographics(
    conn: duckdb.DuckDBPyConnection,
    table_name: str,
    rows: list[tuple[int, str, str, str, int]],
) -> int:
    if not rows:
        return 0
    if table_name not in {"fact_audience_demographics", "fact_engaged_demographics"}:
        raise ValueError(f"Tabela demográfica inválida: {table_name}")
    with transaction(conn):
        conn.executemany(
            f"""
            INSERT OR REPLACE INTO {table_name} (
                account_sk, week_key, dimension_type, dimension_value, count
            ) VALUES (?, ?, ?, ?, ?)
            """,
            rows,
        )
    return len(rows)


def load_media_sk_map(conn: duckdb.DuckDBPyConnection) -> tuple[dict[str, int], int]:
    """Carrega mapa existente ig_media_id -> media_sk e próximo SK disponível em uma única query."""
    rows = conn.execute("SELECT ig_media_id, media_sk FROM dim_media").fetchall()
    mapping = {str(mid): int(sk) for mid, sk in rows}
    next_sk = max(mapping.values(), default=0) + 1
    return mapping, next_sk


def persist_media_pipeline_batch(
    conn: duckdb.DuckDBPyConnection,
    *,
    media_updates: list[tuple[Any, ...]],
    media_inserts: list[tuple[Any, ...]],
    cohort_rows: list[tuple[Any, ...]],
    comment_rows: list[tuple[Any, ...]],
) -> None:
    """Grava dim_media, fact_media_performance_cohort e fact_media_comments em transação única."""
    with transaction(conn):
        if media_updates:
            conn.executemany(
                """
                UPDATE dim_media
                SET owner_username = ?,
                    is_external_collab = ?,
                    media_type = ?,
                    media_product_type = ?,
                    published_at_utc = ?,
                    published_at_brt = ?,
                    media_audio_type = COALESCE(?, media_audio_type),
                    hashtag_count = ?,
                    has_location = ?,
                    is_shared_to_feed = COALESCE(?, is_shared_to_feed),
                    carousel_children_count = COALESCE(?, carousel_children_count),
                    boost_eligible = COALESCE(?, boost_eligible),
                    seo_score = ?,
                    editorial_pillar = ?,
                    fishing_modality = ?,
                    caption = ?,
                    permalink = ?
                WHERE media_sk = ?
                """,
                media_updates,
            )
        if media_inserts:
            conn.executemany(
                """
                INSERT INTO dim_media (
                    media_sk, ig_media_id, owner_username, is_external_collab,
                    media_type, media_product_type, published_at_utc, published_at_brt,
                    media_audio_type, hashtag_count, has_location,
                    is_shared_to_feed, is_ai_generated, carousel_children_count,
                    boost_eligible, seo_score,
                    editorial_pillar, fishing_modality, caption, permalink
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?)
                """,
                media_inserts,
            )
        if cohort_rows:
            conn.executemany(
                """
                INSERT OR REPLACE INTO fact_media_performance_cohort (
                    media_sk, snapshot_date_key, cohort_label, post_age_days,
                    views, reach, likes, comments, shares, saved, reposts,
                    follows, profile_visits, bio_link_clicked,
                    reels_avg_watch_time_ms, reels_total_view_time_ms, reels_skip_rate,
                    total_views, total_likes, total_comments, paid_views
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?)
                """,
                cohort_rows,
            )
        if comment_rows:
            conn.executemany(
                """
                INSERT OR REPLACE INTO fact_media_comments (
                    comment_id, media_sk, author_hash_sha256, text,
                    pii_scrubbed, has_friend_mention, like_count, published_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                comment_rows,
            )


def scrub_existing_comments_lgpd(conn: duckdb.DuckDBPyConnection) -> int:
    """Garante sanitização retroativa de @menções e PII apenas quando houver alteração real."""
    rows = conn.execute(
        """
        SELECT
            comment_id,
            text,
            COALESCE(pii_scrubbed, FALSE),
            COALESCE(has_friend_mention, FALSE)
        FROM fact_media_comments
        WHERE text IS NOT NULL
        """
    ).fetchall()
    updates: list[tuple[str | None, bool, bool, str]] = []
    for comment_id, raw_text, prev_scrubbed, prev_has_friend in rows:
        scrubbed, changed, has_friend = scrub_comment_lgpd(raw_text)
        next_scrubbed = bool(prev_scrubbed or changed)
        next_has_friend = bool(prev_has_friend or has_friend)
        if (
            changed
            or next_scrubbed != bool(prev_scrubbed)
            or next_has_friend != bool(prev_has_friend)
        ):
            updates.append((scrubbed, next_scrubbed, next_has_friend, str(comment_id)))

    if updates:
        with transaction(conn):
            conn.executemany(
                """
                UPDATE fact_media_comments
                SET text = ?, pii_scrubbed = ?, has_friend_mention = ?
                WHERE comment_id = ?
                """,
                updates,
            )
    return len(updates)


def upsert_stories_batch(
    conn: duckdb.DuckDBPyConnection,
    rows: list[tuple[Any, ...]],
) -> int:
    if not rows:
        return 0
    with transaction(conn):
        conn.executemany(
            """
            INSERT INTO fact_story_insights (
                story_media_id, published_at_brt, duration_sec,
                views, reach, likes, shares, replies,
                profile_visits, sticker_taps, navigation,
                tap_forward, tap_back, tap_exit, swipe_forward,
                link_clicks, follows, low_volume_flag
            ) VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, NULL, ?, ?)
            ON CONFLICT (story_media_id) DO UPDATE SET
                published_at_brt = COALESCE(
                    EXCLUDED.published_at_brt, fact_story_insights.published_at_brt
                ),
                views = COALESCE(EXCLUDED.views, fact_story_insights.views),
                reach = COALESCE(EXCLUDED.reach, fact_story_insights.reach),
                likes = COALESCE(EXCLUDED.likes, fact_story_insights.likes),
                shares = COALESCE(EXCLUDED.shares, fact_story_insights.shares),
                replies = COALESCE(EXCLUDED.replies, fact_story_insights.replies),
                profile_visits = COALESCE(
                    EXCLUDED.profile_visits, fact_story_insights.profile_visits
                ),
                navigation = COALESCE(EXCLUDED.navigation, fact_story_insights.navigation),
                tap_forward = COALESCE(EXCLUDED.tap_forward, fact_story_insights.tap_forward),
                tap_back = COALESCE(EXCLUDED.tap_back, fact_story_insights.tap_back),
                tap_exit = COALESCE(EXCLUDED.tap_exit, fact_story_insights.tap_exit),
                swipe_forward = COALESCE(
                    EXCLUDED.swipe_forward, fact_story_insights.swipe_forward
                ),
                follows = COALESCE(EXCLUDED.follows, fact_story_insights.follows),
                low_volume_flag = EXCLUDED.low_volume_flag OR fact_story_insights.low_volume_flag
            """,
            rows,
        )
    return len(rows)


def fetch_own_recent_media_for_benchmark(
    conn: duckdb.DuckDBPyConnection,
    limit: int = 12,
) -> list[tuple[Any, ...]]:
    """Retorna os últimos N posts próprios usando apenas o snapshot mais recente de cada mídia."""
    return conn.execute(
        """
        WITH latest_cohort AS (
            SELECT
                media_sk, likes, comments
            FROM fact_media_performance_cohort
            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY media_sk ORDER BY snapshot_date_key DESC
            ) = 1
        )
        SELECT m.media_type, m.published_at_utc, c.likes, c.comments
        FROM dim_media m
        JOIN latest_cohort c ON m.media_sk = c.media_sk
        ORDER BY m.published_at_utc DESC
        LIMIT ?
        """,
        [limit],
    ).fetchall()


def upsert_competitor_benchmarks(
    conn: duckdb.DuckDBPyConnection,
    rows: list[tuple[Any, ...]],
) -> int:
    if not rows:
        return 0
    with transaction(conn):
        conn.executemany(
            """
            INSERT OR REPLACE INTO fact_competitor_benchmark (
                username, display_name, peer_group, followers_count, media_count,
                sampled_posts, posts_per_week, median_likes, median_comments,
                median_public_eng, er_follower_pct, reels_share_pct,
                carousel_share_pct, image_share_pct, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
    return len(rows)
