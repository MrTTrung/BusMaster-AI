"""Shared Trip rules: allowed status values and vehicle/driver overlap guard.

Every write path that creates a Trip or Schedule, or changes the time window,
vehicle or driver of one, goes through this module (POST/PUT /trips, PUT
/bookings when the booking already has trips, POST /ai/confirm, POST/PUT
/schedules, PATCH /schedules/{id}/status when leaving CANCELLED). That makes
the conflict rule the same everywhere and serialises concurrent writers on the
same resource with the same advisory-lock keys.

Self-exclusion (Module 7.1, D-03): a Trip and a Schedule linked to it
(schedule.trip_id == trip.id) describe the same occupancy and are not a
conflict with each other. A Trip check excludes the trip itself and the
schedules linked to it; a Schedule check excludes the schedule itself and the
trip it is linked to. Other schedules of that same trip are still checked.

Status values: the recommendation in DATABASE.md:502 (also
BUSINESS_DECISION_MATRIX.md §5.2) plus CANCELLED, which D-10 (approved
2026-12-28) needs so that calling off a Charter trip frees its vehicle and
driver. Only the rules around CANCELLED are enforced (services/trip.py); the
order of the other values is NOT, because the INCIDENT recovery path is open.

Overlap rule (approved 2026-12-29, P1 schedule conflict; AGENTS.md §5). The SQL
and Python forms below are the only ones: AI availability, the operations
snapshot and the analytics flags use them too.
- A trip occupies its booking's departure_time .. return_time: return_time is
  when the vehicle and driver are free again. All trips of a booking share that
  window. A schedule occupies start_time .. end_time.
- No trip is assigned while its booking has no valid return_time
  (booking_window). The duration is never guessed.
- Two windows overlap when a.start < b.end and a.end > b.start: a trip may
  start at the very moment the previous one ends.
- Old rows without a valid return_time (occupied_until): an unfinished trip
  holds its vehicle and driver until somebody enters one; a COMPLETED trip
  holds them until its actual_end, or not at all when that is unknown too.
- Rows whose status is CANCELLED do not occupy (trips and schedules).
- No buffer / rest gap is added: OPEN Q6 is not decided.
- Smart Mobility (SM-B4): a Shared Ride trip (ride_trips) occupies its vehicle
  and driver from departure_time to arrival_time unless CANCELLED. Charter and
  Shared Ride writes check each other through this one function.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy import and_, case, func, literal_column, or_, text
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.mobility import RideTrip
from app.models.schedule import Schedule
from app.models.trip import Trip
from app.models.vehicle import Vehicle

TRIP_STATUSES: tuple[str, ...] = ("PLANNED", "STARTED", "ARRIVED_PICKUP", "COMPLETED", "INCIDENT", "CANCELLED")
INITIAL_TRIP_STATUS = "PLANNED"
NON_OCCUPYING_STATUS = "CANCELLED"
FINISHED_STATUS = "COMPLETED"

# Vietnam has no daylight saving time, so a fixed offset is exact. A fixed
# offset also avoids depending on the tzdata package on Windows.
VN_TZ = timezone(timedelta(hours=7), name="Asia/Ho_Chi_Minh")

# English details; Vietnamese texts and codes are in app/core/errors.py.
END_REQUIRED = "The booking needs a return_time before a trip is assigned"
END_IN_USE = "return_time cannot be removed while the booking has trips"
END_NOT_AFTER_START = "return_time must be later than departure_time"
# What people and the AI read when an end is not known; never replaced by another time.
NO_END = "Chưa xác định giờ kết thúc"
NO_END_HOLDS = f"{NO_END}: xe và tài xế vẫn được giữ lịch cho đến khi đơn có giờ về hợp lệ"
CHANGED_MEANWHILE = "The trip was changed by someone else, please try again"
# A writer waits for a lock and then finds that the vehicle, driver or booking
# is no longer the one it locked: it starts again, this many times.
LOCK_ATTEMPTS = 3


def normalize_trip_status(value: object) -> str:
    """Return the canonical status or raise ValueError (pydantic turns it into 422)."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Status must not be empty")
    normalized = value.strip().upper()
    if normalized not in TRIP_STATUSES:
        raise ValueError(f"Status must be one of: {', '.join(TRIP_STATUSES)}")
    return normalized


def is_occupying(status: Optional[str]) -> bool:
    """Same test as the SQL filter: upper(status) != 'CANCELLED'."""
    return (status or "").upper() != NON_OCCUPYING_STATUS


def is_finished(status: Optional[str]) -> bool:
    return (status or "").upper() == FINISHED_STATUS


def lock_resources(db: Session, vehicle_ids: Iterable[UUID] = (), driver_ids: Iterable[UUID] = ()) -> None:
    """Transaction-level advisory locks, released at commit/rollback.

    Keys are sorted so every writer takes them in the same order (no deadlock).
    """
    keys = {f"vehicle:{v}" for v in vehicle_ids if v} | {f"driver:{d}" for d in driver_ids if d}
    for key in sorted(keys):
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": key})


def changed_meanwhile() -> HTTPException:
    return HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail=CHANGED_MEANWHILE)


def booking_window(departure: datetime, return_time: Optional[datetime]) -> tuple[datetime, datetime]:
    """The time a trip of this booking occupies, or 422 when it is not known."""
    if return_time is None or return_time <= departure:
        raise HTTPException(
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=END_REQUIRED if return_time is None else END_NOT_AFTER_START,
        )
    return departure, return_time


def overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    return a_start < b_end and a_end > b_start


def valid_return(booking: Booking) -> Optional[datetime]:
    """The booking's return time, or None when it is missing or not after the departure."""
    end = booking.return_time
    return end if end is not None and end > booking.departure_time else None


def known_end(trip: Trip, booking: Booking) -> Optional[datetime]:
    """For display and AI input: the end that is really known, never a stand-in.

    None for an unfinished trip means the vehicle and driver stay held
    (occupied_until is 'infinity' for the same rows). Decides nothing.
    """
    end = valid_return(booking)
    return trip.actual_end if end is None and is_finished(trip.status) else end


def occupied_until(trip=Trip, booking=Booking):
    """SQL: when the trip's vehicle and driver are free again.

    'infinity' while an unfinished trip has no valid end, '-infinity' (never
    occupied) for a finished one whose end is unknown. For comparisons inside
    SQL only: psycopg cannot return an infinite timestamp.
    """
    return case(
        (booking.return_time > booking.departure_time, booking.return_time),
        (func.upper(trip.status) == FINISHED_STATUS,
         func.coalesce(trip.actual_end, literal_column("'-infinity'::timestamptz"))),
        else_=literal_column("'infinity'::timestamptz"),
    )


def trip_occupies(start: datetime, end: datetime, trip=Trip, booking=Booking):
    """SQL: the (not cancelled) trip occupies its resources at some point of start..end."""
    return and_(
        func.upper(trip.status) != NON_OCCUPYING_STATUS,
        booking.departure_time < end,
        occupied_until(trip, booking) > start,
    )


def schedule_occupies(start: datetime, end: datetime):
    return and_(func.upper(Schedule.status) != NON_OCCUPYING_STATUS, Schedule.start_time < end, Schedule.end_time > start)


def ride_occupies(start: datetime, end: datetime):
    return and_(RideTrip.status != NON_OCCUPYING_STATUS, RideTrip.departure_time < end, RideTrip.arrival_time > start)


def trips_collide(trip_a, booking_a, trip_b, booking_b):
    """SQL: two (aliased) trips occupy their resources at the same time."""
    return and_(
        func.upper(trip_a.status) != NON_OCCUPYING_STATUS,
        func.upper(trip_b.status) != NON_OCCUPYING_STATUS,
        booking_a.departure_time < occupied_until(trip_b, booking_b),
        booking_b.departure_time < occupied_until(trip_a, booking_a),
    )


def find_conflicts(
    db: Session,
    *,
    vehicle_id: Optional[UUID],
    driver_id: Optional[UUID],
    start: datetime,
    end: datetime,
    exclude_trip_ids: Iterable[UUID] = (),
    exclude_schedule_ids: Iterable[UUID] = (),
    exclude_schedules_of_trip_ids: Iterable[UUID] = (),
    exclude_ride_trip_ids: Iterable[UUID] = (),
) -> list[str]:
    """Human-readable descriptions of trips/schedules that overlap the window.

    exclude_trip_ids: trips not counted (the trip being written, or the trip a
        schedule being written is linked to).
    exclude_schedule_ids: schedules not counted (the schedule being written).
    exclude_schedules_of_trip_ids: schedules linked to these trips are not
        counted (D-03: a trip does not conflict with its own schedules).
    """
    exclude = [t for t in exclude_trip_ids if t]
    exclude_schedules = [s for s in exclude_schedule_ids if s]
    exclude_linked = [t for t in exclude_schedules_of_trip_ids if t]
    resource_filters_trip = []
    resource_filters_schedule = []
    if vehicle_id:
        resource_filters_trip.append(Trip.vehicle_id == vehicle_id)
        resource_filters_schedule.append(Schedule.vehicle_id == vehicle_id)
    if driver_id:
        resource_filters_trip.append(Trip.driver_id == driver_id)
        resource_filters_schedule.append(Schedule.driver_id == driver_id)
    if not resource_filters_trip:
        return []

    trip_query = (
        db.query(Trip, Booking, Vehicle.license_plate)
        .join(Booking, Trip.booking_id == Booking.id)
        .join(Vehicle, Trip.vehicle_id == Vehicle.id)
        .filter(or_(*resource_filters_trip))
        .filter(trip_occupies(start, end))
        .order_by(Booking.departure_time)
    )
    if exclude:
        trip_query = trip_query.filter(Trip.id.notin_(exclude))

    schedule_query = (
        db.query(Schedule.id, Schedule.vehicle_id, Schedule.driver_id, Schedule.start_time, Schedule.end_time)
        .filter(or_(*resource_filters_schedule))
        .filter(schedule_occupies(start, end))
    )
    if exclude_schedules:
        schedule_query = schedule_query.filter(Schedule.id.notin_(exclude_schedules))
    if exclude_linked:
        # NULL trip_id must stay included: NOT IN alone would drop those rows.
        schedule_query = schedule_query.filter(
            or_(Schedule.trip_id.is_(None), Schedule.trip_id.notin_(exclude_linked))
        )

    ride_filters = []
    if vehicle_id:
        ride_filters.append(RideTrip.vehicle_id == vehicle_id)
    if driver_id:
        ride_filters.append(RideTrip.driver_id == driver_id)
    ride_query = (
        db.query(RideTrip.id, RideTrip.vehicle_id, RideTrip.driver_id, RideTrip.departure_time,
                 RideTrip.arrival_time, Vehicle.license_plate)
        .join(Vehicle, RideTrip.vehicle_id == Vehicle.id)
        .filter(or_(*ride_filters))
        .filter(ride_occupies(start, end))
    )
    exclude_rides = [r for r in exclude_ride_trip_ids if r]
    if exclude_rides:
        ride_query = ride_query.filter(RideTrip.id.notin_(exclude_rides))

    messages: list[str] = []
    for ride_id, v_id, d_id, r_start, r_end, plate in ride_query.all():
        who = _who(v_id == vehicle_id, d_id == driver_id, plate)
        messages.append(f"{who} đã có chuyến đi chung {_code(ride_id)} từ {_fmt(r_start)} đến {_fmt(r_end)}")
    for trip, booking, plate in trip_query.all():
        who = _who(trip.vehicle_id == vehicle_id, trip.driver_id == driver_id, plate)
        found = f"{who} đã có chuyến {_code(trip.id)} từ {_fmt(booking.departure_time)}"
        if booking.return_time is not None and booking.return_time > booking.departure_time:
            messages.append(f"{found} đến {_fmt(booking.return_time)}")
        elif is_finished(trip.status):
            messages.append(f"{found} đến {_fmt(trip.actual_end)}")
        else:
            messages.append(f"{found} chưa có giờ kết thúc dự kiến, hãy bổ sung giờ về cho đơn {_code(booking.id)}")
    for schedule_id, v_id, d_id, s_start, s_end in schedule_query.all():
        who = _who(v_id == vehicle_id, d_id == driver_id, None)
        messages.append(f"{who} đã có lịch {_code(schedule_id)} từ {_fmt(s_start)} đến {_fmt(s_end)}")
    return messages


def ensure_no_conflict(
    db: Session,
    *,
    vehicle_id: Optional[UUID],
    driver_id: Optional[UUID],
    start: datetime,
    end: datetime,
    exclude_trip_ids: Iterable[UUID] = (),
    exclude_schedule_ids: Iterable[UUID] = (),
    exclude_schedules_of_trip_ids: Iterable[UUID] = (),
    exclude_ride_trip_ids: Iterable[UUID] = (),
) -> None:
    conflicts = find_conflicts(
        db,
        vehicle_id=vehicle_id,
        driver_id=driver_id,
        start=start,
        end=end,
        exclude_trip_ids=exclude_trip_ids,
        exclude_schedule_ids=exclude_schedule_ids,
        exclude_schedules_of_trip_ids=exclude_schedules_of_trip_ids,
        exclude_ride_trip_ids=exclude_ride_trip_ids,
    )
    if conflicts:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Trùng giờ: " + "; ".join(conflicts) + " (giờ Việt Nam)",
        )


def _who(vehicle_match: bool, driver_match: bool, plate: Optional[str]) -> str:
    vehicle_label = f"Xe {plate}" if plate else "Xe"
    if vehicle_match and driver_match:
        return f"{vehicle_label} và tài xế"
    return vehicle_label if vehicle_match else "Tài xế"


def _code(value: UUID) -> str:
    """The short code the screens show."""
    return f"#{str(value)[:8]}"


def _fmt(value: datetime) -> str:
    return value.astimezone(VN_TZ).strftime("%d/%m/%Y %H:%M")
