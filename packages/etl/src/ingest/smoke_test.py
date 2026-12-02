"""Smoke test da Meta Graph API v27.0 — Sprint 0 (Pesca ICRJ Analytics)."""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from src.config import Settings, load_settings
from src.ingest.client import format_buc_usage, parse_buc_header

BUC_BACKOFF_THRESHOLD = 75
PREVENTIVE_BACKOFF_SECONDS = 5.0
REQUEST_TIMEOUT_SECONDS = 30.0


@dataclass(frozen=True)
class EndpointCheck:
    """Definição de um endpoint a ser validado no smoke test."""

    name: str
    path: str
    params: dict[str, str | int]


def build_last_7_days_window(reference_utc: datetime | None = None) -> tuple[int, int]:
    """Gera janela determinística de 7 dias em Unix timestamp (UTC)."""
    now_utc = (reference_utc or datetime.now(UTC)).replace(microsecond=0)
    since_utc = now_utc - timedelta(days=7)
    return int(since_utc.timestamp()), int(now_utc.timestamp())


def _sanitize_text(text: str, secret_token: str) -> str:
    if not secret_token:
        return text
    return text.replace(secret_token, "[REDACTED]")


def _extract_error_payload(response: httpx.Response, secret_token: str) -> dict[str, Any] | str:
    try:
        payload = response.json()
    except ValueError:
        return _sanitize_text(response.text, secret_token)

    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    sanitized = _sanitize_text(serialized, secret_token)
    try:
        parsed = json.loads(sanitized)
        return parsed if isinstance(parsed, dict) else sanitized
    except ValueError:
        return sanitized


def _summarize_payload(endpoint_name: str, payload: dict[str, Any]) -> None:
    if endpoint_name == "me_accounts":
        pages = payload.get("data", [])
        print(f"  Paginas retornadas: {len(pages)}")
        for page in pages:
            ig_acc = page.get("instagram_business_account") or {}
            print(
                f"    - Page id={page.get('id')} | name={page.get('name')} | "
                f"ig_id={ig_acc.get('id')} | ig_username={ig_acc.get('username')}"
            )
    elif endpoint_name == "ig_profile":
        print(
            "  Perfil IG: "
            f"id={payload.get('id')} | "
            f"username={payload.get('username')} | "
            f"followers_count={payload.get('followers_count')} | "
            f"follows_count={payload.get('follows_count')} | "
            f"media_count={payload.get('media_count')} | "
            f"website={payload.get('website')}"
        )
    elif endpoint_name == "ig_insights":
        metrics = payload.get("data", [])
        print(f"  Metricas retornadas: {len(metrics)}")
        for metric in metrics:
            total_value = metric.get("total_value") or {}
            value = total_value.get("value")
            breakdowns = total_value.get("breakdowns") or []
            print(
                f"    - {metric.get('name')}: total_value.value={value} "
                f"(breakdowns={len(breakdowns)})"
            )
            for bd in breakdowns:
                dim_keys = bd.get("dimension_keys") or []
                results = bd.get("results") or []
                print(f"      breakdown {dim_keys}: {len(results)} segmentos")
                for seg in results[:5]:
                    print(
                        f"        dim={seg.get('dimension_values')} -> value={seg.get('value')}"
                    )
    elif endpoint_name == "ig_media":
        items = payload.get("data", [])
        print(f"  Midias retornadas: {len(items)}")
        for item in items:
            print(
                f"    - id={item.get('id')} | type={item.get('media_type')} | "
                f"product={item.get('media_product_type')} | "
                f"audio={item.get('media_audio_type')} | "
                f"timestamp={item.get('timestamp')}"
            )
    elif endpoint_name == "ig_collaborative_media":
        items = payload.get("data", [])
        print(f"  Midias colaborativas retornadas: {len(items)}")
        for item in items:
            print(
                f"    - id={item.get('id')} | type={item.get('media_type')} | "
                f"product={item.get('media_product_type')} | "
                f"timestamp={item.get('timestamp')}"
            )


def build_checks(settings: Settings) -> tuple[list[EndpointCheck], tuple[int, int]]:
    """Monta as 5 chamadas obrigatorias do smoke test da Sprint 0."""
    ig_id = settings.ig_user_id
    since_ts, until_ts = build_last_7_days_window()
    checks = [
        EndpointCheck(
            name="me_accounts",
            path="/me/accounts",
            params={"fields": "id,name,instagram_business_account{id,username}"},
        ),
        EndpointCheck(
            name="ig_profile",
            path=f"/{ig_id}",
            params={
                "fields": "id,username,followers_count,follows_count,media_count,website",
            },
        ),
        EndpointCheck(
            name="ig_insights",
            path=f"/{ig_id}/insights",
            params={
                "metric": "reach,views",
                "period": "day",
                "metric_type": "total_value",
                "breakdown": "media_product_type,follow_type",
                "since": since_ts,
                "until": until_ts,
            },
        ),
        EndpointCheck(
            name="ig_media",
            path=f"/{ig_id}/media",
            params={
                "fields": "id,media_type,media_product_type,timestamp,media_audio_type",
                "limit": 3,
            },
        ),
        EndpointCheck(
            name="ig_collaborative_media",
            path=f"/{ig_id}/collaborative_media",
            params={
                "fields": "id,media_type,media_product_type,timestamp",
                "limit": 3,
            },
        ),
    ]
    return checks, (since_ts, until_ts)


def run_smoke_test(settings: Settings) -> int:
    """Executa sequencialmente os 5 endpoints do smoke test na Graph API v27.0."""
    token = settings.ig_access_token.get_secret_value()
    checks, (since_ts, until_ts) = build_checks(settings)

    since_iso = datetime.fromtimestamp(since_ts, tz=UTC).isoformat()
    until_iso = datetime.fromtimestamp(until_ts, tz=UTC).isoformat()

    print("=== Pesca ICRJ Analytics — Smoke Test Meta Graph API ===")
    print(f"Base URL : {settings.graph_api_base_url}")
    print(f"IG User  : {settings.ig_user_id}")
    print(f"Janela 7d: since={since_ts} ({since_iso}) | until={until_ts} ({until_iso})")
    print("-" * 72)

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }

    with httpx.Client(
        base_url=settings.graph_api_base_url,
        headers=headers,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as client:
        for index, check in enumerate(checks, start=1):
            print(f"\n[{index}/{len(checks)}] GET {check.path} ({check.name})")
            try:
                response = client.get(check.path, params=check.params)
            except httpx.HTTPError as exc:
                safe_error = _sanitize_text(str(exc), token)
                print(f"  [ERRO DE REDE] {type(exc).__name__}: {safe_error}", file=sys.stderr)
                return 1

            buc_entries = parse_buc_header(response.headers.get("X-Business-Use-Case-Usage"))
            print(f"  HTTP Status: {response.status_code}")
            print(f"  X-Business-Use-Case-Usage: {format_buc_usage(buc_entries)}")

            if response.is_error:
                sys.stdout.flush()
                error_payload = _extract_error_payload(response, token)
                meta_error = (
                    error_payload.get("error", {}) if isinstance(error_payload, dict) else {}
                )
                error_code = meta_error.get("code")
                if error_code == 190:
                    print(
                        "  [ALERTA CRITICO] HTTP Error 190 (token invalido ou expirado). "
                        "Abortando imediatamente sem retentativa.",
                        file=sys.stderr,
                    )
                print("  Payload de erro da Meta:", file=sys.stderr)
                if isinstance(error_payload, dict):
                    print(
                        json.dumps(error_payload, ensure_ascii=False, indent=2),
                        file=sys.stderr,
                    )
                else:
                    print(error_payload, file=sys.stderr)
                return 1

            payload = response.json()
            _summarize_payload(check.name, payload)

            max_usage = max((entry.max_pct for entry in buc_entries), default=0)
            if max_usage >= BUC_BACKOFF_THRESHOLD:
                print(
                    f"  [AVISO BUC] Cota em {max_usage}% (>= {BUC_BACKOFF_THRESHOLD}%). "
                    f"Aplicando backoff preventivo de {PREVENTIVE_BACKOFF_SECONDS:.1f}s..."
                )
                time.sleep(PREVENTIVE_BACKOFF_SECONDS)

    print("\n" + "-" * 72)
    print("Smoke test concluido com sucesso (5/5 endpoints HTTP 200).")
    return 0


def main() -> None:
    try:
        settings = load_settings()
    except Exception as exc:
        print(f"[ERRO DE CONFIGURACAO] {exc}", file=sys.stderr)
        sys.exit(1)

    exit_code = run_smoke_test(settings)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
