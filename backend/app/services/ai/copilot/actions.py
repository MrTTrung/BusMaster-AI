"""Pending WRITE actions and their confirmation (TASK 24 phase 7).

Flow: the orchestrator calls ``prepare_action`` → the tool validates and
builds a preview → a PENDING action is stored (process memory, TTL
AI_ACTION_TTL_SECONDS, owner = user id + role). Nothing is written.

Only the user can confirm, through POST /ai/copilot/actions/{id}/confirm
with ``{"confirm": true}``; the AI has no tool or path to it. Confirmation:
- same owner (another account or role gets 404), not expired (410),
  not cancelled (409);
- the tool must still be allowed for the user's current role (re-read
  from the database by the auth dependency);
- one execution only: a per-action lock; a repeated confirm returns the
  first result with ``already_executed=true`` (double click, retry);
- the tool re-runs the service checks on fresh data, stages an audit event
  and commits in one transaction; the real record is returned.
"""

from __future__ import annotations

import json
import logging
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from fastapi import HTTPException, status as http_status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.user import User
from app.schemas.ai_copilot import PendingActionOut
from app.services.ai.copilot.tools import REGISTRY, Tool, ToolContext, ToolError

logger = logging.getLogger(__name__)


@dataclass
class PendingAction:
    id: str
    owner: str
    tool: str
    title: str
    impact: list[str]
    fields: list[list[str]]
    warnings: list[str]
    args: dict[str, Any]
    created_at: float
    expires_at: float
    status: str = "PENDING"  # PENDING | EXECUTING | DONE | FAILED | CANCELLED
    outcome: Optional[dict[str, Any]] = None
    error: Optional[str] = None
    lock: threading.Lock = field(default_factory=threading.Lock)

    def out(self) -> PendingActionOut:
        return PendingActionOut(
            id=self.id, tool=self.tool, title=self.title, impact=self.impact, fields=self.fields, warnings=self.warnings,
            expires_at=datetime.fromtimestamp(self.expires_at, tz=timezone.utc), status=self.status,
        )


class ActionStore:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._items: dict[str, PendingAction] = {}

    def _prune(self, now: float) -> None:
        # Finished actions are kept a little longer so a late retry still
        # gets the first result instead of a second execution.
        for key in [k for k, a in self._items.items() if a.expires_at + 3600 <= now]:
            self._items.pop(key, None)

    def add(self, owner: str, tool: Tool, preview) -> PendingAction:
        with self._lock:
            now = self._clock()
            self._prune(now)
            key = json.dumps(preview.args, sort_keys=True, default=str)
            for existing in self._items.values():
                if (existing.owner == owner and existing.tool == tool.name and existing.status == "PENDING"
                        and existing.expires_at > now and json.dumps(existing.args, sort_keys=True, default=str) == key):
                    return existing  # same request twice: one pending action
            action = PendingAction(
                id=secrets.token_urlsafe(12), owner=owner, tool=tool.name, title=preview.title, impact=preview.impact,
                fields=preview.fields, warnings=preview.warnings, args=preview.args, created_at=now,
                expires_at=now + max(60, settings.AI_ACTION_TTL_SECONDS),
            )
            self._items[action.id] = action
            return action

    def get(self, owner: str, action_id: str) -> PendingAction:
        with self._lock:
            self._prune(self._clock())
            action = self._items.get(action_id)
        if action is None or action.owner != owner:
            raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="Không tìm thấy thao tác chờ xác nhận")
        return action

    def list(self, owner: str) -> list[PendingAction]:
        with self._lock:
            now = self._clock()
            self._prune(now)
            return [a for a in self._items.values() if a.owner == owner and a.status == "PENDING" and a.expires_at > now]

    def now(self) -> float:
        return self._clock()

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


action_store = ActionStore()


def prepare_action(tool: Tool, args: Any, ctx: ToolContext) -> PendingActionOut:
    if tool.kind != "WRITE" or tool.prepare is None:
        raise ToolError("Công cụ này không phải thao tác ghi.", 400)
    from app.services.ai.documents.store import owner_key

    preview = tool.prepare(ctx, args)
    return action_store.add(owner_key(ctx.user), tool, preview).out()


@dataclass
class ConfirmResult:
    action: PendingAction
    already_executed: bool


def confirm_action(db: Session, user: User, action_id: str) -> ConfirmResult:
    from app.services.ai.documents.store import owner_key

    action = action_store.get(owner_key(user), action_id)
    if not action.lock.acquire(blocking=False):
        raise HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail="Thao tác đang được thực hiện, vui lòng chờ.")
    try:
        if action.status == "DONE":
            return ConfirmResult(action, already_executed=True)
        if action.status == "CANCELLED":
            raise HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail="Thao tác đã bị huỷ.")
        if action.status == "FAILED":
            raise HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail=f"Thao tác đã thất bại: {action.error}")
        if action.expires_at <= action_store.now():
            raise HTTPException(status_code=http_status.HTTP_410_GONE, detail="Thao tác đã hết hạn. Vui lòng yêu cầu lại.")
        tool = REGISTRY.get(action.tool)
        if tool is None or tool.execute is None or (user.role or "").upper() not in tool.roles:
            raise HTTPException(status_code=http_status.HTTP_403_FORBIDDEN, detail="Bạn không còn quyền thực hiện thao tác này.")
        action.status = "EXECUTING"
        try:
            outcome = tool.execute(db, user, action.args, action.id)
        except ToolError as exc:
            action.status, action.error = "FAILED", exc.detail
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
        except HTTPException as exc:
            db.rollback()
            action.status = "FAILED"
            action.error = exc.detail if isinstance(exc.detail, str) else "không thực hiện được"
            raise
        except Exception:
            db.rollback()
            action.status, action.error = "FAILED", "lỗi hệ thống"
            logger.exception("Copilot action %s failed", action.tool)
            raise HTTPException(status_code=500, detail="Không thực hiện được thao tác do lỗi hệ thống.") from None
        action.status = "DONE"
        action.outcome = {"message": outcome.message, "record": outcome.record, "link": outcome.link, "record_id": outcome.record_id}
        return ConfirmResult(action, already_executed=False)
    finally:
        action.lock.release()


def cancel_action(user: User, action_id: str) -> PendingAction:
    from app.services.ai.documents.store import owner_key

    action = action_store.get(owner_key(user), action_id)
    with action.lock:
        if action.status != "PENDING":
            raise HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail="Thao tác không còn ở trạng thái chờ xác nhận.")
        action.status = "CANCELLED"
    return action
