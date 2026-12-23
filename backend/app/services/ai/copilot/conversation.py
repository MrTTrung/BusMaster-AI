"""Bounded conversation memory for the Copilot (TASK 24 phase 8).

- Kept in process memory only (D-15 storage not approved), keyed by user id
  and role: another account, or the same account under another role, cannot
  read or continue a conversation (404, same as "does not exist").
- At most AI_CONVERSATION_MAX_PER_USER conversations per user (the oldest is
  dropped), AI_CONVERSATION_MAX_TURNS turns each, removed after
  AI_CONVERSATION_TTL_SECONDS without use. Only the last
  AI_CONVERSATION_CONTEXT_TURNS turns are sent to the AI.
- Text only: no audio, no raw tool data. Reference codes (DH-01…) live here
  so follow-up questions can point at earlier results.
- One message at a time per conversation: a second concurrent message is
  refused (409) instead of interleaving.
"""

from __future__ import annotations

import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Deque, Optional

from fastapi import HTTPException, status as http_status

from app.core.config import settings
from app.services.ai.copilot.refs import RefRegistry


@dataclass
class Turn:
    role: str  # "user" | "assistant"
    text: str
    at: float
    tools: list[str] = field(default_factory=list)


@dataclass
class Conversation:
    id: str
    owner: str
    created_at: float
    updated_at: float
    turns: Deque[Turn]
    refs: RefRegistry = field(default_factory=RefRegistry)
    page: Optional[str] = None
    busy: threading.Lock = field(default_factory=threading.Lock)

    def title(self) -> str:
        first = next((t.text for t in self.turns if t.role == "user"), "Cuộc trò chuyện mới")
        return first if len(first) <= 60 else first[:59] + "…"

    def recent(self) -> list[Turn]:
        n = max(0, settings.AI_CONVERSATION_CONTEXT_TURNS)
        return list(self.turns)[-n:] if n else []

    def add(self, role: str, text: str, tools: Optional[list[str]] = None, now: Optional[float] = None) -> None:
        self.turns.append(Turn(role=role, text=text, at=now or time.time(), tools=tools or []))


def _not_found() -> HTTPException:
    return HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="Không tìm thấy cuộc trò chuyện (có thể đã hết hạn)")


class ConversationStore:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._items: dict[str, Conversation] = {}

    def _ttl(self) -> int:
        return max(60, settings.AI_CONVERSATION_TTL_SECONDS)

    def _prune(self, now: float) -> None:
        for key in [k for k, c in self._items.items() if c.updated_at + self._ttl() <= now]:
            self._items.pop(key, None)

    def get(self, owner: str, conversation_id: str) -> Conversation:
        with self._lock:
            self._prune(self._clock())
            conv = self._items.get(conversation_id)
        if conv is None or conv.owner != owner:
            raise _not_found()
        return conv

    def get_or_create(self, owner: str, conversation_id: Optional[str]) -> Conversation:
        if conversation_id:
            return self.get(owner, conversation_id)
        with self._lock:
            now = self._clock()
            self._prune(now)
            mine = sorted((c for c in self._items.values() if c.owner == owner), key=lambda c: c.updated_at)
            limit = max(1, settings.AI_CONVERSATION_MAX_PER_USER)
            for old in mine[: max(0, len(mine) - limit + 1)]:
                self._items.pop(old.id, None)
            conv = Conversation(
                id=secrets.token_urlsafe(12), owner=owner, created_at=now, updated_at=now,
                turns=deque(maxlen=max(2, settings.AI_CONVERSATION_MAX_TURNS) * 2),
            )
            self._items[conv.id] = conv
            return conv

    def touch(self, conv: Conversation) -> None:
        conv.updated_at = self._clock()

    def list(self, owner: str) -> list[Conversation]:
        with self._lock:
            self._prune(self._clock())
            return sorted((c for c in self._items.values() if c.owner == owner), key=lambda c: -c.updated_at)

    def delete(self, owner: str, conversation_id: str) -> None:
        self.get(owner, conversation_id)
        with self._lock:
            self._items.pop(conversation_id, None)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


conversation_store = ConversationStore()
