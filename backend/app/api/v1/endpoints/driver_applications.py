"""Driver membership applications (TASK 21).

Applicant routes (/driver-applications): CUSTOMER submits and cancels; the
own-list is also open to DRIVER so an approved applicant can still see the
decision. The account always comes from the token, never from the request.

Review routes (/admin/driver-applications): ADMIN only. STAFF cannot list,
approve or reject.
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.user import User
from app.schemas.driver_application import (
    DriverApplicationApprove,
    DriverApplicationCreate,
    DriverApplicationListResponse,
    DriverApplicationReject,
    DriverApplicationResponse,
)
from app.services.driver_application import driver_application_service as service

router = APIRouter()
admin_router = APIRouter()


@router.post("", response_model=DriverApplicationResponse, status_code=status.HTTP_201_CREATED)
def submit_application(
    data: DriverApplicationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("CUSTOMER")),
):
    return service.applicant_view(service.submit(db, current_user, data))


@router.get("/me", response_model=list[DriverApplicationResponse])
def my_applications(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("CUSTOMER", "DRIVER")),
):
    return [service.applicant_view(a) for a in service.list_mine(db, current_user)]


@router.post("/{application_id}/cancel", response_model=DriverApplicationResponse)
def cancel_application(
    application_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("CUSTOMER")),
):
    return service.applicant_view(service.cancel(db, current_user, application_id))


@admin_router.get("", response_model=DriverApplicationListResponse)
def list_applications(
    status_filter: Optional[str] = Query(None, alias="status", max_length=20),
    search: Optional[str] = Query(None, max_length=100),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN")),
):
    return service.list_all(db, status=status_filter, search=search, skip=skip, limit=limit)


@admin_router.get("/{application_id}", response_model=DriverApplicationResponse)
def get_application(
    application_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN")),
):
    return service.admin_view(db, service.get(db, application_id))


@admin_router.post("/{application_id}/approve", response_model=DriverApplicationResponse)
def approve_application(
    application_id: UUID,
    data: DriverApplicationApprove,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN")),
):
    return service.admin_view(db, service.approve(db, actor, application_id, data))


@admin_router.post("/{application_id}/reject", response_model=DriverApplicationResponse)
def reject_application(
    application_id: UUID,
    data: DriverApplicationReject,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN")),
):
    return service.admin_view(db, service.reject(db, actor, application_id, data))
