"""Helpers shared by the Shared Ride services."""

from __future__ import annotations

import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.organization import Branch


_simulated: ContextVar[datetime | None] = ContextVar("simulated_clock", default=None)


def now() -> datetime:
    return _simulated.get() or datetime.now(timezone.utc)


@contextmanager
def simulated_clock(at: datetime):
    """Only for app/cli/demo_activity.py: demo trips take the time of their step. No request can reach it."""
    token = _simulated.set(at)
    try:
        yield
    finally:
        _simulated.reset(token)


def not_found(what: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} not found")


def conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def unprocessable(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail)


def fail(db: Session, exc: HTTPException) -> HTTPException:
    """Roll back, then return the error to raise (keeps call sites one line)."""
    db.rollback()
    return exc


def active_branch(db: Session, branch_id: uuid.UUID) -> Branch:
    """An active branch of the caller's company (tenancy filters the query)."""
    branch = db.query(Branch).filter(Branch.id == branch_id).first()
    if branch is None:
        raise fail(db, not_found("Branch"))
    if not branch.is_active:
        raise fail(db, conflict("The branch is inactive"))
    return branch


def commit(db: Session, duplicate_detail: str = "Duplicate value") -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict(duplicate_detail) from exc
