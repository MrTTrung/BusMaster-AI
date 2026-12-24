"""User management API (TASK 19). ADMIN only (D-14)."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.user import User
from app.schemas.user import (
    UserAdminResponse,
    UserBranchUpdate,
    UserCreate,
    UserListResponse,
    UserStatusUpdate,
    UserUpdate,
)
from app.services.user import user_service

router = APIRouter()
USER_ADMIN_ROLES = ("ADMIN",)


@router.get("", response_model=UserListResponse)
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*USER_ADMIN_ROLES)),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    search: Optional[str] = Query(None, max_length=100),
    role: Optional[str] = Query(None, max_length=20),
    is_active: Optional[bool] = None,
):
    return user_service.get_multi(
        db, skip=skip, limit=limit, search=search, role=role, is_active=is_active
    )


@router.get("/{user_id}", response_model=UserAdminResponse)
def get_user(
    user_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*USER_ADMIN_ROLES)),
):
    return user_service.to_response(db, user_service.get(db, user_id))


@router.post("", response_model=UserAdminResponse, status_code=201)
def create_user(
    user_in: UserCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*USER_ADMIN_ROLES)),
):
    return user_service.to_response(db, user_service.create(db, user_in, actor))


@router.put("/{user_id}", response_model=UserAdminResponse)
def update_user(
    user_id: UUID,
    user_in: UserUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*USER_ADMIN_ROLES)),
):
    return user_service.to_response(db, user_service.update(db, user_id, user_in, actor))


@router.patch("/{user_id}/status", response_model=UserAdminResponse)
def set_user_status(
    user_id: UUID,
    status_in: UserStatusUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*USER_ADMIN_ROLES)),
):
    return user_service.to_response(
        db, user_service.set_active(db, user_id, status_in.is_active, actor)
    )


@router.put("/{user_id}/branch", response_model=UserAdminResponse)
def set_user_branch(
    user_id: UUID,
    branch_in: UserBranchUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*USER_ADMIN_ROLES)),
):
    """SM-A2: assign a STAFF account to a branch (null clears it)."""
    return user_service.to_response(db, user_service.set_branch(db, user_id, branch_in.branch_id, actor))
