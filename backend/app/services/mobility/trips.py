"""Shared Ride trips (SM-B4) and their life cycle (SM-B7).

States: SCHEDULED -> OPEN -> IN_PROGRESS -> COMPLETED; SCHEDULED/OPEN -> CANCELLED.
- ADMIN/STAFF (trip's branch) schedule, change, open and cancel trips.
- Only the assigned driver starts and completes a trip.
- A trip copies its route's stops and planned times; it occupies its vehicle
  and driver from departure to arrival (trip_guard, shared with Charter).
- Vehicle must be active and the driver ACTIVE, as in the AI availability
  rule; seat capacity never exceeds the vehicle's seats.
- A trip with active bookings is not cancelled automatically: staff handle
  each booking first (AGENTS.md: no automatic cancellation of bookings).
- A trip cannot be completed while passengers are booked or on board.
"""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.core.branch_scope import apply_branch_filter, require_branch
from app.models.driver import Driver
from app.models.mobility import ACTIVE_BOOKING_STATUSES, RideBooking, RideTrip, RideTripStop, Stop
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.mobility import RideTripCreate, RideTripUpdate
from app.services import audit
from app.services.mobility import inventory
from app.services.mobility.common import commit, conflict, fail, not_found, now, unprocessable
from app.services.mobility.routes import get_route
from app.services.trip_guard import ensure_no_conflict, lock_resources

TRIP_FIELDS = ("route_id", "vehicle_id", "driver_id", "departure_time", "arrival_time", "seat_capacity", "status")


def _trip_query(db: Session):
    return db.query(RideTrip).options(
        selectinload(RideTrip.stops).selectinload(RideTripStop.stop), selectinload(RideTrip.route))


def load_trip(db: Session, trip_id: uuid.UUID, *, lock: bool = False) -> RideTrip:
    if lock:  # lock the row first, then load it with its stops
        if db.query(RideTrip.id).filter(RideTrip.id == trip_id).with_for_update().first() is None:
            raise fail(db, not_found("Trip"))
    trip = _trip_query(db).filter(RideTrip.id == trip_id).first()
    if trip is None:
        raise fail(db, not_found("Trip"))
    return trip


def get_trip(db: Session, user: User, trip_id: uuid.UUID, *, lock: bool = False) -> RideTrip:
    trip = load_trip(db, trip_id, lock=lock)
    require_branch(user, trip.branch_id, not_found="Trip not found")
    return trip


def list_trips(db: Session, user: User, *, status: Optional[str], route_id: Optional[uuid.UUID],
               date_from, date_to, skip: int, limit: int) -> dict:
    query = apply_branch_filter(db.query(RideTrip), RideTrip.branch_id, user)
    if status:
        query = query.filter(RideTrip.status == status.upper())
    if route_id:
        query = query.filter(RideTrip.route_id == route_id)
    if date_from:
        query = query.filter(RideTrip.departure_time >= date_from)
    if date_to:
        query = query.filter(RideTrip.departure_time <= date_to)
    total = query.count()
    ids = [r[0] for r in query.with_entities(RideTrip.id).order_by(RideTrip.departure_time.desc())
           .offset(skip).limit(limit).all()]
    items = _trip_query(db).filter(RideTrip.id.in_(ids)).order_by(RideTrip.departure_time.desc()).all() if ids else []
    return {"items": items, "total": total, "skip": skip, "limit": limit}


def _vehicle(db: Session, vehicle_id: uuid.UUID) -> Vehicle:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise fail(db, not_found("Vehicle"))
    if not vehicle.is_active:
        raise fail(db, conflict("The vehicle is not active"))
    return vehicle


def _driver(db: Session, driver_id: uuid.UUID) -> Driver:
    driver = db.get(Driver, driver_id)
    if driver is None:
        raise fail(db, not_found("Driver"))
    if (driver.status or "").upper() != "ACTIVE":
        raise fail(db, conflict("The driver is not ACTIVE"))
    return driver


def _check_resources(db: Session, trip_id, vehicle_id, driver_id, start, end) -> None:
    lock_resources(db, [vehicle_id], [driver_id])
    ensure_no_conflict(db, vehicle_id=vehicle_id, driver_id=driver_id, start=start, end=end,
                       exclude_ride_trip_ids=[trip_id] if trip_id else [])


def create_trip(db: Session, user: User, data: RideTripCreate) -> RideTrip:
    route = get_route(db, user, data.route_id)
    if not route.is_active:
        raise fail(db, conflict("The route is not active"))
    if any(s.stop.status != "APPROVED" for s in route.stops):
        raise fail(db, conflict("Every stop of the route must be approved"))
    if data.departure_time <= now():
        raise fail(db, unprocessable("departure_time must be in the future"))
    vehicle = _vehicle(db, data.vehicle_id)
    _driver(db, data.driver_id)
    capacity = data.seat_capacity or vehicle.seat_capacity
    if capacity > vehicle.seat_capacity:
        raise fail(db, unprocessable("seat_capacity cannot exceed the vehicle's seats"))
    arrival = data.departure_time + timedelta(minutes=route.stops[-1].minutes_from_start)
    _check_resources(db, None, vehicle.id, data.driver_id, data.departure_time, arrival)
    trip = RideTrip(id=uuid.uuid4(), branch_id=route.branch_id, route_id=route.id, vehicle_id=vehicle.id,
                    driver_id=data.driver_id, departure_time=data.departure_time, arrival_time=arrival,
                    seat_capacity=capacity, status="SCHEDULED")
    trip.stops = [
        RideTripStop(id=uuid.uuid4(), stop_id=s.stop_id, stop_order=s.stop_order,
                     planned_time=data.departure_time + timedelta(minutes=s.minutes_from_start),
                     allow_pickup=s.allow_pickup, allow_dropoff=s.allow_dropoff)
        for s in route.stops
    ]
    db.add(trip)
    audit.stage(db, user, "ride_trip.create", target=trip, after=lambda t: audit.snapshot(t, TRIP_FIELDS))
    commit(db)
    return load_trip(db, trip.id)


def _active_bookings(db: Session, trip_id: uuid.UUID) -> int:
    return db.query(func.count(RideBooking.id)).filter(
        RideBooking.ride_trip_id == trip_id, RideBooking.status.in_(ACTIVE_BOOKING_STATUSES)).scalar()


def update_trip(db: Session, user: User, trip_id: uuid.UUID, data: RideTripUpdate) -> RideTrip:
    changes = data.model_dump(exclude_unset=True)
    if any(v is None for v in changes.values()):
        raise fail(db, unprocessable("Fields cannot be null"))
    trip = get_trip(db, user, trip_id, lock=True)
    if trip.status not in ("SCHEDULED", "OPEN"):
        raise fail(db, conflict(f"A {trip.status} trip cannot be changed"))
    before = audit.snapshot(trip, changes.keys())
    if "departure_time" in changes and changes["departure_time"] != trip.departure_time:
        if _active_bookings(db, trip.id):
            raise fail(db, conflict("The trip has bookings; its departure time cannot change"))
        if changes["departure_time"] <= now():
            raise fail(db, unprocessable("departure_time must be in the future"))
        shift = changes["departure_time"] - trip.departure_time
        trip.departure_time += shift
        trip.arrival_time += shift
        for stop in trip.stops:
            stop.planned_time += shift
    vehicle = _vehicle(db, changes.get("vehicle_id", trip.vehicle_id))
    if "driver_id" in changes:
        _driver(db, changes["driver_id"])
    capacity = changes.get("seat_capacity", trip.seat_capacity)
    if "vehicle_id" in changes and "seat_capacity" not in changes:
        capacity = min(trip.seat_capacity, vehicle.seat_capacity)
    if capacity > vehicle.seat_capacity:
        raise fail(db, unprocessable("seat_capacity cannot exceed the vehicle's seats"))
    if capacity < inventory.highest_seat(db, trip.id):
        raise fail(db, conflict("Seats already sold do not fit the new capacity"))
    trip.vehicle_id = vehicle.id
    trip.driver_id = changes.get("driver_id", trip.driver_id)
    trip.seat_capacity = capacity
    _check_resources(db, trip.id, trip.vehicle_id, trip.driver_id, trip.departure_time, trip.arrival_time)
    trip.updated_at = func.now()
    audit.stage(db, user, "ride_trip.update", target=trip, before=before,
                after=lambda t, keys=tuple(changes): audit.snapshot(t, keys))
    commit(db)
    return load_trip(db, trip.id)


def open_trip(db: Session, user: User, trip_id: uuid.UUID) -> RideTrip:
    trip = get_trip(db, user, trip_id, lock=True)
    if trip.status != "SCHEDULED":
        raise fail(db, conflict(f"Only a SCHEDULED trip can be opened (it is {trip.status})"))
    if any(s.stop.status != "APPROVED" for s in trip.stops):
        raise fail(db, conflict("Every stop of the trip must be approved"))
    _set_status(db, user, trip, "OPEN", "ride_trip.open")
    return load_trip(db, trip.id)


def cancel_trip(db: Session, user: User, trip_id: uuid.UUID, reason: str) -> RideTrip:
    trip = get_trip(db, user, trip_id, lock=True)
    if trip.status not in ("SCHEDULED", "OPEN"):
        raise fail(db, conflict(f"A {trip.status} trip cannot be cancelled"))
    if _active_bookings(db, trip.id):
        raise fail(db, conflict("The trip has active bookings: cancel or move them first"))
    trip.cancel_reason = reason
    _set_status(db, user, trip, "CANCELLED", "ride_trip.cancel", reason=reason)
    return load_trip(db, trip.id)


def _set_status(db: Session, user: User, trip: RideTrip, status: str, action: str, **extra) -> None:
    before = {"status": trip.status}
    trip.status = status
    trip.updated_at = func.now()
    audit.stage(db, user, action, target=trip, before=before, after={"status": status}, **extra)
    from app.services.social import notify  # Social Mobility SOC-6: same transaction as the change
    notify.stage_trip_status(db, trip, status, user)
    commit(db)


# ---- driver -------------------------------------------------------------------
def driver_of(db: Session, user: User) -> Driver:
    driver = db.query(Driver).filter(Driver.user_id == user.id).first()
    if driver is None:
        raise fail(db, not_found("Driver profile"))
    return driver


def driver_trip(db: Session, user: User, trip_id: uuid.UUID, *, lock: bool = False) -> RideTrip:
    """A trip assigned to the calling driver; any other trip behaves as unknown."""
    driver = driver_of(db, user)
    trip = load_trip(db, trip_id, lock=lock)
    if trip.driver_id != driver.id:
        raise fail(db, not_found("Trip"))
    return trip


def list_driver_trips(db: Session, user: User, *, include_finished: bool) -> list[RideTrip]:
    driver = driver_of(db, user)
    query = _trip_query(db).filter(RideTrip.driver_id == driver.id)
    if not include_finished:
        query = query.filter(RideTrip.status.in_(("SCHEDULED", "OPEN", "IN_PROGRESS")))
    return query.order_by(RideTrip.departure_time).limit(200).all()


def start_trip(db: Session, user: User, trip_id: uuid.UUID) -> RideTrip:
    trip = driver_trip(db, user, trip_id, lock=True)
    if trip.status not in ("SCHEDULED", "OPEN"):
        raise fail(db, conflict(f"A {trip.status} trip cannot be started"))
    trip.actual_start = now()
    _set_status(db, user, trip, "IN_PROGRESS", "ride_trip.start")
    return load_trip(db, trip.id)


def complete_trip(db: Session, user: User, trip_id: uuid.UUID) -> RideTrip:
    trip = driver_trip(db, user, trip_id, lock=True)
    if trip.status != "IN_PROGRESS":
        raise fail(db, conflict(f"A {trip.status} trip cannot be completed"))
    if _active_bookings(db, trip.id):
        raise fail(db, conflict("Passengers are still booked or on board: record drop-off or no-show first"))
    trip.actual_end = now()
    _set_status(db, user, trip, "COMPLETED", "ride_trip.complete")
    return load_trip(db, trip.id)


def approved_stop_ids(db: Session, stop_ids) -> set[uuid.UUID]:
    return {r[0] for r in db.query(Stop.id).filter(Stop.id.in_(list(stop_ids)), Stop.status == "APPROVED")}
