from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.booking import Booking
from app.models.user import User
from app.schemas.booking import (
    BookingCreate,
    BookingListResponse,
    BookingResponse,
    BookingStatusUpdate,
    BookingUpdate,
)
from app.schemas.booking_analytics import AnalyticsPeriod, BookingAnalyticsResponse, DateBasis
from app.services.booking import booking_service
from app.services.booking_analytics import booking_analytics

router = APIRouter()

VIEW_ROLES = ("ADMIN", "STAFF", "CUSTOMER")
CREATE_ROLES = ("ADMIN", "STAFF", "CUSTOMER")
MANAGE_ROLES = ("ADMIN", "STAFF")


def _booking_response(booking: Booking) -> BookingResponse:
    customer = booking.customer
    return BookingResponse(
        id=booking.id,
        customer_id=booking.customer_id,
        customer_name=customer.full_name if customer else None,
        customer_phone=customer.phone if customer else None,
        customer_email=customer.email if customer else None,
        pickup_address=booking.pickup_address,
        destination=booking.destination,
        departure_time=booking.departure_time,
        return_time=booking.return_time,
        passenger_count=booking.passenger_count,
        requested_seat_capacity=booking.requested_seat_capacity,
        quoted_price=booking.quoted_price,
        confirmed_price=booking.confirmed_price,
        status=booking.status,
        notes=booking.notes,
        created_at=booking.created_at,
        updated_at=booking.updated_at,
    )


@router.get("", response_model=BookingListResponse)
@router.get("/", response_model=BookingListResponse, include_in_schema=False)
def get_bookings(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VIEW_ROLES)),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    search: Optional[str] = Query(None, max_length=100),
    status: Optional[str] = Query(None, max_length=20),
):
    result = booking_service.get_multi(
        db,
        current_user,
        skip=skip,
        limit=limit,
        search=search,
        status=status,
    )
    return BookingListResponse(
        items=[_booking_response(booking) for booking in result["items"]],
        total=result["total"],
        skip=result["skip"],
        limit=result["limit"],
    )


# Declared before "/{booking_id}" so the literal path is matched first.
@router.get("/analytics", response_model=BookingAnalyticsResponse)
def get_booking_analytics(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*MANAGE_ROLES)),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    basis: DateBasis = Query("created"),
):
    """Aggregated booking analytics for ADMIN/STAFF (TASK 20). Read-only."""
    try:
        period = AnalyticsPeriod(date_from=date_from, date_to=date_to, basis=basis)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422, detail=[{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]
        ) from exc
    return booking_analytics(db, period)


@router.get("/{booking_id}", response_model=BookingResponse)
def get_booking(
    booking_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VIEW_ROLES)),
):
    booking = booking_service.get(db, booking_id, current_user)
    return _booking_response(booking)


@router.post("", response_model=BookingResponse, status_code=201)
@router.post(
    "/", response_model=BookingResponse, status_code=201, include_in_schema=False
)
def create_booking(
    booking_in: BookingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*CREATE_ROLES)),
):
    booking = booking_service.create(db, booking_in, current_user)
    return _booking_response(booking)


@router.put("/{booking_id}", response_model=BookingResponse)
def update_booking(
    booking_id: UUID,
    booking_in: BookingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    booking = booking_service.update(
        db, booking_id, booking_in, current_user
    )
    return _booking_response(booking)


@router.patch("/{booking_id}/status", response_model=BookingResponse)
def update_booking_status(
    booking_id: UUID,
    status_update: BookingStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    booking = booking_service.update_status(
        db, booking_id, status_update.status, current_user
    )
    return _booking_response(booking)
