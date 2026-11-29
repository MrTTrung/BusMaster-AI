from decimal import Decimal
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.payment import Payment
from app.models.user import User
from app.repositories.refund import ZERO
from app.schemas.payment import (
    PaymentCreate,
    PaymentListResponse,
    PaymentResponse,
    PaymentStatusUpdate,
)
from app.services.payment import payment_service

router = APIRouter()

FINANCE_ROLES = ("ADMIN", "STAFF")


def _payment_response(
    payment: Payment, totals: Optional[dict[str, Decimal]] = None
) -> PaymentResponse:
    totals = totals or {}
    succeeded = totals.get("succeeded", ZERO)
    committed = totals.get("committed", ZERO)
    remaining = payment.amount - committed
    if remaining < ZERO:
        remaining = ZERO
    return PaymentResponse(
        id=payment.id,
        booking_id=payment.booking_id,
        amount=payment.amount,
        payment_method=payment.payment_method,
        payment_type=payment.payment_type,
        payment_date=payment.payment_date,
        status=payment.status,
        refunded_amount=succeeded,
        committed_refund_amount=committed,
        remaining_refundable_amount=remaining,
        created_at=payment.created_at,
        updated_at=payment.updated_at,
    )


@router.get("", response_model=PaymentListResponse)
@router.get(
    "/", response_model=PaymentListResponse, include_in_schema=False
)
def get_payments(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*FINANCE_ROLES)),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    search: Optional[str] = Query(None, max_length=100),
    booking_id: Optional[UUID] = Query(None),
    status: Optional[str] = Query(None, max_length=30),
):
    result = payment_service.get_multi(
        db,
        current_user,
        skip=skip,
        limit=limit,
        search=search,
        booking_id=booking_id,
        status=status,
    )
    totals = result["totals"]
    return PaymentListResponse(
        items=[
            _payment_response(payment, totals.get(payment.id))
            for payment in result["items"]
        ],
        total=result["total"],
        skip=result["skip"],
        limit=result["limit"],
    )


@router.get("/{payment_id}", response_model=PaymentResponse)
def get_payment(
    payment_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*FINANCE_ROLES)),
):
    payment = payment_service.get(db, payment_id, current_user)
    return _payment_response(
        payment, payment_service.refund_totals(db, payment)
    )


@router.post("", response_model=PaymentResponse, status_code=201)
@router.post(
    "/",
    response_model=PaymentResponse,
    status_code=201,
    include_in_schema=False,
)
def create_payment(
    payment_in: PaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*FINANCE_ROLES)),
):
    payment = payment_service.create(db, payment_in, current_user)
    return _payment_response(payment)


@router.patch("/{payment_id}/status", response_model=PaymentResponse)
def update_payment_status(
    payment_id: UUID,
    status_update: PaymentStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*FINANCE_ROLES)),
):
    payment = payment_service.update_status(
        db, payment_id, status_update.status, current_user
    )
    return _payment_response(
        payment, payment_service.refund_totals(db, payment)
    )
