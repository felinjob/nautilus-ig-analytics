"""Cache em memória invalidado por fingerprint de arquivo + abertura resiliente DuckDB."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, TypeVar

import duckdb

from src.db.schema import get_connection

T = TypeVar("T")

FileFingerprint = tuple[tuple[str, int, int], ...]


def compute_fingerprint(paths: tuple[Path, ...]) -> FileFingerprint:
    """Retorna assinatura imutável (caminho, mtime_ns, size) para invalidação de cache."""
    parts: list[tuple[str, int, int]] = []
    for path in paths:
        try:
            st = path.stat()
            parts.append((str(path), st.st_mtime_ns, st.st_size))
        except OSError:
            parts.append((str(path), -1, -1))
    return tuple(parts)


class FileFingerprintCache:
    """Cache thread-safe em memória que invalida automaticamente quando os arquivos mudam."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[str, tuple[FileFingerprint, Any]] = {}

    def get_or_compute(
        self,
        key: str,
        watched_paths: tuple[Path, ...],
        compute_fn: Callable[[], T],
    ) -> T:
        fingerprint = compute_fingerprint(watched_paths)
        with self._lock:
            cached = self._entries.get(key)
            if cached is not None and cached[0] == fingerprint:
                return cached[1]

        value = compute_fn()
        with self._lock:
            self._entries[key] = (fingerprint, value)
        return value

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


@contextmanager
def open_readonly_with_retry(
    db_path: Path,
    *,
    retries: int = 5,
    base_delay_sec: float = 0.2,
) -> Iterator[duckdb.DuckDBPyConnection]:
    """Abre conexão DuckDB read_only=True com retry curto contra lock transitório no Windows."""
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            conn = get_connection(db_path, read_only=True)
            break
        except duckdb.IOException as exc:
            last_exc = exc
            if attempt + 1 < retries:
                time.sleep(base_delay_sec * (attempt + 1))
                continue
            raise
    else:
        raise RuntimeError(f"Falha ao abrir DuckDB read_only em {db_path}: {last_exc}")

    try:
        yield conn
    finally:
        conn.close()
