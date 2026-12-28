"""Segment bookings (SM-B5), cancellation (SM-B6), boarding (SM-B7).

Booking:
- CUSTOMER books for itself (its customer profile); ADMIN/STAFF (trip's
  branch) book for a customer of the company. A visitor without an account
  books through guest.py.
- The trip row is locked (SELECT ... FOR UPDATE): concurrent bookings of one
  trip run one after the other; the seat primary key is the second guard.
- Trip OPEN, or IN_PROGRESS while the pickup stop has not been left.
- Pickup and drop-off are stops of the trip, in order, allowed for pickup /
  drop-off, and still APPROVED.
- Price: the ADMIN-entered fare for that pair, copied onto the booking. No
  fare -> 409 FARE_NOT_CONFIGURED (SM-Q1); never 0, never computed.
- Seats: the lowest seat numbers free on every segment of the ride (SM-Q6).

Cancellation (SM-Q2 / D-11 open): staff cancel a BOOKED booking with a reason;
a customer only if its company set ride_customer_cancel_cutoff_minutes and
the trip departs later than that. Seats are released; no refund is created.

Boarding: the assigned driver, trip IN_PROGRESS: BOOKED -> BOARDED -> COMPLETED,
or BOOKED -> NO_SHOW (seats released for the rest of the ride).
"""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Optional

from fastapi import HTTPException, status as http_status
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.core.branch_scope import apply_branch_filter, require_branch
from app.models.customer import Customer
from app.models.mobility import RideBooking, RideTrip, RideTripStop, RouteFare
from app.models.organization import Organization
from app.models.user import User
from app.schemas.mobility import RideBookingCreate
from app.services import audit, demo
from app.services.mobility import inventory
from app.services.mobility.common import commit, conflict, fail, not_found, now, unprocessable
from app.services.mobility.trips import approved_stop_ids, driver_trip, get_trip, load_trip

FARE_NOT_CONFIGURED = "FARE_NOT_CONFIGURED: no fare is set for this pickup and drop-off"
BOOKING_FIELDS = ("ride_trip_id", "customer_id", "pickup_order", "dropoff_order", "seats",
                  "fare_per_seat", "total_amount", "status")
STAFF_ROLES = ("ADMIN", "STAFF")


def _forbidden(detail: str = "Insufficient permissions") -> HTTPException:
    return HTTPException(status_code=http_status.HTTP_403_FORBIDDEN, detail=detail)


def own_customer(db: Session, user: User) -> Customer:
    customer = db.query(Customer).filter(Customer.user_id == user.id).first()
    if customer is None:
        raise fail(db, conflict("This account has no customer profile"))
    return customer


def _booking_query(db: Session):
    return db.query(RideBooking).options(
        selectinload(RideBooking.trip).selectinload(RideTrip.stops).selectinload(RideTripStop.stop))


def create_booking(db: Session, user: User, data: RideBookingCreate) -> RideBooking:
    if user.role == "CUSTOMER":
        customer = own_customer(db, user)
        if data.customer_id is not None and data.customer_id != customer.id:
            raise fail(db, _forbidden("A customer books only for itself"))
    elif user.role in STAFF_ROLES:
        if data.customer_id is None:
            raise fail(db, unprocessable("customer_id is required"))
        customer = db.get(Customer, data.customer_id)
        if customer is None:
            raise fail(db, not_found("Customer"))
    else:
        raise fail(db, _forbidden())

    trip = load_trip(db, data.ride_trip_id, lock=True)
    if user.role in STAFF_ROLES:
        require_branch(user, trip.branch_id, not_found="Trip not found")
    booking = place(db, trip, customer, data, booked_by=user)
    commit(db, "The seat was just taken: please try again")
    return get_booking_row(db, booking.id)


def place(db: Session, trip: RideTrip, customer: Customer, data, *, booked_by: Optional[User],
          **audit_extra) -> RideBooking:
    """Check the trip and take the seats; ``trip`` is already locked and the caller commits.

    The only way to make a booking: accounts (create_booking) and guests (guest.create).
    """
    if demo.is_demo(db, trip.organization_id):
        raise fail(db, conflict(demo.DEMO_REFUSAL))
    if trip.status not in ("OPEN", "IN_PROGRESS"):
        raise fail(db, conflict("The trip is not open for booking"))
    by_stop = {s.stop_id: s for s in trip.stops}
    pickup, dropoff = by_stop.get(data.pickup_stop_id), by_stop.get(data.dropoff_stop_id)
    if pickup is None or dropoff is None:
        raise fail(db, unprocessable("Pickup and drop-off must be stops of this trip"))
    if pickup.stop_order >= dropoff.stop_order:
        raise fail(db, unprocessable("The drop-off stop must come after the pickup stop"))
    if not pickup.allow_pickup or not dropoff.allow_dropoff:
        raise fail(db, unprocessable("Pickup or drop-off is not allowed at the chosen stop"))
    if pickup.departed_at is not None:
        raise fail(db, conflict("The vehicle has already left the pickup stop"))
    if approved_stop_ids(db, (pickup.stop_id, dropoff.stop_id)) != {pickup.stop_id, dropoff.stop_id}:
        raise fail(db, conflict("The chosen stop is no longer approved"))
    fare = db.query(RouteFare).filter(
        RouteFare.route_id == trip.route_id, RouteFare.from_stop_id == pickup.stop_id,
        RouteFare.to_stop_id == dropoff.stop_id, RouteFare.is_active.is_(True)).first()
    if fare is None:
        raise fail(db, conflict(FARE_NOT_CONFIGURED))
    free = inventory.free_seats(db, trip.id, trip.seat_capacity, pickup.stop_order, dropoff.stop_order)
    if len(free) < data.seats:
        raise fail(db, conflict(f"Not enough seats on this part of the trip: {len(free)} left"))

    booking = RideBooking(
        id=uuid.uuid4(), branch_id=trip.branch_id, ride_trip_id=trip.id, customer_id=customer.id,
        pickup_order=pickup.stop_order, dropoff_order=dropoff.stop_order, seats=data.seats,
        fare_per_seat=fare.amount_per_seat, total_amount=fare.amount_per_seat * data.seats,
        status="BOOKED", booked_by=booked_by.id if booked_by else None)
    db.add(booking)
    db.flush()
    inventory.hold(db, trip.id, booking.id, free[:data.seats], pickup.stop_order, dropoff.stop_order)
    audit.stage(db, booked_by, "ride_booking.create", target=booking,
                after=lambda b: audit.snapshot(b, BOOKING_FIELDS), **audit_extra)
    return booking


def get_booking_row(db: Session, booking_id: uuid.UUID) -> RideBooking:
    booking = _booking_query(db).filter(RideBooking.id == booking_id).first()
    if booking is None:
        raise fail(db, not_found("Booking"))
    return booking


def get_booking(db: Session, user: User, booking_id: uuid.UUID) -> RideBooking:
    booking = get_booking_row(db, booking_id)
    if user.role == "CUSTOMER":
        if booking.customer_id != own_customer(db, user).id:
            raise fail(db, not_found("Booking"))
    elif user.role in STAFF_ROLES:
        require_branch(user, booking.branch_id, not_found="Booking not found")
    else:
        raise fail(db, not_found("Booking"))
    return booking


def list_bookings(db: Session, user: User, *, trip_id: Optional[uuid.UUID], status: Optional[str],
                  skip: int, limit: int) -> dict:
    query = db.query(RideBooking)
    if user.role == "CUSTOMER":
        query = query.filter(RideBooking.customer_id == own_customer(db, user).id)
    else:
        query = apply_branch_filter(query, RideBooking.branch_id, user)
    if trip_id:
        query = query.filter(RideBooking.ride_trip_id == trip_id)
    if status:
        query = query.filter(RideBooking.status == status.upper())
    total = query.count()
    ids = [r[0] for r in query.with_entities(RideBooking.id).order_by(RideBooking.created_at.desc())
           .offset(skip).limit(limit).all()]
    items = (_booking_query(db).filter(RideBooking.id.in_(ids)).order_by(RideBooking.created_at.desc()).all()
             if ids else [])
    return {"items": items, "total": total, "skip": skip, "limit": limit}


def _lock_booking(db: Session, booking_id: uuid.UUID) -> RideBooking:
    """Lock the trip first, then the booking (same order as create_booking)."""
    row = db.query(RideBooking.ride_trip_id).filter(RideBooking.id == booking_id).first()
    if row is None:
        raise fail(db, not_found("Booking"))
    load_trip(db, row[0], lock=True)
    db.query(RideBooking.id).filter(RideBooking.id == booking_id).with_for_update().first()
    return get_booking_row(db, booking_id)


def cancel_booking(db: Session, user: User, booking_id: uuid.UUID, reason: Optional[str]) -> RideBooking:
    booking = _lock_booking(db, booking_id)
    if user.role == "CUSTOMER":
        if booking.customer_id != own_customer(db, user).id:
            raise fail(db, not_found("Booking"))
        cutoff = db.query(Organization.ride_customer_cancel_cutoff_minutes).filter(
            Organization.id == booking.organization_id).scalar()
        if cutoff is None:
            raise fail(db, _forbidden("Self-cancellation is not available: please contact the operator"))
        if now() > booking.trip.departure_time - timedelta(minutes=cutoff):
            raise fail(db, conflict("It is too late to cancel this booking yourself"))
    elif user.role in STAFF_ROLES:
        require_branch(user, booking.branch_id, not_found="Booking not found")
        if not reason or len(reason.strip()) < 5:
            raise fail(db, unprocessable("reason (at least 5 characters) is required"))
    else:
        raise fail(db, not_found("Booking"))
    if booking.status != "BOOKED":
        raise fail(db, conflict(f"A {booking.status} booking cannot be cancelled"))
    inventory.release(db, booking.id)
    booking.status = "CANCELLED"
    booking.cancel_reason = reason.strip() if reason else None
    booking.cancelled_by = user.id
    booking.cancelled_at = now()
    booking.updated_at = func.now()
    audit.stage(db, user, "ride_booking.cancel", target=booking, before={"status": "BOOKED"},
                after={"status": "CANCELLED"}, reason=booking.cancel_reason)
    commit(db)
    return get_booking_row(db, booking.id)


_DRIVER_TRANSITIONS = {
    "board": ("BOOKED", "BOARDED", "ride_booking.board"),
    "alight": ("BOARDED", "COMPLETED", "ride_booking.alight"),
    "no_show": ("BOOKED", "NO_SHOW", "ride_booking.no_show"),
}


def driver_transition(db: Session, user: User, booking_id: uuid.UUID, action: str) -> RideBooking:
    source, target, audit_action = _DRIVER_TRANSITIONS[action]
    row = db.query(RideBooking.ride_trip_id).filter(RideBooking.id == booking_id).first()
    if row is None:
        raise fail(db, not_found("Booking"))
    trip = driver_trip(db, user, row[0], lock=True)
    booking = get_booking_row(db, booking_id)
    if trip.status != "IN_PROGRESS":
        raise fail(db, conflict("The trip is not in progress"))
    if booking.status != source:
        raise fail(db, conflict(f"A {booking.status} booking cannot change to {target}"))
    booking.status = target
    if target == "BOARDED":
        booking.boarded_at = now()
    elif target == "COMPLETED":
        booking.alighted_at = now()
    else:
        inventory.release(db, booking.id)
    booking.updated_at = func.now()
    audit.stage(db, user, audit_action, target=booking, before={"status": source}, after={"status": target})
    commit(db)
    return get_booking_row(db, booking.id)


def manifest(db: Session, trip: RideTrip) -> list[dict]:
    """Bookings of a trip for its driver: name, seats, stops (no contact data, P-08)."""
    bookings = (db.query(RideBooking, Customer.full_name)
                .join(Customer, Customer.id == RideBooking.customer_id)
                .filter(RideBooking.ride_trip_id == trip.id, RideBooking.status != "CANCELLED")
                .order_by(RideBooking.pickup_order, RideBooking.created_at).all())
    seats = inventory.seat_numbers(db, [b.id for b, _ in bookings])
    names = {s.stop_order: s.stop.name for s in trip.stops}
    return [{"booking_id": b.id, "customer_name": name, "seats": b.seats, "seat_numbers": seats.get(b.id, []),
             "pickup_order": b.pickup_order, "dropoff_order": b.dropoff_order,
             "pickup_name": names[b.pickup_order], "dropoff_name": names[b.dropoff_order], "status": b.status}
            for b, name in bookings]


def staff_trip_bookings(db: Session, user: User, trip_id: uuid.UUID) -> list[RideBooking]:
    trip = get_trip(db, user, trip_id)
    return (_booking_query(db).filter(RideBooking.ride_trip_id == trip.id)
            .order_by(RideBooking.pickup_order, RideBooking.created_at).all())
