"""Sanitização de texto livre e anonimização irreversível — Conformidade LGPD & ANPD 2026."""

from __future__ import annotations

import hashlib
import re
from typing import Any

RE_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
RE_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
RE_PHONE_BR = re.compile(
    r"(?:\+?55\s*)?(?:\(?\d{2}\)?\s*)?(?:9\s*)?\d{4}[-\s]\d{4}\b"
)
RE_MENTION = re.compile(r"(?<![A-Za-z0-9._%+-])@([A-Za-z0-9_.]+)")
OFFICIAL_HANDLES = frozenset({"pesca.icrj", "iateclubedoriodejaneiro"})


def hash_author_lgpd(comment_obj: dict[str, Any], comment_id: str) -> str:
    """Gera hash SHA-256 irreversível sobre from.id e username e descarta PII em memória."""
    from_obj = comment_obj.get("from")
    raw_from_id = ""
    raw_username = ""
    if isinstance(from_obj, dict):
        raw_from_id = str(from_obj.get("id") or "").strip()
        raw_username = str(from_obj.get("username") or "").strip().lower()
    if not raw_username:
        raw_username = str(comment_obj.get("username") or "").strip().lower()

    seed = (
        f"{raw_from_id}|{raw_username}"
        if (raw_from_id or raw_username)
        else f"anon|{comment_id}"
    )
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


def scrub_comment_lgpd(text: str | None) -> tuple[str | None, bool, bool]:
    """Remove e-mails, CPFs, telefones e @menções de terceiros antes da persistência no DuckDB.

    Retorna `(texto_sanitizado, pii_scrubbed, has_friend_mention)`.
    """
    if text is None:
        return None, False, False

    scrubbed = text
    changed = False
    has_friend_mention = "[MENTION_LGPD]" in scrubbed

    for pattern, placeholder in (
        (RE_EMAIL, "[EMAIL_LGPD]"),
        (RE_CPF, "[CPF_LGPD]"),
        (RE_PHONE_BR, "[FONE_LGPD]"),
    ):
        next_text, count = pattern.subn(placeholder, scrubbed)
        if count > 0:
            changed = True
            scrubbed = next_text

    def _replace_mention(match: re.Match[str]) -> str:
        nonlocal changed, has_friend_mention
        handle = match.group(1).lower()
        if handle in OFFICIAL_HANDLES:
            return match.group(0)
        changed = True
        has_friend_mention = True
        return "[MENTION_LGPD]"

    scrubbed = RE_MENTION.sub(_replace_mention, scrubbed)
    return scrubbed, changed, has_friend_mention
