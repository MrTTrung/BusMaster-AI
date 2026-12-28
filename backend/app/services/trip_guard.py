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

Overlap rule (same as the TASK 17 availability rule, AGENTS.md §5):
- A trip occupies its booking's departure_time .. return_time (departure only
  when there is no return time). A schedule occupies start_time .. end_time.
- Two windows overlap when a.start <= b.end and a.end >= b.start.
- Rows whose status is CANCELLED do not occupy (trips and schedules).
- No buffer / rest gap is added: OPEN Q6 is not decided.
- Smart Mobility (SM-B4): a Shared Ride trip (ride_trips) occupies its vehicle
  and driver from departure_time to arrival_time unless CANCELLED. Charter and
  Shared Ride writes check each other through this one function.
"""

from __future__ import annotations

from datetime import datetime
from typing import Iterable, Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy import func, or_, text
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.mobility import RideTrip
from app.models.schedule import Schedule
from app.models.trip import Trip
from app.models.vehicle import Vehicle

TRIP_STATUSES: tuple[str, ...] = ("PLANNED", "STARTED", "ARRIVED_PICKUP", "COMPLETED", "INCIDENT", "CANCELLED")
INITIAL_TRIP_STATUS = "PLANNED"
NON_OCCUPYING_STATUS = "CANCELLED"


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


def lock_resources(db: Session, vehicle_ids: Iterable[UUID] = (), driver_ids: Iterable[UUID] = ()) -> None:
    """Transaction-level advisory locks, released at commit/rollback.

    Keys are sorted so every writer takes them in the same order (no deadlock).
    """
    keys = {f"vehicle:{v}" for v in vehicle_ids if v} | {f"driver:{d}" for d in driver_ids if d}
    for key in sorted(keys):
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": key})


def booking_window(departure: datetime, return_time: Optional[datetime]) -> tuple[datetime, datetime]:
    return departure, (return_time or departure)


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

    trip_end = func.coalesce(Booking.return_time, Booking.departure_time)
    trip_query = (
        db.query(Trip.id, Trip.vehicle_id, Trip.driver_id, Booking.departure_time, trip_end, Vehicle.license_plate)
        .join(Booking, Trip.booking_id == Booking.id)
        .join(Vehicle, Trip.vehicle_id == Vehicle.id)
        .filter(or_(*resource_filters_trip))
        .filter(func.upper(Trip.status) != NON_OCCUPYING_STATUS)
        .filter(Booking.departure_time <= end, trip_end >= start)
    )
    if exclude:
        trip_query = trip_query.filter(Trip.id.notin_(exclude))

    schedule_query = (
        db.query(Schedule.id, Schedule.vehicle_id, Schedule.driver_id, Schedule.start_time, Schedule.end_time)
        .filter(or_(*resource_filters_schedule))
        .filter(func.upper(Schedule.status) != NON_OCCUPYING_STATUS)
        .filter(Schedule.start_time <= end, Schedule.end_time >= start)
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
        .filter(RideTrip.status != NON_OCCUPYING_STATUS)
        .filter(RideTrip.departure_time <= end, RideTrip.arrival_time >= start)
    )
    exclude_rides = [r for r in exclude_ride_trip_ids if r]
    if exclude_rides:
        ride_query = ride_query.filter(RideTrip.id.notin_(exclude_rides))

    messages: list[str] = []
    for ride_id, v_id, d_id, r_start, r_end, plate in ride_query.all():
        who = _who(v_id == vehicle_id, d_id == driver_id, plate)
        messages.append(f"{who} đã có chuyến đi chung {ride_id} từ {_fmt(r_start)} đến {_fmt(r_end)}")
    for trip_id, v_id, d_id, t_start, t_end, plate in trip_query.all():
        who = _who(v_id == vehicle_id, d_id == driver_id, plate)
        messages.append(f"{who} đã có chuyến {trip_id} từ {_fmt(t_start)} đến {_fmt(t_end)}")
    for schedule_id, v_id, d_id, s_start, s_end in schedule_query.all():
        who = _who(v_id == vehicle_id, d_id == driver_id, None)
        messages.append(f"{who} đã có lịch {schedule_id} từ {_fmt(s_start)} đến {_fmt(s_end)}")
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
            detail="Trùng giờ: " + "; ".join(conflicts),
        )


def _who(vehicle_match: bool, driver_match: bool, plate: Optional[str]) -> str:
    vehicle_label = f"Xe {plate}" if plate else "Xe"
    if vehicle_match and driver_match:
        return f"{vehicle_label} và tài xế"
    return vehicle_label if vehicle_match else "Tài xế"


def _fmt(value: datetime) -> str:
    return value.isoformat() if value else "?"
