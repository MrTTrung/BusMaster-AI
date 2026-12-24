"""Current organization and branches (enterprise Q-01).

View: ADMIN, STAFF. Change: ADMIN. Always the caller's own organization; the
organization id is never taken from the request.
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.api.deps.tenant import get_public_db
from app.core.tenancy import current_organization
from app.services import demo
from app.models.user import User
from app.schemas.organization import (
    BranchCreate,
    BranchListResponse,
    BranchResponse,
    BranchUpdate,
    OrganizationResponse,
    OrganizationUpdate,
)
from app.services.organization import organization_service

router = APIRouter()

VIEW_ROLES = ("ADMIN", "STAFF")
MANAGE_ROLES = ("ADMIN",)


@router.get("/site")
def read_site(db: Session = Depends(get_public_db)) -> dict:
    """Public site facts for the client (SM-K): only whether its data is demo data."""
    return {"is_demo": demo.is_demo(db, current_organization(db))}


@router.get("/organizations/current", response_model=OrganizationResponse)
def read_current_organization(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*VIEW_ROLES)),
):
    return organization_service.current(db)


@router.patch("/organizations/current", response_model=OrganizationResponse)
def update_current_organization(
    data: OrganizationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    return organization_service.update_current(db, data, current_user)


@router.get("/branches", response_model=BranchListResponse)
@router.get("/branches/", response_model=BranchListResponse, include_in_schema=False)
def list_branches(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*VIEW_ROLES)),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    search: Optional[str] = Query(None, max_length=100),
    is_active: Optional[bool] = Query(None),
):
    return organization_service.list_branches(db, skip=skip, limit=limit, search=search, is_active=is_active)


@router.post("/branches", response_model=BranchResponse, status_code=201)
@router.post("/branches/", response_model=BranchResponse, status_code=201, include_in_schema=False)
def create_branch(
    data: BranchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    return organization_service.create_branch(db, data, current_user)


@router.get("/branches/{branch_id}", response_model=BranchResponse)
def read_branch(
    branch_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*VIEW_ROLES)),
):
    return organization_service.get_branch(db, branch_id)


@router.patch("/branches/{branch_id}", response_model=BranchResponse)
def update_branch(
    branch_id: UUID,
    data: BranchUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    return organization_service.update_branch(db, branch_id, data, current_user)
