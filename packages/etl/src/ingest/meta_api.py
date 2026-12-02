"""Extrator completo Meta Graph API v27.0 + Business Discovery — Pesca ICRJ Analytics."""

from __future__ import annotations

import argparse
import logging
import sys
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import median
from typing import Any

import duckdb

from src.config import Settings, load_settings
from src.db.schema import DEFAULT_DB_PATH, get_connection, init_warehouse
from src.ingest.client import (
    BRT_TZ,
    PST_TZ,
    MetaApiError,
    MetaGraphClient,
    MetaTokenExpiredError,
    RunStats,
    extract_total_value,
    format_buc_usage,
    parse_meta_timestamp,
)
from src.ingest.repository import (
    fetch_own_recent_media_for_benchmark,
    load_media_sk_map,
    persist_media_pipeline_batch,
    reset_daily_snapshot_metrics_from,
    scrub_existing_comments_lgpd,
    upsert_account,
    upsert_account_daily_snapshots_batch,
    upsert_competitor_benchmarks,
    upsert_demographics,
    upsert_online_followers,
    upsert_stories_batch,
    upsert_window_summary,
)
from src.transform.classifier import OWN_USERNAME, classify_media
from src.transform.lgpd import hash_author_lgpd, scrub_comment_lgpd
from src.transform.strategy_playbook import COMPETITOR_WATCHLIST

logger = logging.getLogger(__name__)

DEFAULT_CONCURRENCY_WORKERS = 4
MAX_COMMENT_PAGES = 10

MEDIA_FIELDS = (
    "id,username,media_type,media_product_type,timestamp,media_audio_type,"
    "is_shared_to_feed,boost_eligibility_info,children{id},"
    "caption,permalink,like_count,comments_count"
)
COLLAB_MEDIA_FIELDS = (
    "id,username,media_type,media_product_type,timestamp,"
    "children{id},caption,permalink,like_count,comments_count"
)
REELS_INSIGHT_METRICS = (
    "views,reach,likes,comments,shares,saved,reposts,"
    "reels_skip_rate,ig_reels_avg_watch_time,ig_reels_video_view_total_time,"
    "total_views,total_likes,total_comments"
)
FEED_INSIGHT_METRIC_CANDIDATES: tuple[str, ...] = (
    (
        "views,reach,likes,comments,shares,saved,reposts,"
        "follows,profile_visits,total_views,total_likes,total_comments"
    ),
    "views,reach,likes,comments,shares,saved,follows,profile_visits,total_views",
    "views,reach,likes,comments,shares,saved",
)
STORY_INSIGHT_METRIC_CANDIDATES: tuple[str, ...] = (
    "views,reach,likes,shares,replies,profile_visits,navigation,follows",
    "views,reach,replies,shares,navigation,follows,profile_visits",
    "views,reach,replies,shares,navigation",
)


class _ApiCapabilitiesCache:
    """Memoriza variantes de campos/métricas suportadas durante a execução para evitar 400s."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.feed_metric_idx: int = 0
        self.story_metric_idx: int = 0
        self.comments_include_from: bool = True

    def advance_feed_metric_idx(self, current_idx: int) -> None:
        with self._lock:
            if current_idx + 1 > self.feed_metric_idx:
                self.feed_metric_idx = min(
                    current_idx + 1, len(FEED_INSIGHT_METRIC_CANDIDATES) - 1
                )

    def advance_story_metric_idx(self, current_idx: int) -> None:
        with self._lock:
            if current_idx + 1 > self.story_metric_idx:
                self.story_metric_idx = min(
                    current_idx + 1, len(STORY_INSIGHT_METRIC_CANDIDATES) - 1
                )

    def disable_comments_from_field(self) -> None:
        with self._lock:
            self.comments_include_from = False


def _assign_cohort_label(post_age_days: int) -> str:
    if post_age_days <= 1:
        return "D+1"
    if 6 <= post_age_days <= 8:
        return "D+7"
    if 27 <= post_age_days <= 29:
        return "D+28"
    return "latest"


def _date_key_brt(dt_utc: datetime) -> int:
    brt_date = dt_utc.astimezone(BRT_TZ).date()
    return int(brt_date.strftime("%Y%m%d"))


def _iso_week_key_brt(dt_utc: datetime) -> str:
    iso = dt_utc.astimezone(BRT_TZ).isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _build_30d_windows(mode: str, now_utc: datetime) -> list[tuple[int, int, int, int]]:
    """Gera janelas determinísticas (since_ts, until_ts, date_key_brt, window_days)."""
    anchor = now_utc.replace(minute=0, second=0, microsecond=0)
    windows: list[tuple[int, int, int, int]] = []
    if mode == "backfill":
        for slice_idx in (3, 2, 1):
            since_dt = anchor - timedelta(days=30 * slice_idx)
            until_dt = anchor - timedelta(days=30 * (slice_idx - 1))
            windows.append(
                (int(since_dt.timestamp()), int(until_dt.timestamp()), _date_key_brt(until_dt), 30)
            )
    else:
        for day_offset in (3, 2, 1):
            since_dt = anchor - timedelta(days=day_offset)
            until_dt = anchor - timedelta(days=day_offset - 1)
            windows.append(
                (int(since_dt.timestamp()), int(until_dt.timestamp()), _date_key_brt(until_dt), 1)
            )
    return windows


def sync_profile(
    client: MetaGraphClient,
    conn: duckdb.DuckDBPyConnection,
    settings: Settings,
    now_utc: datetime,
    stats: RunStats,
) -> tuple[int, dict[str, Any]]:
    """(a) Coleta perfil completo (incluindo name, biography e website p/ auditoria SEO)."""
    logger.info("[A] Coletando perfil da conta (@%s)...", OWN_USERNAME)
    profile = client.get_json(
        f"/{settings.ig_user_id}",
        params={
            "fields": (
                "id,username,name,biography,website,"
                "followers_count,follows_count,media_count"
            )
        },
    )
    followers_count = profile.get("followers_count")
    follows_count = profile.get("follows_count")
    media_count = profile.get("media_count")
    username = profile.get("username")

    account_sk = upsert_account(
        conn,
        ig_user_id=str(profile.get("id") or settings.ig_user_id),
        username=username,
        name=profile.get("name"),
        biography=profile.get("biography"),
        website=profile.get("website"),
        followers_count=followers_count,
        follows_count=follows_count,
        media_count=media_count,
        updated_at_utc=now_utc.replace(tzinfo=None),
    )

    today_key = _date_key_brt(now_utc)
    upsert_account_daily_snapshots_batch(
        conn,
        [
            (
                account_sk, today_key, followers_count, None,
                None, None, None, None, None, None, None, None,
            )
        ],
    )
    stats.daily_snapshots_upserted += 1
    logger.info(
        "  Perfil @%s (account_sk=%d): followers=%s, media=%s, website=%s",
        username,
        account_sk,
        followers_count,
        media_count,
        profile.get("website"),
    )
    return account_sk, profile


def sync_account_insights_and_series(
    client: MetaGraphClient,
    conn: duckdb.DuckDBPyConnection,
    settings: Settings,
    account_sk: int,
    mode: str,
    now_utc: datetime,
    stats: RunStats,
) -> None:
    """(b) Coleta série diária real de reach (90d) + janelas total_value + online_followers."""
    windows = _build_30d_windows(mode, now_utc)
    logger.info(
        "[B] Coletando série diária de alcance + janelas total_value (%d fatia(s) | mode=%s)...",
        len(windows),
        mode,
    )

    if mode == "backfill" and windows:
        min_since_dt = datetime.fromtimestamp(windows[0][0], tz=UTC)
        reset_daily_snapshot_metrics_from(conn, account_sk, _date_key_brt(min_since_dt))

    daily_snapshot_batch: list[tuple[Any, ...]] = []

    for idx, (since_ts, until_ts, end_date_key, win_days) in enumerate(windows, start=1):
        ts_metrics = "reach,follower_count" if idx == len(windows) else "reach"
        try:
            ts_payload = client.get_json(
                f"/{settings.ig_user_id}/insights",
                params={
                    "metric": ts_metrics,
                    "period": "day",
                    "metric_type": "time_series",
                    "since": since_ts,
                    "until": until_ts,
                },
            )
            daily_map: dict[int, dict[str, int]] = defaultdict(dict)
            for metric_obj in ts_payload.get("data", []):
                mname = str(metric_obj.get("name"))
                for pt in metric_obj.get("values") or []:
                    _, end_brt = parse_meta_timestamp(pt.get("end_time"))
                    if end_brt is None:
                        continue
                    day_ref = (end_brt - timedelta(hours=6)).date()
                    dkey = int(day_ref.strftime("%Y%m%d"))
                    daily_map[dkey][mname] = int(pt.get("value", 0))

            for dkey, vals in sorted(daily_map.items()):
                daily_snapshot_batch.append(
                    (
                        account_sk,
                        dkey,
                        None,
                        None,
                        vals.get("reach"),
                        None,
                        None,
                        vals.get("follower_count"),
                        None,
                        None,
                        None,
                        None,
                    )
                )
        except MetaTokenExpiredError:
            raise
        except MetaApiError as exc:
            logger.warning("  [AVISO] Série time_series fatia %d: %s", idx, exc)

        core = client.get_json(
            f"/{settings.ig_user_id}/insights",
            params={
                "metric": (
                    "reach,views,accounts_engaged,total_interactions,"
                    "follows_and_unfollows,profile_links_taps"
                ),
                "period": "day",
                "metric_type": "total_value",
                "since": since_ts,
                "until": until_ts,
            },
        )
        core_values: dict[str, int | None] = {}
        for metric_obj in core.get("data", []):
            val = extract_total_value(metric_obj)
            core_values[str(metric_obj.get("name"))] = int(val) if val is not None else None

        follows_val: int | None = None
        unfollows_val: int | None = None
        try:
            fau_bd = client.get_json(
                f"/{settings.ig_user_id}/insights",
                params={
                    "metric": "follows_and_unfollows",
                    "period": "day",
                    "metric_type": "total_value",
                    "breakdown": "follow_type",
                    "since": since_ts,
                    "until": until_ts,
                },
            )
            for metric_obj in fau_bd.get("data", []):
                for bd in (metric_obj.get("total_value") or {}).get("breakdowns") or []:
                    for seg in bd.get("results") or []:
                        dims = seg.get("dimension_values") or []
                        seg_val = int(seg.get("value", 0))
                        if dims and dims[0] == "FOLLOWER":
                            follows_val = seg_val
                        elif dims and dims[0] == "NON_FOLLOWER":
                            unfollows_val = seg_val
        except MetaTokenExpiredError:
            raise
        except MetaApiError:
            pass

        rf_sum = 0
        rnf_sum = 0
        reach_by_prod: dict[str, int] = defaultdict(int)
        views_by_prod: dict[str, int] = defaultdict(int)
        try:
            rv_bd = client.get_json(
                f"/{settings.ig_user_id}/insights",
                params={
                    "metric": "reach,views",
                    "period": "day",
                    "metric_type": "total_value",
                    "breakdown": "media_product_type,follow_type",
                    "since": since_ts,
                    "until": until_ts,
                },
            )
            for metric_obj in rv_bd.get("data", []):
                mname = str(metric_obj.get("name"))
                for bd in (metric_obj.get("total_value") or {}).get("breakdowns") or []:
                    dim_keys = bd.get("dimension_keys") or []
                    prod_idx = (
                        dim_keys.index("media_product_type")
                        if "media_product_type" in dim_keys
                        else -1
                    )
                    fol_idx = dim_keys.index("follow_type") if "follow_type" in dim_keys else -1
                    for seg in bd.get("results") or []:
                        dims = seg.get("dimension_values") or []
                        seg_val = int(seg.get("value", 0))
                        prod_name = dims[prod_idx] if 0 <= prod_idx < len(dims) else "OTHER"
                        fol_name = dims[fol_idx] if 0 <= fol_idx < len(dims) else "UNKNOWN"
                        if mname == "reach":
                            reach_by_prod[prod_name] += seg_val
                            if fol_name == "FOLLOWER":
                                rf_sum += seg_val
                            elif fol_name == "NON_FOLLOWER":
                                rnf_sum += seg_val
                        elif mname == "views":
                            views_by_prod[prod_name] += seg_val
        except MetaTokenExpiredError:
            raise
        except MetaApiError:
            pass

        delta_fol = (
            follows_val - unfollows_val
            if (follows_val is not None and unfollows_val is not None)
            else core_values.get("follows_and_unfollows")
        )
        since_naive = datetime.fromtimestamp(since_ts, tz=UTC).replace(tzinfo=None)
        until_naive = datetime.fromtimestamp(until_ts, tz=UTC).replace(tzinfo=None)

        upsert_window_summary(
            conn,
            (
                account_sk,
                end_date_key,
                win_days,
                since_naive,
                until_naive,
                core_values.get("reach"),
                core_values.get("views"),
                core_values.get("accounts_engaged"),
                core_values.get("total_interactions"),
                follows_val,
                unfollows_val,
                delta_fol,
                core_values.get("profile_links_taps"),
                rf_sum,
                rnf_sum,
                reach_by_prod.get("REEL", 0),
                reach_by_prod.get("CAROUSEL_CONTAINER", 0),
                reach_by_prod.get("POST", 0),
                reach_by_prod.get("STORY", 0),
                views_by_prod.get("REEL", 0),
                views_by_prod.get("CAROUSEL_CONTAINER", 0),
                views_by_prod.get("POST", 0),
                views_by_prod.get("STORY", 0),
            ),
        )
        stats.window_summaries_upserted += 1

        if mode == "daily":
            daily_snapshot_batch.append(
                (
                    account_sk,
                    end_date_key,
                    None,
                    delta_fol,
                    core_values.get("reach"),
                    core_values.get("views"),
                    core_values.get("accounts_engaged"),
                    follows_val,
                    unfollows_val,
                    core_values.get("profile_links_taps"),
                    rf_sum,
                    rnf_sum,
                )
            )

        logger.info(
            "  Fatia %d/%d (end=%d, %dd): reach=%s | views=%s | reels_v=%d | story_v=%d",
            idx,
            len(windows),
            end_date_key,
            win_days,
            core_values.get("reach"),
            core_values.get("views"),
            views_by_prod.get("REEL", 0),
            views_by_prod.get("STORY", 0),
        )

    stats.daily_snapshots_upserted += upsert_account_daily_snapshots_batch(
        conn, daily_snapshot_batch
    )

    anchor_day = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        online_payload = client.get_json(
            f"/{settings.ig_user_id}/insights",
            params={
                "metric": "online_followers",
                "period": "lifetime",
                "since": int((anchor_day - timedelta(days=28)).timestamp()),
                "until": int(anchor_day.timestamp()),
            },
        )
        pst_buckets: dict[int, list[int]] = defaultdict(list)
        for metric_obj in online_payload.get("data", []):
            for pt in metric_obj.get("values") or []:
                hour_map = pt.get("value")
                if not isinstance(hour_map, dict):
                    continue
                for h_str, cnt in hour_map.items():
                    if isinstance(cnt, (int, float)) and cnt > 0:
                        pst_buckets[int(h_str)].append(int(cnt))

        if pst_buckets:
            ref_date = now_utc.date()
            online_rows: list[tuple[int, int, int, float, int, datetime]] = []
            for h_pst, samples in sorted(pst_buckets.items()):
                dt_pst = datetime(
                    ref_date.year, ref_date.month, ref_date.day, h_pst, 0, tzinfo=PST_TZ
                )
                h_utc = dt_pst.astimezone(UTC).hour
                h_brt = dt_pst.astimezone(BRT_TZ).hour
                avg_online = round(sum(samples) / len(samples), 1)
                online_rows.append(
                    (
                        account_sk,
                        h_utc,
                        h_brt,
                        avg_online,
                        len(samples),
                        now_utc.replace(tzinfo=None),
                    )
                )
            stats.online_hours_upserted = upsert_online_followers(conn, online_rows)
            peak_row = max(online_rows, key=lambda r: r[3])
            logger.info(
                "  Online followers mapeado: %d horas BRT (pico às %02dh BRT com ~%.0f online)",
                len(online_rows),
                peak_row[2],
                peak_row[3],
            )
    except MetaTokenExpiredError:
        raise
    except MetaApiError as exc:
        logger.warning("  [AVISO] online_followers indisponível: %s", exc)


def _fetch_demographics_metric(
    client: MetaGraphClient,
    ig_user_id: str,
    metric: str,
    account_sk: int,
    week_key: str,
) -> list[tuple[int, str, str, str, int]]:
    rows: list[tuple[int, str, str, str, int]] = []
    for dimension in ("age", "gender", "city", "country"):
        try:
            payload = client.get_json(
                f"/{ig_user_id}/insights",
                params={
                    "metric": metric,
                    "period": "lifetime",
                    "metric_type": "total_value",
                    "timeframe": "this_month",
                    "breakdown": dimension,
                },
            )
        except MetaTokenExpiredError:
            raise
        except MetaApiError as exc:
            logger.warning("  [AVISO] %s '%s' indisponível: %s", metric, dimension, exc)
            continue

        for metric_obj in payload.get("data", []):
            for bd in (metric_obj.get("total_value") or {}).get("breakdowns") or []:
                for seg in bd.get("results") or []:
                    dims = seg.get("dimension_values") or []
                    if dims:
                        rows.append(
                            (
                                account_sk,
                                week_key,
                                dimension,
                                str(dims[0]),
                                int(seg.get("value", 0)),
                            )
                        )
    return rows


def sync_audience_demographics(
    client: MetaGraphClient,
    conn: duckdb.DuckDBPyConnection,
    settings: Settings,
    account_sk: int,
    now_utc: datetime,
    stats: RunStats,
) -> None:
    """(c) Coleta follower_demographics e engaged_audience_demographics."""
    week_key = _iso_week_key_brt(now_utc)
    logger.info("[C] Coletando demografia (Seguidores + Engajados, week_key=%s)...", week_key)

    follower_rows = _fetch_demographics_metric(
        client, settings.ig_user_id, "follower_demographics", account_sk, week_key
    )
    if follower_rows:
        stats.demographics_upserted += upsert_demographics(
            conn, "fact_audience_demographics", follower_rows
        )
        logger.info("  Demografia de seguidores gravada: %d segmentos", len(follower_rows))

    engaged_rows = _fetch_demographics_metric(
        client, settings.ig_user_id, "engaged_audience_demographics", account_sk, week_key
    )
    if engaged_rows:
        stats.demographics_upserted += upsert_demographics(
            conn, "fact_engaged_demographics", engaged_rows
        )
        logger.info("  Demografia de audiência engajada gravada: %d segmentos", len(engaged_rows))


def _paginate_media_edge(
    client: MetaGraphClient,
    path: str,
    fields: str,
    cutoff_utc: datetime,
    source_tag: str,
) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    after_cursor: str | None = None
    cutoff_naive = cutoff_utc.replace(tzinfo=None)

    while True:
        params: dict[str, str | int] = {"fields": fields, "limit": 50}
        if after_cursor:
            params["after"] = after_cursor

        payload = client.get_json(path, params=params)
        items = payload.get("data") or []
        if not items:
            break

        reached_cutoff = False
        for item in items:
            pub_utc, _ = parse_meta_timestamp(item.get("timestamp"))
            if pub_utc is not None and pub_utc < cutoff_naive:
                reached_cutoff = True
                continue
            item["_source_edge"] = source_tag
            collected.append(item)

        if reached_cutoff:
            break

        cursors = (payload.get("paging") or {}).get("cursors") or {}
        next_cursor = cursors.get("after")
        if not next_cursor or next_cursor == after_cursor:
            break
        after_cursor = str(next_cursor)

    return collected


def _fetch_media_insights(
    client: MetaGraphClient,
    ig_media_id: str,
    media_product_type: str | None,
    is_external_collab: bool,
    caps: _ApiCapabilitiesCache,
) -> tuple[dict[str, float | int | None], str | None, str | None]:
    """Busca /insights de uma mídia. Retorna (metricas, collab_warning, insight_warning)."""
    if is_external_collab:
        return (
            {},
            f"media_id={ig_media_id} (collab externa): insights restritos ao proprietário",
            None,
        )

    product = (media_product_type or "").upper()
    is_reels = product == "REELS"
    start_idx = 0 if is_reels else caps.feed_metric_idx
    candidates = (
        (REELS_INSIGHT_METRICS,)
        if is_reels
        else FEED_INSIGHT_METRIC_CANDIDATES[start_idx:]
    )

    last_error: MetaApiError | None = None
    for offset, metric_list in enumerate(candidates):
        try:
            payload = client.get_json(
                f"/{ig_media_id}/insights",
                params={"metric": metric_list},
            )
            parsed: dict[str, float | int | None] = {}
            for metric_obj in payload.get("data", []):
                name = str(metric_obj.get("name"))
                val = extract_total_value(metric_obj)
                if val is not None and val < 0:
                    val = None
                parsed[name] = val
            return parsed, None, None
        except MetaTokenExpiredError:
            raise
        except MetaApiError as exc:
            last_error = exc
            if exc.code == 10:
                break
            if exc.code == 100:
                if not is_reels:
                    caps.advance_feed_metric_idx(start_idx + offset)
                continue
            break

    warning = (
        f"media_id={ig_media_id} (product={product}): code={last_error.code} — {last_error.message}"
        if last_error is not None
        else None
    )
    return {}, None, warning


def _fetch_media_comments(
    client: MetaGraphClient,
    ig_media_id: str,
    media_sk: int,
    comments_count_hint: int | None,
    is_external_collab: bool,
    caps: _ApiCapabilitiesCache,
) -> tuple[list[tuple[Any, ...]], int, str | None]:
    """Busca comentários paginados com anonimização LGPD em memória."""
    if comments_count_hint == 0 or is_external_collab:
        return [], 0, None

    field_candidates = (
        ("id,text,like_count,timestamp,username,from", "id,text,like_count,timestamp,username")
        if caps.comments_include_from
        else ("id,text,like_count,timestamp,username",)
    )

    selected_fields: str | None = None
    first_payload: dict[str, Any] | None = None
    for fields in field_candidates:
        try:
            first_payload = client.get_json(
                f"/{ig_media_id}/comments",
                params={"fields": fields, "limit": 50},
            )
            selected_fields = fields
            break
        except MetaTokenExpiredError:
            raise
        except MetaApiError as exc:
            if exc.code == 100 and "from" in fields:
                caps.disable_comments_from_field()
                continue
            return [], 0, f"comments media_id={ig_media_id}: code={exc.code} — {exc.message}"

    if not first_payload or not selected_fields:
        return [], 0, None

    rows: list[tuple[Any, ...]] = []
    scrubbed_count = 0
    payload: dict[str, Any] | None = first_payload
    seen_cursors: set[str] = set()

    for page_num in range(MAX_COMMENT_PAGES):
        if not payload:
            break
        for comment in payload.get("data") or []:
            comment_id = str(comment.get("id") or "").strip()
            if not comment_id:
                continue
            author_hash = hash_author_lgpd(comment, comment_id)
            scrubbed_text, was_scrubbed, has_friend_mention = scrub_comment_lgpd(
                comment.get("text")
            )
            if was_scrubbed:
                scrubbed_count += 1
            pub_utc, _ = parse_meta_timestamp(comment.get("timestamp"))
            like_count = comment.get("like_count")
            rows.append(
                (
                    comment_id,
                    media_sk,
                    author_hash,
                    scrubbed_text,
                    was_scrubbed,
                    has_friend_mention,
                    int(like_count) if like_count is not None else None,
                    pub_utc,
                )
            )

        cursors = (payload.get("paging") or {}).get("cursors") or {}
        next_cursor = cursors.get("after")
        if (
            not next_cursor
            or str(next_cursor) in seen_cursors
            or page_num + 1 >= MAX_COMMENT_PAGES
        ):
            break
        seen_cursors.add(str(next_cursor))
        try:
            payload = client.get_json(
                f"/{ig_media_id}/comments",
                params={"fields": selected_fields, "limit": 50, "after": str(next_cursor)},
            )
        except MetaTokenExpiredError:
            raise
        except MetaApiError:
            break

    return rows, scrubbed_count, None


def sync_media_and_comments(
    client: MetaGraphClient,
    conn: duckdb.DuckDBPyConnection,
    settings: Settings,
    mode: str,
    now_utc: datetime,
    stats: RunStats,
    *,
    workers: int = DEFAULT_CONCURRENCY_WORKERS,
) -> None:
    """(d + e) Coleta catálogo, SEO score, boost_eligible, lift pago e comentários LGPD em lote."""
    lookback_days = 730 if mode == "backfill" else 35
    cutoff_utc = now_utc - timedelta(days=lookback_days)
    snapshot_date_key = _date_key_brt(now_utc)
    now_naive_utc = now_utc.replace(tzinfo=None)

    logger.info(
        "[D/E] Coletando catálogo de mídias (%dd, workers=%d) + SEO + Lift Pago + LGPD...",
        lookback_days,
        workers,
    )

    own_items = _paginate_media_edge(
        client=client,
        path=f"/{settings.ig_user_id}/media",
        fields=MEDIA_FIELDS,
        cutoff_utc=cutoff_utc,
        source_tag="media",
    )
    collab_items: list[dict[str, Any]] = []
    try:
        collab_items = _paginate_media_edge(
            client=client,
            path=f"/{settings.ig_user_id}/collaborative_media",
            fields=COLLAB_MEDIA_FIELDS,
            cutoff_utc=cutoff_utc,
            source_tag="collaborative_media",
        )
    except MetaTokenExpiredError:
        raise
    except MetaApiError as exc:
        stats.collab_warnings.append(f"/collaborative_media: code={exc.code} — {exc.message}")

    merged: dict[str, dict[str, Any]] = {}
    for item in own_items:
        mid = str(item.get("id") or "")
        if mid:
            merged[mid] = item
    for item in collab_items:
        mid = str(item.get("id") or "")
        if mid and mid not in merged:
            merged[mid] = item

    logger.info(
        "  Mídias únicas: %d (%d próprias + %d collabs externas)",
        len(merged),
        len(own_items),
        len(merged) - len(own_items),
    )

    sk_map, next_sk = load_media_sk_map(conn)
    caps = _ApiCapabilitiesCache()

    media_updates: list[tuple[Any, ...]] = []
    media_inserts: list[tuple[Any, ...]] = []
    work_items: list[dict[str, Any]] = []

    for ig_media_id, item in merged.items():
        source_edge = item.get("_source_edge")
        raw_username = (item.get("username") or "").strip()
        if raw_username:
            owner_username = raw_username
        elif source_edge == "collaborative_media":
            owner_username = "external_collab"
        else:
            owner_username = OWN_USERNAME

        pub_utc, pub_brt = parse_meta_timestamp(item.get("timestamp"))
        caption = item.get("caption")
        media_type = item.get("media_type")
        media_product_type = item.get("media_product_type")
        media_audio_type = item.get("media_audio_type")
        permalink = item.get("permalink")
        is_shared_to_feed = (
            bool(item["is_shared_to_feed"])
            if item.get("is_shared_to_feed") is not None
            else None
        )
        children_data = (item.get("children") or {}).get("data")
        carousel_children_count = (
            len(children_data)
            if isinstance(children_data, list)
            else (1 if media_type in {"IMAGE", "VIDEO"} else None)
        )
        boost_info = item.get("boost_eligibility_info")
        boost_eligible = (
            bool(boost_info.get("eligible_to_boost"))
            if isinstance(boost_info, dict) and "eligible_to_boost" in boost_info
            else None
        )

        classification = classify_media(
            caption=caption,
            media_product_type=media_product_type,
            owner_username=owner_username,
            timestamp=pub_utc,
        )

        existing_sk = sk_map.get(ig_media_id)
        if existing_sk is not None:
            media_sk = existing_sk
            media_updates.append(
                (
                    owner_username,
                    classification.is_external_collab,
                    media_type,
                    media_product_type,
                    pub_utc,
                    pub_brt,
                    media_audio_type,
                    classification.hashtag_count,
                    False,
                    is_shared_to_feed,
                    carousel_children_count,
                    boost_eligible,
                    classification.seo_score,
                    classification.editorial_pillar,
                    classification.fishing_modality,
                    caption,
                    permalink,
                    media_sk,
                )
            )
        else:
            media_sk = next_sk
            next_sk += 1
            sk_map[ig_media_id] = media_sk
            media_inserts.append(
                (
                    media_sk,
                    ig_media_id,
                    owner_username,
                    classification.is_external_collab,
                    media_type,
                    media_product_type,
                    pub_utc,
                    pub_brt,
                    media_audio_type,
                    classification.hashtag_count,
                    False,
                    is_shared_to_feed,
                    carousel_children_count,
                    boost_eligible,
                    classification.seo_score,
                    classification.editorial_pillar,
                    classification.fishing_modality,
                    caption,
                    permalink,
                )
            )

        post_age_days = max(0, (now_naive_utc - pub_utc).days) if pub_utc else 0
        work_items.append(
            {
                "ig_media_id": ig_media_id,
                "media_sk": media_sk,
                "item": item,
                "media_product_type": media_product_type,
                "is_external_collab": classification.is_external_collab,
                "post_age_days": post_age_days,
                "cohort_label": _assign_cohort_label(post_age_days),
            }
        )

    def _process_one(work: dict[str, Any]) -> dict[str, Any]:
        ig_media_id = work["ig_media_id"]
        item = work["item"]
        insights, collab_warn, insight_warn = _fetch_media_insights(
            client=client,
            ig_media_id=ig_media_id,
            media_product_type=work["media_product_type"],
            is_external_collab=work["is_external_collab"],
            caps=caps,
        )

        views = int(insights["views"]) if insights.get("views") is not None else None
        total_views = (
            int(insights["total_views"]) if insights.get("total_views") is not None else views
        )
        paid_views = (
            max(0, total_views - views)
            if (total_views is not None and views is not None)
            else None
        )
        likes = (
            int(insights["likes"])
            if insights.get("likes") is not None
            else (int(item["like_count"]) if item.get("like_count") is not None else None)
        )
        comments = (
            int(insights["comments"])
            if insights.get("comments") is not None
            else (int(item["comments_count"]) if item.get("comments_count") is not None else None)
        )
        total_likes = (
            int(insights["total_likes"]) if insights.get("total_likes") is not None else likes
        )
        total_comments = (
            int(insights["total_comments"])
            if insights.get("total_comments") is not None
            else comments
        )

        cohort_row = (
            work["media_sk"],
            snapshot_date_key,
            work["cohort_label"],
            work["post_age_days"],
            views,
            int(insights["reach"]) if insights.get("reach") is not None else None,
            likes,
            comments,
            int(insights["shares"]) if insights.get("shares") is not None else None,
            int(insights["saved"]) if insights.get("saved") is not None else None,
            int(insights["reposts"]) if insights.get("reposts") is not None else None,
            int(insights["follows"]) if insights.get("follows") is not None else None,
            int(insights["profile_visits"]) if insights.get("profile_visits") is not None else None,
            int(insights["ig_reels_avg_watch_time"])
            if insights.get("ig_reels_avg_watch_time") is not None
            else None,
            int(insights["ig_reels_video_view_total_time"])
            if insights.get("ig_reels_video_view_total_time") is not None
            else None,
            float(insights["reels_skip_rate"])
            if insights.get("reels_skip_rate") is not None
            else None,
            total_views,
            total_likes,
            total_comments,
            paid_views,
        )

        comments_hint = (
            int(item["comments_count"]) if item.get("comments_count") is not None else None
        )
        comment_rows, scrubbed_cnt, comment_warn = _fetch_media_comments(
            client=client,
            ig_media_id=ig_media_id,
            media_sk=work["media_sk"],
            comments_count_hint=comments_hint,
            is_external_collab=work["is_external_collab"],
            caps=caps,
        )
        return {
            "cohort_row": cohort_row,
            "comment_rows": comment_rows,
            "scrubbed_cnt": scrubbed_cnt,
            "collab_warn": collab_warn,
            "insight_warn": insight_warn,
            "comment_warn": comment_warn,
        }

    cohort_rows: list[tuple[Any, ...]] = []
    all_comment_rows: list[tuple[Any, ...]] = []
    effective_workers = max(1, min(workers, len(work_items) or 1))

    with ThreadPoolExecutor(max_workers=effective_workers) as pool:
        futures = [pool.submit(_process_one, w) for w in work_items]
        for completed_idx, fut in enumerate(as_completed(futures), start=1):
            try:
                res = fut.result()
            except MetaTokenExpiredError:
                for pending in futures:
                    pending.cancel()
                raise
            cohort_rows.append(res["cohort_row"])
            all_comment_rows.extend(res["comment_rows"])
            stats.comments_pii_scrubbed += res["scrubbed_cnt"]
            if res["collab_warn"]:
                stats.collab_warnings.append(res["collab_warn"])
            if res["insight_warn"]:
                stats.media_insight_warnings.append(res["insight_warn"])
            if res["comment_warn"]:
                stats.media_insight_warnings.append(res["comment_warn"])

            if completed_idx % 25 == 0 or completed_idx == len(work_items):
                logger.info(
                    "  Progresso mídias: %d/%d | comentários=%d | BUC=%s",
                    completed_idx,
                    len(work_items),
                    len(all_comment_rows),
                    format_buc_usage(stats.latest_buc),
                )

    persist_media_pipeline_batch(
        conn,
        media_updates=media_updates,
        media_inserts=media_inserts,
        cohort_rows=cohort_rows,
        comment_rows=all_comment_rows,
    )
    stats.media_upserted += len(media_updates) + len(media_inserts)
    stats.media_cohorts_upserted += len(cohort_rows)
    stats.comments_upserted += len(all_comment_rows)


def sync_active_stories(
    client: MetaGraphClient,
    conn: duckdb.DuckDBPyConnection,
    settings: Settings,
    stats: RunStats,
    *,
    workers: int = DEFAULT_CONCURRENCY_WORKERS,
) -> None:
    """(f) Coleta Stories ativos das últimas 24h + breakdown de navegação (TAP_EXIT, TAP_BACK)."""
    logger.info("[F] Coletando Stories ativos das últimas 24h...")
    try:
        payload = client.get_json(
            f"/{settings.ig_user_id}/stories",
            params={"fields": "id,media_type,media_product_type,timestamp,permalink"},
        )
    except MetaTokenExpiredError:
        raise
    except MetaApiError as exc:
        stats.story_warnings.append(f"/stories endpoint: code={exc.code} — {exc.message}")
        return

    stories = payload.get("data") or []
    logger.info("  Stories ativos encontrados: %d", len(stories))
    if not stories:
        return

    caps = _ApiCapabilitiesCache()

    def _fetch_story(story: dict[str, Any]) -> tuple[tuple[Any, ...] | None, str | None]:
        story_id = str(story.get("id") or "").strip()
        if not story_id:
            return None, None
        _, pub_brt = parse_meta_timestamp(story.get("timestamp"))

        metrics: dict[str, int | None] = {}
        nav_actions: dict[str, int] = {}
        low_volume_flag = False
        last_err: MetaApiError | None = None

        start_idx = caps.story_metric_idx
        for offset, metric_list in enumerate(STORY_INSIGHT_METRIC_CANDIDATES[start_idx:]):
            try:
                ins_payload = client.get_json(
                    f"/{story_id}/insights",
                    params={"metric": metric_list},
                )
                for metric_obj in ins_payload.get("data", []):
                    name = str(metric_obj.get("name"))
                    val = extract_total_value(metric_obj)
                    if val is None:
                        metrics[name] = None
                    elif val < 0:
                        metrics[name] = None
                        low_volume_flag = True
                    else:
                        metrics[name] = int(val)
                last_err = None
                break
            except MetaTokenExpiredError:
                raise
            except MetaApiError as exc:
                last_err = exc
                if exc.code == 10:
                    low_volume_flag = True
                    break
                if exc.code == 100:
                    caps.advance_story_metric_idx(start_idx + offset)
                    continue
                break

        try:
            nav_payload = client.get_json(
                f"/{story_id}/insights",
                params={
                    "metric": "navigation",
                    "breakdown": "story_navigation_action_type",
                },
            )
            for metric_obj in nav_payload.get("data", []):
                for bd in (metric_obj.get("total_value") or {}).get("breakdowns") or []:
                    for seg in bd.get("results") or []:
                        dims = seg.get("dimension_values") or []
                        if dims:
                            nav_actions[str(dims[0])] = int(seg.get("value", 0))
        except MetaTokenExpiredError:
            raise
        except MetaApiError:
            pass

        warn = (
            f"story_id={story_id}: code={last_err.code} — {last_err.message}"
            if last_err is not None
            else None
        )
        row = (
            story_id,
            pub_brt,
            metrics.get("views"),
            metrics.get("reach"),
            metrics.get("likes"),
            metrics.get("shares"),
            metrics.get("replies"),
            metrics.get("profile_visits"),
            metrics.get("navigation"),
            nav_actions.get("TAP_FORWARD"),
            nav_actions.get("TAP_BACK"),
            nav_actions.get("TAP_EXIT"),
            nav_actions.get("SWIPE_FORWARD"),
            metrics.get("follows"),
            low_volume_flag,
        )
        return row, warn

    story_rows: list[tuple[Any, ...]] = []
    effective_workers = max(1, min(workers, len(stories)))
    with ThreadPoolExecutor(max_workers=effective_workers) as pool:
        futures = [pool.submit(_fetch_story, st) for st in stories]
        for fut in as_completed(futures):
            try:
                row, warn = fut.result()
            except MetaTokenExpiredError:
                for pending in futures:
                    pending.cancel()
                raise
            if warn:
                stats.story_warnings.append(warn)
            if row is not None:
                story_rows.append(row)

    stats.stories_upserted += upsert_stories_batch(conn, story_rows)


def _compute_benchmark_row(
    username: str,
    display_name: str | None,
    peer_group: str,
    followers_count: int | None,
    media_count: int | None,
    media_list: list[dict[str, Any]],
    updated_at_naive: datetime,
) -> tuple[Any, ...]:
    likes_vals: list[float] = []
    comments_vals: list[float] = []
    eng_vals: list[float] = []
    timestamps: list[datetime] = []
    video_cnt = 0
    carousel_cnt = 0
    image_cnt = 0

    for m in media_list:
        lk = float(m.get("like_count") or 0)
        cm = float(m.get("comments_count") or 0)
        likes_vals.append(lk)
        comments_vals.append(cm)
        eng_vals.append(lk + cm)

        mtype = str(m.get("media_type") or "").upper()
        if mtype == "VIDEO":
            video_cnt += 1
        elif mtype == "CAROUSEL_ALBUM":
            carousel_cnt += 1
        elif mtype == "IMAGE":
            image_cnt += 1

        pub_utc, _ = parse_meta_timestamp(m.get("timestamp"))
        if pub_utc is not None:
            timestamps.append(pub_utc)

    n_posts = len(media_list)
    med_likes = round(float(median(likes_vals)), 1) if likes_vals else 0.0
    med_comments = round(float(median(comments_vals)), 1) if comments_vals else 0.0
    med_eng = round(float(median(eng_vals)), 1) if eng_vals else 0.0
    er_fol = (
        round(med_eng / followers_count * 100.0, 3)
        if (followers_count and followers_count > 0)
        else None
    )

    posts_per_week: float | None = None
    if len(timestamps) >= 2:
        span_days = max(1.0, (max(timestamps) - min(timestamps)).total_seconds() / 86400.0)
        posts_per_week = round((len(timestamps) - 1) / span_days * 7.0, 2)

    reels_pct = round(video_cnt / n_posts * 100.0, 1) if n_posts > 0 else 0.0
    carousel_pct = round(carousel_cnt / n_posts * 100.0, 1) if n_posts > 0 else 0.0
    image_pct = round(image_cnt / n_posts * 100.0, 1) if n_posts > 0 else 0.0

    return (
        username,
        display_name,
        peer_group,
        followers_count,
        media_count,
        n_posts,
        posts_per_week,
        med_likes,
        med_comments,
        med_eng,
        er_fol,
        reels_pct,
        carousel_pct,
        image_pct,
        updated_at_naive,
    )


def sync_competitor_benchmarks(
    client: MetaGraphClient,
    conn: duckdb.DuckDBPyConnection,
    settings: Settings,
    own_profile: dict[str, Any],
    now_utc: datetime,
    stats: RunStats,
    *,
    workers: int = DEFAULT_CONCURRENCY_WORKERS,
) -> None:
    """(g) Business Discovery (AGENTS.md: sem view_count) p/ benchmarking competitivo."""
    logger.info(
        "[G] Coletando Business Discovery (%d contas de referência, workers=%d)...",
        len(COMPETITOR_WATCHLIST),
        workers,
    )
    updated_naive = now_utc.replace(tzinfo=None)
    rows: list[tuple[Any, ...]] = []

    own_recent = fetch_own_recent_media_for_benchmark(conn, limit=12)
    own_sample = [
        {
            "media_type": r[0],
            "timestamp": r[1].replace(tzinfo=UTC).isoformat() if r[1] else None,
            "like_count": r[2],
            "comments_count": r[3],
        }
        for r in own_recent
    ]
    rows.append(
        _compute_benchmark_row(
            username=OWN_USERNAME,
            display_name=own_profile.get("name") or "Pesca ICRJ",
            peer_group="Conta Própria (@pesca.icrj)",
            followers_count=own_profile.get("followers_count"),
            media_count=own_profile.get("media_count"),
            media_list=own_sample,
            updated_at_naive=updated_naive,
        )
    )

    def _fetch_competitor(
        handle: str, peer_group: str
    ) -> tuple[tuple[Any, ...] | None, str | None]:
        # Regra estrita AGENTS.md: sem view_count!
        bd_query = (
            f"business_discovery.username({handle})"
            "{username,name,followers_count,media_count,"
            "media.limit(12){id,media_type,timestamp,like_count,comments_count,caption}}"
        )
        try:
            payload = client.get_json(
                f"/{settings.ig_user_id}",
                params={"fields": bd_query},
            )
            bd = payload.get("business_discovery") or {}
            media_items = (bd.get("media") or {}).get("data") or []
            row = _compute_benchmark_row(
                username=str(bd.get("username") or handle),
                display_name=bd.get("name"),
                peer_group=peer_group,
                followers_count=bd.get("followers_count"),
                media_count=bd.get("media_count"),
                media_list=media_items,
                updated_at_naive=updated_naive,
            )
            logger.info(
                "  @%s (%s): followers=%s | ER/seg=%s%% | cadência=%s posts/sem",
                handle,
                peer_group,
                bd.get("followers_count"),
                row[10],
                row[6],
            )
            return row, None
        except MetaTokenExpiredError:
            raise
        except MetaApiError as exc:
            logger.warning("  [AVISO] Business Discovery @%s indisponível: %s", handle, exc.message)
            return None, f"@{handle}: code={exc.code} — {exc.message}"

    effective_workers = max(1, min(workers, len(COMPETITOR_WATCHLIST)))
    with ThreadPoolExecutor(max_workers=effective_workers) as pool:
        futures = [
            pool.submit(_fetch_competitor, handle, peer_group)
            for handle, peer_group in COMPETITOR_WATCHLIST
        ]
        for fut in as_completed(futures):
            try:
                row, warn = fut.result()
            except MetaTokenExpiredError:
                for pending in futures:
                    pending.cancel()
                raise
            if warn:
                stats.competitor_warnings.append(warn)
            if row is not None:
                rows.append(row)

    stats.competitors_upserted = upsert_competitor_benchmarks(conn, rows)


def run_extraction(
    mode: str,
    db_path: Path | None = None,
    *,
    workers: int = DEFAULT_CONCURRENCY_WORKERS,
) -> RunStats:
    """Executa o pipeline completo de ingestão (backfill ou daily)."""
    settings = load_settings()
    target_db = init_warehouse(db_path or DEFAULT_DB_PATH)
    now_utc = datetime.now(UTC).replace(microsecond=0)
    stats = RunStats()

    logger.info("=== Pesca ICRJ Analytics — Extrator Meta Graph API v27.0 ===")
    logger.info("Modo     : %s | Workers: %d", mode, workers)
    logger.info("Base URL : %s", settings.graph_api_base_url)
    logger.info("IG User  : %s", settings.ig_user_id)
    logger.info("Warehouse: %s", target_db)
    logger.info("-" * 72)

    with (
        MetaGraphClient(settings, stats, max_connections=max(8, workers * 2)) as client,
        get_connection(target_db, read_only=False) as conn,
    ):
        account_sk, own_profile = sync_profile(client, conn, settings, now_utc, stats)
        sync_account_insights_and_series(
            client, conn, settings, account_sk, mode, now_utc, stats
        )
        sync_audience_demographics(client, conn, settings, account_sk, now_utc, stats)
        sync_media_and_comments(
            client, conn, settings, mode, now_utc, stats, workers=workers
        )
        retro_scrubbed = scrub_existing_comments_lgpd(conn)
        if retro_scrubbed:
            stats.comments_pii_scrubbed += retro_scrubbed
            logger.info(
                "  Sanitização LGPD retroativa (@menções/PII): %d comentários",
                retro_scrubbed,
            )
        sync_active_stories(client, conn, settings, stats, workers=workers)
        sync_competitor_benchmarks(
            client, conn, settings, own_profile, now_utc, stats, workers=workers
        )

    logger.info("=" * 72)
    logger.info("RESUMO DA EXECUÇÃO (mode=%s)", mode)
    logger.info("  Requisições HTTP          : %d", stats.total_requests)
    logger.info("  Daily snapshots upsert    : %d", stats.daily_snapshots_upserted)
    logger.info("  Window summaries upsert   : %d", stats.window_summaries_upserted)
    logger.info("  Online hours BRT upsert   : %d", stats.online_hours_upserted)
    logger.info("  Demografia upsert         : %d", stats.demographics_upserted)
    logger.info("  Mídias upsert             : %d", stats.media_upserted)
    logger.info("  Coortes mídia upsert      : %d", stats.media_cohorts_upserted)
    logger.info("  Comentários LGPD upsert   : %d", stats.comments_upserted)
    logger.info("  Comentários PII filtrados : %d", stats.comments_pii_scrubbed)
    logger.info("  Stories ativos upsert     : %d", stats.stories_upserted)
    logger.info("  Contas benchmark upsert   : %d", stats.competitors_upserted)
    logger.info("  BUC final                 : %s", format_buc_usage(stats.latest_buc))
    logger.info(
        "  BUC pico / App-Usage pico : %d%% / %d%%",
        stats.peak_buc_pct,
        stats.peak_app_usage_pct,
    )
    logger.info("=" * 72)
    return stats


def _configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stdout,
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extrator Meta Graph API v27.0 — Pesca ICRJ Analytics",
    )
    parser.add_argument(
        "--mode",
        choices=("backfill", "daily"),
        default="daily",
        help="Modo de execução: 'backfill' (histórico completo) ou 'daily' (rollback 3 dias).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=DEFAULT_CONCURRENCY_WORKERS,
        help="Número máximo de threads HTTP concorrentes (padrão: 4).",
    )
    return parser


def main() -> None:
    _configure_logging()
    parser = _build_arg_parser()
    args = parser.parse_args()
    try:
        run_extraction(mode=args.mode, workers=max(1, args.workers))
    except MetaTokenExpiredError:
        sys.exit(1)
    except Exception as exc:
        logger.error("[ERRO FATAL] %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
