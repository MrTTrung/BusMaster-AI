from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.refund import Refund
from app.models.user import User
from app.schemas.refund import (
    RefundCreate,
    RefundListResponse,
    RefundResponse,
    RefundStatusUpdate,
)
from app.services.refund import refund_service

router = APIRouter()

FINANCE_ROLES = ("ADMIN", "STAFF")
# TASK 18.2 (owner decision Q1): STAFF may list, view and create refund
# requests; only ADMIN may approve, reject or mark them succeeded/failed.
REFUND_PROCESS_ROLES = ("ADMIN",)


def _refund_response(refund: Refund) -> RefundResponse:
    return RefundResponse(
        id=refund.id,
        payment_id=refund.payment_id,
        booking_id=refund.payment.booking_id,
        amount=refund.amount,
        status=refund.status,
        created_at=refund.created_at,
        updated_at=refund.updated_at,
    )


@router.get("", response_model=RefundListResponse)
@router.get(
    "/", response_model=RefundListResponse, include_in_schema=False
)
def get_refunds(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*FINANCE_ROLES)),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    payment_id: Optional[UUID] = Query(None),
    booking_id: Optional[UUID] = Query(None),
    status: Optional[str] = Query(None, max_length=20),
):
    result = refund_service.get_multi(
        db,
        current_user,
        skip=skip,
        limit=limit,
        payment_id=payment_id,
        booking_id=booking_id,
        status=status,
    )
    return RefundListResponse(
        items=[
            _refund_response(refund) for refund in result["items"]
        ],
        total=result["total"],
        skip=result["skip"],
        limit=result["limit"],
    )


@router.get("/{refund_id}", response_model=RefundResponse)
def get_refund(
    refund_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*FINANCE_ROLES)),
):
    refund = refund_service.get(db, refund_id, current_user)
    return _refund_response(refund)


@router.post("", response_model=RefundResponse, status_code=201)
@router.post(
    "/",
    response_model=RefundResponse,
    status_code=201,
    include_in_schema=False,
)
def create_refund(
    refund_in: RefundCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*FINANCE_ROLES)),
):
    refund = refund_service.create(db, refund_in, current_user)
    return _refund_response(refund)


@router.patch("/{refund_id}/status", response_model=RefundResponse)
def update_refund_status(
    refund_id: UUID,
    status_update: RefundStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*REFUND_PROCESS_ROLES)),
):
    refund = refund_service.update_status(
        db, refund_id, status_update.status, current_user
    )
    return _refund_response(refund)
