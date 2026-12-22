"""Audit trail writer (TASK 19, D-16 approved principle).

Services call ``stage(...)`` before their write is committed. A session
``before_commit`` hook flushes (so new rows have ids), then adds one
``audit_logs`` row per staged event, all inside the same transaction: the
business change and its audit record are committed together or not at all.
A rollback discards staged events.

Snapshots exclude passwords and secrets; only the fields named by the caller
are recorded. Retention and archival are OPEN (D-16): nothing is deleted.

The audit table is created by migration b9e3f1a7c5d2. ``configure_audit`` runs
at startup: if the table is missing, production refuses to start, while
development and test log a warning and keep audit writing switched off until
``alembic upgrade head`` has been run, so a not-yet-migrated dev database
keeps working.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Callable, Iterable, Optional, Union
from uuid import UUID

from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog

logger = logging.getLogger("app.audit")

_PENDING = "audit_pending"
_NEW = "audit_new_objects"
_FORBIDDEN_KEYS = {"password", "password_hash", "access_token", "token", "secret"}

_state = {"enabled": False}


def is_enabled() -> bool:
    return _state["enabled"]


def set_enabled(value: bool) -> None:
    _state["enabled"] = bool(value)


def configure_audit(engine: Engine, app_env: str) -> bool:
    """Enable auditing when the table exists. Returns the resulting state."""
    with engine.connect() as connection:
        exists = connection.execute(text("SELECT to_regclass('public.audit_logs')")).scalar()
    if exists:
        set_enabled(True)
        return True
    if app_env.strip().lower() == "production":
        raise RuntimeError(
            "audit_logs table is missing: run 'alembic upgrade head' before starting"
        )
    logger.warning(
        "audit_logs table is missing; audit logging is disabled until "
        "'alembic upgrade head' is run"
    )
    set_enabled(False)
    return False


def _jsonable(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (UUID,)):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {
            str(k): _jsonable(v) for k, v in value.items() if str(k).lower() not in _FORBIDDEN_KEYS
        }
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(v) for v in value]
    return str(value)


def snapshot(obj: Any, fields: Iterable[str]) -> dict[str, Any]:
    """Selected attributes of an ORM object, JSON-safe, secrets excluded."""
    if obj is None:
        return {}
    return {
        name: _jsonable(getattr(obj, name, None))
        for name in fields
        if name.lower() not in _FORBIDDEN_KEYS
    }


Payload = Union[None, dict[str, Any], Callable[[Any], dict[str, Any]]]


@dataclass
class _Entry:
    actor_id: Optional[UUID]
    actor_role: Optional[str]
    action: str
    target: Any = None
    target_type: Optional[str] = None
    target_id: Optional[str] = None
    new_of: Optional[type] = None
    before: Payload = None
    after: Payload = None
    extra: dict[str, Any] = field(default_factory=dict)


def stage(
    db: Session,
    actor: Any,
    action: str,
    *,
    target: Any = None,
    target_type: Optional[str] = None,
    target_id: Any = None,
    new_of: Optional[type] = None,
    before: Payload = None,
    after: Payload = None,
    **extra: Any,
) -> None:
    """Record an event to be written with the next commit of ``db``.

    ``target`` is an ORM object (its id is read at commit time). For a row the
    repository creates itself, pass ``new_of=<Model>``: the single new
    instance of that model flushed in this transaction becomes the target.
    ``before``/``after`` may be dicts or callables taking the target object.
    """
    if not is_enabled():
        return
    db.info.setdefault(_PENDING, []).append(
        _Entry(
            actor_id=getattr(actor, "id", None),
            actor_role=getattr(actor, "role", None),
            action=action,
            target=target,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            new_of=new_of,
            before=before,
            after=after,
            extra=extra,
        )
    )


def _resolve(payload: Payload, obj: Any) -> Optional[dict[str, Any]]:
    if payload is None:
        return None
    value = payload(obj) if callable(payload) else payload
    return _jsonable(value) if value is not None else None


@event.listens_for(Session, "after_flush")
def _collect_new(session: Session, flush_context) -> None:
    if session.info.get(_PENDING):
        session.info.setdefault(_NEW, []).extend(session.new)


@event.listens_for(Session, "before_commit")
def _write_pending(session: Session) -> None:
    pending = session.info.get(_PENDING)
    if not pending:
        return
    session.flush()
    session.info.pop(_PENDING, None)
    new_objects = session.info.pop(_NEW, [])
    for entry in pending:
        obj = entry.target
        if obj is None and entry.new_of is not None:
            matches = [o for o in new_objects if isinstance(o, entry.new_of)]
            obj = matches[0] if len(matches) == 1 else None
        target_type = entry.target_type or (
            getattr(obj, "__tablename__", None) if obj is not None else None
        )
        target_id = entry.target_id or (
            str(getattr(obj, "id")) if obj is not None and getattr(obj, "id", None) else None
        )
        changes: dict[str, Any] = {}
        before = _resolve(entry.before, obj)
        after = _resolve(entry.after, obj)
        if before is not None:
            changes["before"] = before
        if after is not None:
            changes["after"] = after
        if entry.extra:
            changes.update(_jsonable(entry.extra))
        session.add(
            AuditLog(
                actor_user_id=entry.actor_id,
                actor_role=entry.actor_role,
                action=entry.action,
                target_type=target_type,
                target_id=target_id,
                changes=changes or None,
            )
        )


@event.listens_for(Session, "after_soft_rollback")
def _discard_pending(session: Session, previous_transaction) -> None:
    session.info.pop(_PENDING, None)
    session.info.pop(_NEW, None)
