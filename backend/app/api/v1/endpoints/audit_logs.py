"""Read-only audit trail (TASK 19, D-16). ADMIN only; no write or delete API."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.audit_log import AuditLogListResponse, AuditLogResponse

router = APIRouter()


@router.get("", response_model=AuditLogListResponse)
def list_audit_logs(
    action: Optional[str] = Query(None, max_length=64),
    target_type: Optional[str] = Query(None, max_length=40),
    target_id: Optional[str] = Query(None, max_length=64),
    actor_user_id: Optional[UUID] = None,
    occurred_from: Optional[datetime] = None,
    occurred_to: Optional[datetime] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN")),
):
    if occurred_from and occurred_to and occurred_from > occurred_to:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="occurred_from must not be after occurred_to",
        )
    filters = []
    if action:
        filters.append(AuditLog.action == action)
    if target_type:
        filters.append(AuditLog.target_type == target_type)
    if target_id:
        filters.append(AuditLog.target_id == target_id)
    if actor_user_id:
        filters.append(AuditLog.actor_user_id == actor_user_id)
    if occurred_from:
        filters.append(AuditLog.occurred_at >= occurred_from)
    if occurred_to:
        filters.append(AuditLog.occurred_at <= occurred_to)

    total = db.scalar(select(func.count()).select_from(AuditLog).where(*filters))
    rows = db.execute(
        select(AuditLog, User.full_name)
        .outerjoin(User, User.id == AuditLog.actor_user_id)
        .where(*filters)
        .order_by(AuditLog.occurred_at.desc(), AuditLog.id.desc())
        .offset(skip)
        .limit(limit)
    ).all()
    items = [
        AuditLogResponse.model_validate(log).model_copy(update={"actor_name": name})
        for log, name in rows
    ]
    return AuditLogListResponse(items=items, total=total or 0, skip=skip, limit=limit)
