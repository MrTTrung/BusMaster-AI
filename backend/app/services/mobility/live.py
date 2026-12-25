"""Live Trip (Smart Mobility Phase C, SM-06). Design: SMART_MOBILITY_ARCHITECTURE.md §5.

- Positions come only from the assigned driver's device while the trip is
  IN_PROGRESS. Nothing is simulated or interpolated.
- Stop progress is recorded by the driver (arrive, then depart, stop by stop).
- The live view is given only while the trip runs: to a customer with an
  active booking (BOOKED/BOARDED) on it, and to ADMIN/STAFF within branch scope.
- freshness: NO_SIGNAL when no position has been received, STALE when the last
  one is older than settings.LOCATION_STALE_SECONDS (technical setting), LIVE
  otherwise. The position is always returned with its recorded_at.
- ETA: no map service is approved (Q-05), so no travel-time model. ETA is the
  planned time plus the delay observed at the last stop departed; before the
  first departure it is the planned time (estimate_basis says which).
"""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.mobility import ACTIVE_BOOKING_STATUSES, RideTrip, RideTripLocation, RideTripStop
from app.models.user import User
from app.schemas.mobility import LocationIn
from app.services import audit
from app.services.mobility.bookings import get_booking
from app.services.mobility.common import commit, conflict, fail, now, unprocessable
from app.services.mobility.trips import driver_trip, get_trip, load_trip

RUNNING = "IN_PROGRESS"


def _require_running(db: Session, trip: RideTrip) -> None:
    if trip.status != RUNNING:
        raise fail(db, conflict("Live tracking is only available while the trip is in progress"))


# ---- driver -------------------------------------------------------------------
def report_location(db: Session, user: User, trip_id: uuid.UUID, data: LocationIn) -> RideTripLocation:
    trip = driver_trip(db, user, trip_id)
    _require_running(db, trip)
    received = now()
    tolerance = timedelta(seconds=settings.LOCATION_FUTURE_TOLERANCE_SECONDS)
    if data.recorded_at > received + tolerance:
        raise fail(db, unprocessable("recorded_at is in the future"))
    if trip.actual_start is not None and data.recorded_at < trip.actual_start - tolerance:
        raise fail(db, unprocessable("recorded_at is before the trip started"))
    row = RideTripLocation(
        ride_trip_id=trip.id, lat=data.lat, lng=data.lng, accuracy_m=data.accuracy_m,
        recorded_at=data.recorded_at, received_at=received, reported_by=user.id,
    )
    db.add(row)
    commit(db)  # positions are their own record: no audit row per position
    return row


def stop_event(db: Session, user: User, trip_id: uuid.UUID, stop_order: int, event: str) -> RideTrip:
    """event: "arrive" or "depart". Stops are visited in route order."""
    trip = driver_trip(db, user, trip_id, lock=True)
    _require_running(db, trip)
    stops = {s.stop_order: s for s in trip.stops}
    stop = stops.get(stop_order)
    if stop is None:
        raise fail(db, unprocessable("This stop is not on the trip"))
    if event == "arrive":
        if stop.arrived_at is not None:
            raise fail(db, conflict("Arrival at this stop is already recorded"))
        previous = stops.get(stop_order - 1)
        if previous is not None and previous.departed_at is None:
            raise fail(db, conflict("Record the departure from the previous stop first"))
        stop.arrived_at = now()
    else:
        if stop.arrived_at is None:
            raise fail(db, conflict("Record the arrival at this stop first"))
        if stop.departed_at is not None:
            raise fail(db, conflict("Departure from this stop is already recorded"))
        stop.departed_at = now()
    audit.stage(db, user, f"ride_trip.stop_{event}", target=trip, before=None,
                after={"stop_order": stop_order, "stop_id": str(stop.stop_id)})
    if event == "depart":  # Social Mobility SOC-6: real event, same transaction
        from app.services.social import notify
        notify.stage_departed(db, trip, stop_order, stop.stop.name)
    commit(db)
    return load_trip(db, trip.id)


# ---- live view ----------------------------------------------------------------
def _latest(db: Session, trip_id: uuid.UUID) -> RideTripLocation | None:
    return (db.query(RideTripLocation).filter(RideTripLocation.ride_trip_id == trip_id)
            .order_by(RideTripLocation.recorded_at.desc()).first())


def live_view(db: Session, trip: RideTrip) -> dict:
    location = _latest(db, trip.id)
    current = now()
    if location is None:
        freshness, age = "NO_SIGNAL", None
    else:
        age = max(0, int((current - location.recorded_at).total_seconds()))
        freshness = "STALE" if age > settings.LOCATION_STALE_SECONDS else "LIVE"

    stops: list[RideTripStop] = sorted(trip.stops, key=lambda s: s.stop_order)
    departed = [s for s in stops if s.departed_at is not None]
    delay = (departed[-1].departed_at - departed[-1].planned_time) if departed else None
    out_stops = []
    for s in stops:
        eta = None
        if s.arrived_at is None:
            eta = s.planned_time + delay if delay is not None else s.planned_time
        out_stops.append({"stop_order": s.stop_order, "stop_name": s.stop.name, "planned_time": s.planned_time,
                          "arrived_at": s.arrived_at, "departed_at": s.departed_at, "eta": eta})
    return {
        "ride_trip_id": trip.id, "route_name": trip.route.name, "status": trip.status,
        "freshness": freshness, "location_age_seconds": age,
        "location": None if location is None else {
            "lat": location.lat, "lng": location.lng, "accuracy_m": location.accuracy_m,
            "recorded_at": location.recorded_at,
        },
        "estimate_basis": "schedule_with_observed_delay" if delay is not None else "schedule",
        "delay_minutes": None if delay is None else round(delay.total_seconds() / 60),
        "stops": out_stops,
    }


def customer_live(db: Session, user: User, booking_id: uuid.UUID) -> dict:
    booking = get_booking(db, user, booking_id)  # own booking only (or staff in branch)
    if booking.status not in ACTIVE_BOOKING_STATUSES:
        raise fail(db, conflict("Live tracking is only available for an active booking"))
    trip = load_trip(db, booking.ride_trip_id)
    _require_running(db, trip)
    return {**live_view(db, trip), "pickup_order": booking.pickup_order, "dropoff_order": booking.dropoff_order}


def staff_live(db: Session, user: User, trip_id: uuid.UUID) -> dict:
    trip = get_trip(db, user, trip_id)
    _require_running(db, trip)
    return live_view(db, trip)
