"""Guest booking (D-03/D-04/D-05, approved 2026-12-28): a Shared Ride seat without an account.

- The booking is an ordinary ride_bookings row with booked_by NULL, placed by the
  same code as every other booking (trip lock, approved stops, fare, seats).
- The passenger is a NEW customers row without a user. It is never matched to an
  existing customer or account by phone: anybody can type anybody's number.
- ride_guest_bookings holds the random booking code and the idempotency key sent
  by the form, so a repeated click returns the first booking instead of a second.
- Lookup needs the code AND the phone number. Every failure is the same 404, and
  the answer has no name, phone, e-mail or internal id.
- No payment is taken or recorded. A guest cannot cancel: it contacts the operator.

Limits are kept in process memory, like the login limiter (app/core/rate_limit.py).
"""

from __future__ import annotations

import hmac
import secrets
import uuid
from typing import Optional

from fastapi import HTTPException, status as http_status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import LoginAttemptLimiter
from app.models.customer import Customer
from app.models.mobility import RideBooking, RideGuestBooking
from app.models.organization import Organization
from app.schemas.account import canonical_phone
from app.schemas.mobility import GuestBookingCreate, GuestBookingLookup
from app.services.ai.guard import AIRequestLimiter
from app.services.mobility import bookings, inventory
from app.services.mobility.common import commit, conflict, fail, not_found, unprocessable
from app.services.mobility.trips import load_trip

CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"  # no 0/O, 1/I; 32^10 = 50 bits
CODE_LENGTH = 10

ip_limiter = AIRequestLimiter(settings.GUEST_BOOKING_MAX_PER_IP, settings.GUEST_BOOKING_WINDOW_SECONDS)
phone_limiter = AIRequestLimiter(settings.GUEST_BOOKING_MAX_PER_PHONE, settings.GUEST_BOOKING_WINDOW_SECONDS)
lookup_limiter = LoginAttemptLimiter(
    max_failures=settings.GUEST_LOOKUP_MAX_FAILURES,
    max_failures_per_ip=settings.GUEST_LOOKUP_MAX_FAILURES_PER_IP,
    window_seconds=settings.GUEST_LOOKUP_WINDOW_SECONDS,
)


def _too_many(detail: str, retry_after: int) -> HTTPException:
    return HTTPException(status_code=http_status.HTTP_429_TOO_MANY_REQUESTS, detail=detail,
                         headers={"Retry-After": str(retry_after)})


def new_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def _same_phone(a: Optional[str], b: Optional[str]) -> bool:
    return hmac.compare_digest((canonical_phone(a) or "").encode(), (canonical_phone(b) or "").encode())


def _replay(db: Session, guest: RideGuestBooking, data: GuestBookingCreate) -> dict:
    """The form was sent twice: give back the first booking, only for the same request."""
    booking = bookings.get_booking_row(db, guest.booking_id)
    by_order = {s.stop_order: s.stop_id for s in booking.trip.stops}
    same = (booking.ride_trip_id == data.ride_trip_id and booking.seats == data.seats
            and by_order[booking.pickup_order] == data.pickup_stop_id
            and by_order[booking.dropoff_order] == data.dropoff_stop_id
            and _same_phone(booking.customer.phone, data.phone))
    if not same:
        raise fail(db, conflict("This booking request was already used: please start again"))
    return view(db, booking, guest)


def create(db: Session, data: GuestBookingCreate, ip: str) -> dict:
    if not settings.GUEST_BOOKING_ENABLED:
        raise fail(db, HTTPException(status_code=http_status.HTTP_403_FORBIDDEN,
                                     detail="Guest booking is switched off"))
    for limiter, key in ((ip_limiter, f"ip:{ip}"), (phone_limiter, f"phone:{canonical_phone(data.phone)}")):
        wait = limiter.hit(key)
        if wait is not None:
            raise fail(db, _too_many("Too many guest bookings, try again later", wait))

    trip = load_trip(db, data.ride_trip_id, lock=True)  # a double click waits here, then finds the first booking
    done = db.query(RideGuestBooking).filter(RideGuestBooking.idempotency_key == data.idempotency_key).first()
    if done is not None:
        return _replay(db, done, data)
    if data.seats > settings.GUEST_BOOKING_MAX_SEATS:
        raise fail(db, unprocessable("Too many seats for a guest booking"))

    customer = Customer(id=uuid.uuid4(), user_id=None, full_name=data.full_name, phone=data.phone,
                        email=data.email, notes=data.note)
    db.add(customer)
    db.flush()
    booking = bookings.place(db, trip, customer, data, booked_by=None, source="GUEST")
    guest = RideGuestBooking(booking_id=booking.id, booking_code=new_code(), idempotency_key=data.idempotency_key)
    db.add(guest)
    commit(db, "The seat was just taken: please try again")
    return view(db, bookings.get_booking_row(db, booking.id), guest)


def lookup(db: Session, data: GuestBookingLookup, ip: str) -> dict:
    wait = lookup_limiter.blocked_for(ip, data.booking_code)
    if wait is not None:
        raise fail(db, _too_many("Too many booking lookups, try again later", wait))
    row = (db.query(RideGuestBooking, Customer.phone)
           .join(RideBooking, RideBooking.id == RideGuestBooking.booking_id)
           .join(Customer, Customer.id == RideBooking.customer_id)
           .filter(RideGuestBooking.booking_code == data.booking_code).first())
    if not _same_phone(row[1] if row else None, data.phone) or row is None:
        lookup_limiter.record_failure(ip, data.booking_code)
        raise fail(db, not_found("Guest booking"))
    lookup_limiter.reset(ip, data.booking_code)
    return view(db, bookings.get_booking_row(db, row[0].booking_id), row[0])


def view(db: Session, booking: RideBooking, guest: RideGuestBooking) -> dict:
    """What the holder of code + phone sees: the trip and its status, no personal data, no internal id."""
    by_order = {s.stop_order: s for s in booking.trip.stops}
    pickup, dropoff = by_order[booking.pickup_order], by_order[booking.dropoff_order]
    return {
        "booking_code": guest.booking_code, "status": booking.status, "trip_status": booking.trip.status,
        "operator_name": db.get(Organization, booking.organization_id).name,
        "route_name": booking.trip.route.name, "departure_time": booking.trip.departure_time,
        "pickup_name": pickup.stop.name, "pickup_address": pickup.stop.address, "pickup_time": pickup.planned_time,
        "dropoff_name": dropoff.stop.name, "dropoff_address": dropoff.stop.address,
        "dropoff_time": dropoff.planned_time, "seats": booking.seats,
        "seat_numbers": inventory.seat_numbers(db, [booking.id]).get(booking.id, []),
        "fare_per_seat": booking.fare_per_seat, "total_amount": booking.total_amount,
        "created_at": booking.created_at,
    }
