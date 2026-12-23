"""In-memory store for parsed documents (TASK 24 phase 4).

Documents live only in process memory, keyed by user id *and* role, so
another account or the same account under another role never sees them.
They expire after ``AI_DOC_TTL_SECONDS``; each user keeps at most
``AI_DOC_MAX_PER_USER`` (a new upload over the limit is refused, nothing is
evicted silently). Restarting the backend drops everything, which is the
intended retention: no file is kept longer than needed.
"""

from __future__ import annotations

import re
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

from fastapi import HTTPException, status as http_status

from app.core.config import settings
from app.services.ai.documents.parsers import ParsedDocument
from app.services.ai.guard import AIRequestLimiter

_PHONE = re.compile(r"(?<![\w])(?:\+?84|0)(?:[\s.\-]?\d){8,10}(?![\w])")
_EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_LONG_DIGITS = re.compile(r"(?<!\d)\d{9,}(?!\d)")


def mask_personal_data(text: str) -> tuple[str, int]:
    """Mask e-mail addresses, phone numbers and long digit runs (ID cards,
    bank accounts) before text is sent to the AI provider."""
    count = 0

    def sub(pattern: re.Pattern, label: str, value: str) -> str:
        nonlocal count
        value, n = pattern.subn(label, value)
        count += n
        return value

    text = sub(_EMAIL, "[email]", text)
    text = sub(_PHONE, "[số điện thoại]", text)
    text = sub(_LONG_DIGITS, "[dãy số]", text)
    return text, count


@dataclass
class StoredDocument:
    id: str
    owner: str
    doc: ParsedDocument
    created_at: float
    expires_at: float
    personal_data_found: int


def owner_key(user) -> str:
    return f"{user.id}:{(user.role or '').upper()}"


class DocumentStore:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._docs: dict[str, StoredDocument] = {}

    def _prune(self, now: float) -> None:
        for key in [k for k, d in self._docs.items() if d.expires_at <= now]:
            self._docs.pop(key, None)

    def put(self, owner: str, doc: ParsedDocument) -> StoredDocument:
        found = sum(mask_personal_data(c.text)[1] for c in doc.chunks)
        with self._lock:
            now = self._clock()
            self._prune(now)
            mine = [d for d in self._docs.values() if d.owner == owner]
            if len(mine) >= settings.AI_DOC_MAX_PER_USER:
                raise HTTPException(
                    status_code=http_status.HTTP_409_CONFLICT,
                    detail=f"Bạn đã có {settings.AI_DOC_MAX_PER_USER} tài liệu đang mở. Vui lòng xoá bớt trước khi tải thêm.",
                )
            stored = StoredDocument(
                id=secrets.token_urlsafe(12), owner=owner, doc=doc, created_at=now,
                expires_at=now + max(60, settings.AI_DOC_TTL_SECONDS), personal_data_found=found,
            )
            self._docs[stored.id] = stored
            return stored

    def get(self, owner: str, doc_id: str) -> StoredDocument:
        with self._lock:
            self._prune(self._clock())
            stored = self._docs.get(doc_id)
        if stored is None or stored.owner != owner:
            # Same answer for "expired", "never existed" and "someone else's".
            raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài liệu (có thể đã hết hạn)")
        return stored

    def list(self, owner: str) -> list[StoredDocument]:
        with self._lock:
            self._prune(self._clock())
            return sorted((d for d in self._docs.values() if d.owner == owner), key=lambda d: d.created_at)

    def delete(self, owner: str, doc_id: str) -> None:
        self.get(owner, doc_id)
        with self._lock:
            self._docs.pop(doc_id, None)

    def clear(self) -> None:
        with self._lock:
            self._docs.clear()


document_store = DocumentStore()
# Parsing costs CPU, not tokens: its own limit, so uploads do not use up the AI quota.
upload_limiter = AIRequestLimiter(20, 600)


def find(owner: str, doc_ids: list[str]) -> list[StoredDocument]:
    seen: list[str] = []
    for doc_id in doc_ids:
        if doc_id not in seen:
            seen.append(doc_id)
    return [document_store.get(owner, d) for d in seen]


def get_optional(owner: str, doc_id: str) -> Optional[StoredDocument]:
    try:
        return document_store.get(owner, doc_id)
    except HTTPException:
        return None
