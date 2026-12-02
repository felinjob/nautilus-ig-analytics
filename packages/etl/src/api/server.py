"""Servidor FastAPI Read-Only sobre DuckDB — Pesca ICRJ Analytics (v3.1)."""

from __future__ import annotations

import subprocess
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from src.api.services import (
    api_cache,
    build_compliance,
    build_editorial,
    build_overview,
    build_stories_comments,
    build_strategy,
)
from src.config import MONOREPO_ROOT
from src.db.schema import DEFAULT_DB_PATH

ETL_DIR = MONOREPO_ROOT / "packages" / "etl"
NOTEBOOK_REL_PATH = "../../notebooks/01_editorial_insights.ipynb"

app = FastAPI(
    title="Pesca ICRJ Analytics API",
    version="3.1.0",
    description="API local read-only sobre DuckDB — Rigor Estatístico, STL & Meta Graph API v27.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_sync_lock = threading.Lock()
_sync_state: dict[str, Any] = {
    "status": "idle",
    "step": None,
    "started_at": None,
    "finished_at": None,
    "error": None,
}


def _ensure_warehouse_exists() -> Path:
    if not DEFAULT_DB_PATH.exists():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Warehouse DuckDB não encontrado. Execute o backfill primeiro.",
        )
    return DEFAULT_DB_PATH


@app.get("/api/health")
def health() -> dict[str, Any]:
    with _sync_lock:
        sync_status = _sync_state["status"]
    return {
        "status": "ok",
        "version": app.version,
        "warehouse_exists": DEFAULT_DB_PATH.exists(),
        "sync_status": sync_status,
    }


@app.get("/api/overview")
def get_overview() -> dict[str, Any]:
    return build_overview(_ensure_warehouse_exists())


@app.get("/api/editorial")
def get_editorial() -> dict[str, Any]:
    return build_editorial(_ensure_warehouse_exists())


@app.get("/api/stories-comments")
def get_stories_and_comments() -> dict[str, Any]:
    return build_stories_comments(_ensure_warehouse_exists())


@app.get("/api/strategy")
def get_strategy_intelligence() -> dict[str, Any]:
    return build_strategy(_ensure_warehouse_exists())


@app.get("/api/compliance")
def get_compliance() -> dict[str, Any]:
    return build_compliance(_ensure_warehouse_exists())


def _run_daily_sync_pipeline() -> None:
    try:
        with _sync_lock:
            _sync_state["step"] = "meta_api_daily"

        res_etl = subprocess.run(
            ["uv", "run", "python", "-m", "src.ingest.meta_api", "--mode", "daily"],
            cwd=str(ETL_DIR),
            capture_output=True,
            text=True,
            check=False,
        )
        if res_etl.returncode != 0:
            err_tail = (res_etl.stderr or res_etl.stdout or "Falha no extrator daily")[-400:]
            raise RuntimeError(
                f"meta_api --mode daily falhou (rc={res_etl.returncode}): {err_tail}"
            )

        with _sync_lock:
            _sync_state["step"] = "notebook_refresh"

        res_nb = subprocess.run(
            [
                "uv",
                "run",
                "jupyter",
                "nbconvert",
                "--to",
                "notebook",
                "--execute",
                "--inplace",
                NOTEBOOK_REL_PATH,
            ],
            cwd=str(ETL_DIR),
            capture_output=True,
            text=True,
            check=False,
        )
        if res_nb.returncode != 0:
            err_tail = (res_nb.stderr or res_nb.stdout or "Falha no nbconvert")[-400:]
            raise RuntimeError(f"nbconvert falhou (rc={res_nb.returncode}): {err_tail}")

        api_cache.clear()
        with _sync_lock:
            _sync_state["status"] = "succeeded"
            _sync_state["step"] = "completed"
            _sync_state["finished_at"] = datetime.now(UTC).isoformat()
            _sync_state["error"] = None
    except Exception as exc:
        with _sync_lock:
            _sync_state["status"] = "failed"
            _sync_state["finished_at"] = datetime.now(UTC).isoformat()
            _sync_state["error"] = str(exc)


@app.get("/api/sync/status")
def get_sync_status() -> dict[str, Any]:
    with _sync_lock:
        return dict(_sync_state)


@app.post("/api/sync/daily", status_code=status.HTTP_202_ACCEPTED)
def trigger_daily_sync() -> dict[str, Any]:
    with _sync_lock:
        if _sync_state["status"] == "running":
            return {
                "accepted": False,
                "message": "Sincronização diária já está em andamento.",
                **dict(_sync_state),
            }
        _sync_state["status"] = "running"
        _sync_state["step"] = "queued"
        _sync_state["started_at"] = datetime.now(UTC).isoformat()
        _sync_state["finished_at"] = None
        _sync_state["error"] = None

    worker = threading.Thread(target=_run_daily_sync_pipeline, daemon=True)
    worker.start()

    with _sync_lock:
        return {
            "accepted": True,
            "message": (
                "Sincronização Rollback 3d + atualização do briefing iniciada em background."
            ),
            **dict(_sync_state),
        }
