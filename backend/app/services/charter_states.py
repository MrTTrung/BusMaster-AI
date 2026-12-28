"""Charter booking state machine (D-10, approved by the owner on 2026-12-28).

This module is the only place that knows the Charter statuses, who may move a
booking and under which conditions. The API service applies it; the frontend
asks ``GET /bookings/{id}/transitions`` and shows what comes back.

    PENDING   -> QUOTED | CONFIRMED | REJECTED | CANCELLED
    QUOTED    -> CONFIRMED | REJECTED | CANCELLED
    CONFIRMED -> COMPLETED | CANCELLED (ADMIN only)
    COMPLETED, REJECTED, CANCELLED are final.

ASSIGNED and IN_TRIP are not booking statuses: ``operational_statuses``
derives them from the booking's trips. No status is inferred from the
departure time, and no refund is ever created here. No AI code path calls
this module's write side.

Shared Ride and Guest Booking have their own statuses (models/mobility.py)
and do not use this module.

Lock order for every writer: vehicle/driver advisory locks, booking row, trip
row, schedule rows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Iterable, Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.payment import Payment
from app.models.refund import Refund
from app.models.schedule import Schedule
from app.models.trip import Trip
from app.models.user import User

PENDING = "PENDING"
QUOTED = "QUOTED"
CONFIRMED = "CONFIRMED"
COMPLETED = "COMPLETED"
REJECTED = "REJECTED"
CANCELLED = "CANCELLED"

BOOKING_STATUSES: tuple[str, ...] = (PENDING, QUOTED, CONFIRMED, COMPLETED, REJECTED, CANCELLED)
FINAL_STATUSES = frozenset({COMPLETED, REJECTED, CANCELLED})
# The booking will not run: excluded from price totals, "needs a trip" lists
# and duplicate checks.
NOT_PROCEEDING = (REJECTED, CANCELLED)
REASON_REQUIRED = frozenset({REJECTED, CANCELLED})

TRANSITIONS: dict[str, tuple[str, ...]] = {
    PENDING: (QUOTED, CONFIRMED, REJECTED, CANCELLED),
    QUOTED: (CONFIRMED, REJECTED, CANCELLED),
    CONFIRMED: (COMPLETED, CANCELLED),
    COMPLETED: (),
    REJECTED: (),
    CANCELLED: (),
}
_MANAGERS = frozenset({"ADMIN", "STAFF"})
_ADMIN_ONLY = frozenset({(CONFIRMED, CANCELLED)})

# English details; Vietnamese texts and codes are in app/core/errors.py.
QUOTE_PRICE_REQUIRED = "A quoted price is required before QUOTED"
CONFIRMED_PRICE_REQUIRED = "A confirmed price is required before CONFIRMED"
AGREEMENT_REQUIRED = "Record that the customer agreed before CONFIRMED"
REASON_MISSING = "A reason is required to reject or cancel"
ADMIN_CANCEL_ONLY = "Only ADMIN can cancel a CONFIRMED booking"
LIVE_TRIPS = "The booking still has trips: cancel them first"
LIVE_SCHEDULES = "The booking still has active schedules: cancel them first"
TRIP_EVIDENCE = "Completing needs a finished trip with its actual start and end times"
TRIPS_UNFINISHED = "Every trip of the booking must be completed first"
CLOSED_FOR_TRIPS = "A closed booking cannot take a new trip"
CLOSED_FOR_SCHEDULES = "A cancelled booking or trip cannot hold a schedule"
PRICE_LOCKED = "The price behind the current status cannot be removed"


def canonical(value: Optional[str]) -> str:
    return (value or "").strip().upper()


def conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail=detail)


def unprocessable(detail: str) -> HTTPException:
    return HTTPException(status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail)


def lock_booking(db: Session, booking_id: UUID) -> Optional[Booking]:
    """Latest committed row, locked until commit. FOR NO KEY UPDATE, so plain
    foreign-key checks of unrelated writers are not blocked."""
    return (
        db.query(Booking).filter(Booking.id == booking_id)
        .populate_existing().with_for_update(key_share=True).first()
    )


@dataclass
class Facts:
    """What the database says about the work and money behind a booking."""

    live_trips: list[Trip] = field(default_factory=list)
    live_schedules: int = 0
    collected: Decimal = Decimal("0")

    @property
    def assignment_blocker(self) -> Optional[str]:
        if self.live_trips:
            return LIVE_TRIPS
        return LIVE_SCHEDULES if self.live_schedules else None

    def completion_blocker(self, now: datetime) -> Optional[str]:
        if any(canonical(t.status) != COMPLETED for t in self.live_trips):
            return TRIPS_UNFINISHED
        proven = self.live_trips and all(
            t.actual_start is not None and t.actual_end is not None and t.actual_end <= now
            for t in self.live_trips
        )
        return None if proven else TRIP_EVIDENCE


def load_facts(db: Session, booking_id: UUID) -> Facts:
    trips = db.query(Trip).filter(Trip.booking_id == booking_id, func.upper(Trip.status) != CANCELLED).all()
    schedules = (
        db.query(func.count(Schedule.id))
        .filter(Schedule.booking_id == booking_id, func.upper(Schedule.status) != CANCELLED).scalar()
    )
    paid = db.query(func.coalesce(func.sum(Payment.amount), 0)).filter(Payment.booking_id == booking_id).scalar()
    refunded = (
        db.query(func.coalesce(func.sum(Refund.amount), 0)).join(Payment, Payment.id == Refund.payment_id)
        .filter(Payment.booking_id == booking_id, Refund.status == "SUCCEEDED").scalar()
    )
    return Facts(live_trips=trips, live_schedules=int(schedules or 0), collected=Decimal(paid) - Decimal(refunded))


def payment_warnings(target: str, facts: Facts) -> list[str]:
    """Money recorded on a booking that will not run. A warning, never a refund."""
    if target not in NOT_PROCEEDING or facts.collected <= 0:
        return []
    amount = f"{facts.collected:,.0f}".replace(",", ".")
    return [
        f"Đơn đang có {amount} đ đã ghi nhận thanh toán và chưa hoàn. Hệ thống không tự hoàn tiền: "
        "nếu cần hoàn, hãy tạo yêu cầu hoàn tiền thủ công ở mục Thanh toán."
    ]


def permitted_targets(current: str, role: str) -> tuple[str, ...]:
    """Next statuses this role may choose. Unknown stored values have none."""
    source = canonical(current)
    if role not in _MANAGERS:
        return ()
    return tuple(t for t in TRANSITIONS.get(source, ()) if role == "ADMIN" or (source, t) not in _ADMIN_ONLY)


def data_blocker(target: str, facts: Facts, now: Optional[datetime] = None) -> Optional[str]:
    """A condition the operator cannot satisfy inside the status dialog."""
    if target in NOT_PROCEEDING:
        return facts.assignment_blocker
    if target == COMPLETED:
        return facts.completion_blocker(now or datetime.now(timezone.utc))
    return None


def ensure_transition(
    *, current: str, target: str, user: User, facts: Facts,
    quoted_price: Optional[Decimal], confirmed_price: Optional[Decimal],
    customer_agreed: bool, reason: Optional[str],
) -> None:
    """Raise unless ``user`` may move a booking from ``current`` to ``target`` now."""
    source = canonical(current)
    if target not in TRANSITIONS.get(source, ()):
        raise conflict(f"A {source or 'UNKNOWN'} booking cannot change to {target}")
    if target not in permitted_targets(source, user.role):
        raise HTTPException(status_code=http_status.HTTP_403_FORBIDDEN, detail=ADMIN_CANCEL_ONLY)
    if target in REASON_REQUIRED and not reason:
        raise unprocessable(REASON_MISSING)
    if target == QUOTED and quoted_price is None:
        raise unprocessable(QUOTE_PRICE_REQUIRED)
    if target == CONFIRMED:
        if confirmed_price is None:
            raise unprocessable(CONFIRMED_PRICE_REQUIRED)
        if not customer_agreed:
            raise unprocessable(AGREEMENT_REQUIRED)
    blocker = data_blocker(target, facts)
    if blocker:
        raise conflict(blocker)


def ensure_price_kept(booking: Booking, changes: dict) -> None:
    """An ordinary edit must not remove the price a status relies on."""
    source = canonical(booking.status)
    if (
        source == QUOTED and "quoted_price" in changes and changes["quoted_price"] is None
    ) or (
        source in (CONFIRMED, COMPLETED) and "confirmed_price" in changes and changes["confirmed_price"] is None
    ):
        raise conflict(PRICE_LOCKED)


def ensure_accepts_trip(booking: Optional[Booking]) -> None:
    if booking is not None and canonical(booking.status) in FINAL_STATUSES:
        raise conflict(CLOSED_FOR_TRIPS)


def ensure_accepts_schedule(db: Session, booking_id: Optional[UUID], trip_id: Optional[UUID]) -> None:
    """A schedule may not take a vehicle and driver for work that was called off."""
    booking_ids = {booking_id} if booking_id else set()
    if trip_id:
        trip = db.query(Trip.booking_id, Trip.status).filter(Trip.id == trip_id).first()
        if trip is not None:
            booking_ids.add(trip.booking_id)
    for bid in sorted(booking_ids):
        booking = lock_booking(db, bid)
        if booking is not None and canonical(booking.status) in NOT_PROCEEDING:
            raise conflict(CLOSED_FOR_SCHEDULES)
    if trip_id:  # read after the booking lock: a trip is cancelled under it
        trip_status = db.query(Trip.status).filter(Trip.id == trip_id).scalar()
        if canonical(trip_status) == CANCELLED:
            raise conflict(CLOSED_FOR_SCHEDULES)


def operational_statuses(db: Session, bookings: Iterable[Booking]) -> dict[UUID, str]:
    """ASSIGNED / IN_TRIP, derived from unfinished trips. Never stored."""
    ids = [b.id for b in bookings if canonical(b.status) not in FINAL_STATUSES]
    if not ids:
        return {}
    result: dict[UUID, str] = {}
    rows = db.query(Trip.booking_id, func.upper(Trip.status)).filter(
        Trip.booking_id.in_(ids), func.upper(Trip.status).notin_((CANCELLED, COMPLETED)))
    for booking_id, trip_status in rows:
        if trip_status in ("STARTED", "ARRIVED_PICKUP"):
            result[booking_id] = "IN_TRIP"
        else:
            result.setdefault(booking_id, "ASSIGNED")
    return result
