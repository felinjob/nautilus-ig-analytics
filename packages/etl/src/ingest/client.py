"""Cliente HTTP thread-safe e telemetria de cotas para Meta Graph API v27.0."""

from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from src.config import Settings

logger = logging.getLogger(__name__)

BRT_TZ = ZoneInfo("America/Sao_Paulo")
PST_TZ = ZoneInfo("America/Los_Angeles")

REQUEST_TIMEOUT_SECONDS = 30.0
BUC_PAUSE_THRESHOLD = 70
APP_USAGE_PAUSE_THRESHOLD = 75
MAX_TRANSIENT_RETRIES = 3


@dataclass(frozen=True)
class BucUsageEntry:
    """Métricas de consumo retornadas no cabeçalho X-Business-Use-Case-Usage."""

    business_id: str
    usage_type: str
    call_count: int
    total_cputime: int
    total_time: int
    estimated_time_to_regain_access: int = 0

    @property
    def max_pct(self) -> int:
        return max(self.call_count, self.total_cputime, self.total_time)


def parse_buc_header(header_value: str | None) -> list[BucUsageEntry]:
    """Faz o parsing do cabeçalho X-Business-Use-Case-Usage da Meta."""
    if not header_value:
        return []
    try:
        raw = json.loads(header_value)
    except json.JSONDecodeError:
        return []
    if not isinstance(raw, dict):
        return []

    entries: list[BucUsageEntry] = []
    for business_id, buckets in raw.items():
        if not isinstance(buckets, list):
            continue
        for item in buckets:
            if not isinstance(item, dict):
                continue
            entries.append(
                BucUsageEntry(
                    business_id=str(business_id),
                    usage_type=str(item.get("type", "unknown")),
                    call_count=int(item.get("call_count", 0)),
                    total_cputime=int(item.get("total_cputime", 0)),
                    total_time=int(item.get("total_time", 0)),
                    estimated_time_to_regain_access=int(
                        item.get("estimated_time_to_regain_access", 0)
                    ),
                )
            )
    return entries


def format_buc_usage(entries: list[BucUsageEntry]) -> str:
    """Formata o consumo BUC para exibição em logs."""
    if not entries:
        return "ausente na resposta"
    parts = [
        (
            f"[{entry.usage_type}] "
            f"call_count={entry.call_count}% | "
            f"total_cputime={entry.total_cputime}% | "
            f"total_time={entry.total_time}%"
        )
        for entry in entries
    ]
    return "; ".join(parts)


class MetaApiError(Exception):
    """Erro estruturado retornado pela Meta Graph API v27.0."""

    def __init__(
        self,
        status_code: int,
        code: int | None,
        subcode: int | None,
        error_type: str | None,
        message: str,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.subcode = subcode
        self.error_type = error_type
        self.message = message
        super().__init__(
            f"HTTP {status_code} | code={code} subcode={subcode} ({error_type}): {message}"
        )


class MetaTokenExpiredError(MetaApiError):
    """Erro crítico HTTP 190 — abort imediato sem retentativas."""


@dataclass
class RunStats:
    """Telemetria e auditoria de uma execução do extrator."""

    total_requests: int = 0
    latest_buc: list[BucUsageEntry] = field(default_factory=list)
    peak_buc_pct: int = 0
    peak_app_usage_pct: int = 0
    daily_snapshots_upserted: int = 0
    window_summaries_upserted: int = 0
    online_hours_upserted: int = 0
    demographics_upserted: int = 0
    media_upserted: int = 0
    media_cohorts_upserted: int = 0
    comments_upserted: int = 0
    comments_pii_scrubbed: int = 0
    stories_upserted: int = 0
    competitors_upserted: int = 0
    collab_warnings: list[str] = field(default_factory=list)
    media_insight_warnings: list[str] = field(default_factory=list)
    competitor_warnings: list[str] = field(default_factory=list)
    story_warnings: list[str] = field(default_factory=list)


def parse_meta_timestamp(raw_ts: str | None) -> tuple[datetime | None, datetime | None]:
    """Converte timestamp ISO-8601 da Meta em tupla (utc_naive, brt_naive)."""
    if not raw_ts:
        return None, None
    cleaned = raw_ts.strip()
    if cleaned.endswith("+0000") or cleaned.endswith("-0000"):
        cleaned = f"{cleaned[:-5]}+00:00"
    elif cleaned.endswith("Z"):
        cleaned = f"{cleaned[:-1]}+00:00"
    try:
        aware_dt = datetime.fromisoformat(cleaned)
    except ValueError:
        return None, None
    if aware_dt.tzinfo is None:
        aware_dt = aware_dt.replace(tzinfo=UTC)
    utc_naive = aware_dt.astimezone(UTC).replace(tzinfo=None)
    brt_naive = aware_dt.astimezone(BRT_TZ).replace(tzinfo=None)
    return utc_naive, brt_naive


def extract_total_value(metric_obj: dict[str, Any]) -> float | int | None:
    """Lê métrica priorizando total_value.value (regra v27.0) com fallback para media lifetime."""
    total_value = metric_obj.get("total_value")
    if isinstance(total_value, dict) and "value" in total_value:
        val = total_value.get("value")
        return val if isinstance(val, (int, float)) else None

    values = metric_obj.get("values")
    if isinstance(values, list) and values and isinstance(values[0], dict):
        val = values[0].get("value")
        return val if isinstance(val, (int, float)) else None
    return None


class MetaGraphClient:
    """Cliente HTTP resiliente e thread-safe para Meta Graph API v27.0.

    Coordena globalmente o backoff preventivo (X-Business-Use-Case-Usage e X-App-Usage)
    entre threads trabalhadoras e dispara abort imediato em HTTP Error 190.
    """

    def __init__(self, settings: Settings, stats: RunStats, *, max_connections: int = 8) -> None:
        self._settings = settings
        self._token = settings.ig_access_token.get_secret_value()
        self._stats = stats
        self._lock = threading.Lock()
        self._cooldown_until: float = 0.0
        self._token_expired_error: MetaTokenExpiredError | None = None
        self._client = httpx.Client(
            base_url=settings.graph_api_base_url,
            headers={
                "Authorization": f"Bearer {self._token}",
                "Accept": "application/json",
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
            limits=httpx.Limits(
                max_connections=max_connections,
                max_keepalive_connections=max_connections,
            ),
        )

    def __enter__(self) -> MetaGraphClient:
        return self

    def __exit__(self, *args: object) -> None:
        self._client.close()

    def _sanitize(self, text: str) -> str:
        return text.replace(self._token, "[REDACTED]") if self._token else text

    def _wait_for_cooldown_if_needed(self) -> None:
        while True:
            with self._lock:
                if self._token_expired_error is not None:
                    raise self._token_expired_error
                remaining = self._cooldown_until - time.monotonic()
            if remaining <= 0:
                return
            time.sleep(min(remaining, 1.0))

    def _extend_cooldown(self, pause_sec: float) -> None:
        target = time.monotonic() + pause_sec
        with self._lock:
            if target > self._cooldown_until:
                self._cooldown_until = target

    def _record_quotas_and_throttle(self, response: httpx.Response) -> None:
        pause_sec = 0.0
        buc_entries = parse_buc_header(response.headers.get("X-Business-Use-Case-Usage"))
        if buc_entries:
            max_pct = max(entry.max_pct for entry in buc_entries)
            with self._lock:
                self._stats.latest_buc = buc_entries
                if max_pct > self._stats.peak_buc_pct:
                    self._stats.peak_buc_pct = max_pct

            if max_pct >= BUC_PAUSE_THRESHOLD:
                pause_sec = 30.0 if max_pct >= 90 else (15.0 if max_pct >= 80 else 5.0)
                logger.warning(
                    "[BUC ADAPTATIVO] Cota em %d%% (%s). Pausa coordenada de %.1fs...",
                    max_pct,
                    format_buc_usage(buc_entries),
                    pause_sec,
                )

        app_header = response.headers.get("X-App-Usage")
        if app_header:
            try:
                app_raw = json.loads(app_header)
                if isinstance(app_raw, dict):
                    app_pct = max(
                        int(app_raw.get("call_count", 0)),
                        int(app_raw.get("total_cputime", 0)),
                        int(app_raw.get("total_time", 0)),
                    )
                    with self._lock:
                        if app_pct > self._stats.peak_app_usage_pct:
                            self._stats.peak_app_usage_pct = app_pct
                    if app_pct >= APP_USAGE_PAUSE_THRESHOLD:
                        logger.warning(
                            "[X-APP-USAGE] Cota plataforma em %d%%. Pausa coordenada de 10.0s...",
                            app_pct,
                        )
                        pause_sec = max(pause_sec, 10.0)
            except ValueError:
                pass

        if pause_sec > 0:
            self._extend_cooldown(pause_sec)
            self._wait_for_cooldown_if_needed()

    def get_json(self, path: str, params: dict[str, str | int] | None = None) -> dict[str, Any]:
        """Executa GET na v27.0 com checagem BUC/App-Usage e abort imediato em Error 190."""
        last_exc: Exception | None = None
        for attempt in range(1, MAX_TRANSIENT_RETRIES + 1):
            self._wait_for_cooldown_if_needed()
            with self._lock:
                self._stats.total_requests += 1

            try:
                response = self._client.get(path, params=params)
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < MAX_TRANSIENT_RETRIES:
                    time.sleep(2.0 * attempt)
                    continue
                raise RuntimeError(
                    f"Erro de rede em GET {path}: {self._sanitize(str(exc))}"
                ) from exc

            self._record_quotas_and_throttle(response)

            if not response.is_error:
                payload = response.json()
                return payload if isinstance(payload, dict) else {"data": payload}

            code: int | None = None
            subcode: int | None = None
            err_type: str | None = None
            message = self._sanitize(response.text[:400])
            try:
                err_body = response.json()
                if isinstance(err_body, dict) and isinstance(err_body.get("error"), dict):
                    err = err_body["error"]
                    code = int(err["code"]) if err.get("code") is not None else None
                    subcode = (
                        int(err["error_subcode"])
                        if err.get("error_subcode") is not None
                        else None
                    )
                    err_type = str(err.get("type") or "")
                    message = self._sanitize(str(err.get("message") or message))
            except ValueError:
                pass

            if code == 190:
                token_err = MetaTokenExpiredError(
                    response.status_code, code, subcode, err_type, message
                )
                with self._lock:
                    self._token_expired_error = token_err
                logger.critical(
                    "[ALERTA CRITICO] HTTP Error 190 (token inválido ou expirado). "
                    "Abortando imediatamente sem retentativa."
                )
                raise token_err

            # Erros de rate limit BUC/Plataforma (80002, 4, 17, 613): não insistir em loop curto
            if code in {80002, 4, 17, 613}:
                raise MetaApiError(response.status_code, code, subcode, err_type, message)

            is_transient = response.status_code in {429, 500, 502, 503, 504}
            if is_transient and attempt < MAX_TRANSIENT_RETRIES:
                time.sleep(3.0 * attempt)
                continue

            raise MetaApiError(response.status_code, code, subcode, err_type, message)

        raise RuntimeError(f"Falha inesperada em GET {path}: {last_exc}")
