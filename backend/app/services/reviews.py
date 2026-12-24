"""Vehicle and driver reviews from completed trips (Smart Mobility SM-E2, decision SM-05).

- Only the customer of a COMPLETED Shared Ride booking (passenger dropped
  off) or of a COMPLETED Charter trip may review, once for the vehicle and
  once for the driver of that trip (database unique indexes).
- The vehicle and driver come from the trip, never from the request.
- Reviews are not edited or deleted. ADMIN may hide one with a reason
  (moderation); hidden reviews leave public lists and averages.
- Nothing is seeded or generated: no fake reviews.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.customer import Customer
from app.models.driver import Driver
from app.models.mobility import RideBooking, RideTrip, Route
from app.models.review import Review
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.review import ReviewCreate
from app.services import audit


def _error(db: Session, code: int, detail: str) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=code, detail=detail)


def _customer(db: Session, user: User) -> Customer:
    customer = db.query(Customer).filter(Customer.user_id == user.id).first()
    if customer is None:
        raise _error(db, status.HTTP_409_CONFLICT, "This account has no customer profile")
    return customer


def _source(db: Session, customer_id: uuid.UUID, source: str, source_id: uuid.UUID):
    """(vehicle_id, driver_id) of a completed trip of this customer, else 404/409."""
    if source == "ride":
        row = (db.query(RideBooking.status, RideTrip.vehicle_id, RideTrip.driver_id)
               .join(RideTrip, RideTrip.id == RideBooking.ride_trip_id)
               .filter(RideBooking.id == source_id, RideBooking.customer_id == customer_id).first())
    else:
        row = (db.query(Trip.status, Trip.vehicle_id, Trip.driver_id)
               .join(Booking, Booking.id == Trip.booking_id)
               .filter(Trip.id == source_id, Booking.customer_id == customer_id).first())
    if row is None:
        raise _error(db, status.HTTP_404_NOT_FOUND, "Trip not found")
    if row[0] != "COMPLETED":
        raise _error(db, status.HTTP_409_CONFLICT, "A review can be written only after the trip is completed")
    return row[1], row[2]


def create(db: Session, user: User, data: ReviewCreate) -> Review:
    customer = _customer(db, user)
    vehicle_id, driver_id = _source(db, customer.id, data.source, data.source_id)
    review = Review(
        subject_type=data.subject, rating=data.rating, comment=data.comment, customer_id=customer.id,
        vehicle_id=vehicle_id if data.subject == "VEHICLE" else None,
        driver_id=driver_id if data.subject == "DRIVER" else None,
        ride_booking_id=data.source_id if data.source == "ride" else None,
        charter_trip_id=data.source_id if data.source == "charter" else None,
    )
    db.add(review)
    audit.stage(db, user, "review.create", new_of=Review,
                after=lambda r: {"subject_type": r.subject_type, "rating": r.rating})
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="You have already reviewed this for that trip") from exc
    return review


def eligible(db: Session, user: User) -> list[dict]:
    customer = _customer(db, user)
    done: dict[tuple[str, uuid.UUID], set[str]] = {}
    for r in db.query(Review).filter(Review.customer_id == customer.id):
        key = ("ride", r.ride_booking_id) if r.ride_booking_id else ("charter", r.charter_trip_id)
        done.setdefault(key, set()).add(r.subject_type)
    out = []
    rides = (db.query(RideBooking.id, Route.name, RideBooking.alighted_at)
             .join(RideTrip, RideTrip.id == RideBooking.ride_trip_id).join(Route, Route.id == RideTrip.route_id)
             .filter(RideBooking.customer_id == customer.id, RideBooking.status == "COMPLETED"))
    for bid, name, at in rides:
        out.append({"source": "ride", "source_id": bid, "title": name, "completed_at": at})
    charters = (db.query(Trip.id, Booking.destination, Trip.actual_end).join(Booking, Booking.id == Trip.booking_id)
                .filter(Booking.customer_id == customer.id, Trip.status == "COMPLETED"))
    for tid, destination, at in charters:
        out.append({"source": "charter", "source_id": tid, "title": f"Thuê xe đi {destination}", "completed_at": at})
    for item in out:
        subjects = done.get((item["source"], item["source_id"]), set())
        item["vehicle_reviewed"], item["driver_reviewed"] = "VEHICLE" in subjects, "DRIVER" in subjects
    return sorted(out, key=lambda i: i["completed_at"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)


def _label(db: Session, r: Review) -> str:
    if r.vehicle_id:
        return db.get(Vehicle, r.vehicle_id).license_plate
    driver = db.get(Driver, r.driver_id)
    user = db.get(User, driver.user_id) if driver else None
    return user.full_name if user else ""


def view(db: Session, r: Review) -> dict:
    return {
        "id": r.id, "subject_type": r.subject_type, "subject_label": _label(db, r),
        "source": "ride" if r.ride_booking_id else "charter", "source_id": r.ride_booking_id or r.charter_trip_id,
        "rating": r.rating, "comment": r.comment, "status": r.status, "hidden_reason": r.hidden_reason,
        "created_at": r.created_at,
    }


def mine(db: Session, user: User) -> list[Review]:
    customer = _customer(db, user)
    return db.query(Review).filter(Review.customer_id == customer.id).order_by(Review.created_at.desc()).all()


def list_all(db: Session, review_status: Optional[str], subject: Optional[str]) -> list[Review]:
    query = db.query(Review)
    if review_status:
        query = query.filter(Review.status == review_status)
    if subject:
        query = query.filter(Review.subject_type == subject)
    return query.order_by(Review.created_at.desc()).limit(500).all()


def set_hidden(db: Session, user: User, review_id: uuid.UUID, hidden: bool, reason: Optional[str]) -> Review:
    review = db.query(Review).filter(Review.id == review_id).with_for_update().first()
    if review is None:
        raise _error(db, status.HTTP_404_NOT_FOUND, "Review not found")
    if (review.status == "HIDDEN") == hidden:
        raise _error(db, status.HTTP_409_CONFLICT, "The review is already " + ("hidden" if hidden else "visible"))
    if hidden:
        review.status, review.hidden_reason, review.hidden_by, review.hidden_at = "HIDDEN", reason, user.id, datetime.now(timezone.utc)
    else:
        review.status, review.hidden_reason, review.hidden_by, review.hidden_at = "VISIBLE", None, None, None
    audit.stage(db, user, "review.hide" if hidden else "review.unhide", target=review,
                after={"status": review.status, **({"reason": reason} if reason else {})})
    db.commit()
    return review


# ---- public (used by the showcase) ------------------------------------------
def summary(db: Session, *, vehicle_ids=(), driver_ids=()) -> dict[uuid.UUID, tuple[float, int]]:
    """Average rating and count of VISIBLE reviews per vehicle or driver."""
    out: dict[uuid.UUID, tuple[float, int]] = {}
    for column, ids in ((Review.vehicle_id, list(vehicle_ids)), (Review.driver_id, list(driver_ids))):
        if not ids:
            continue
        rows = (db.query(column, func.avg(Review.rating), func.count(Review.id))
                .filter(column.in_(ids), Review.status == "VISIBLE").group_by(column))
        for key, avg, count in rows:
            out[key] = (round(float(avg), 2), int(count))
    return out


def public_reviews(db: Session, *, vehicle_id=None, driver_id=None, limit: int = 20) -> list[dict]:
    query = db.query(Review).filter(Review.status == "VISIBLE")
    query = query.filter(Review.vehicle_id == vehicle_id) if vehicle_id else query.filter(Review.driver_id == driver_id)
    return [{"rating": r.rating, "comment": r.comment, "created_at": r.created_at}
            for r in query.order_by(Review.created_at.desc()).limit(limit)]
