from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.schedule import Schedule
from app.models.trip import Trip
from app.models.user import User
from app.repositories.trip import trip_repo
from app.schemas.trip import TripCreate, TripUpdate
from app.services import audit, charter_states
from app.services.trip_guard import (
    LOCK_ATTEMPTS,
    NON_OCCUPYING_STATUS,
    booking_window,
    changed_meanwhile,
    ensure_no_conflict,
    is_finished,
    lock_resources,
    normalize_trip_status,
)

MANAGEMENT_ROLES = frozenset({"ADMIN", "STAFF"})
VIEW_ROLES = frozenset({"ADMIN", "STAFF", "DRIVER"})
DRIVER_ROLE = "DRIVER"

# D-10: a trip is called off before it runs, or after an incident. A running
# vehicle is not free, so STARTED / ARRIVED_PICKUP must be corrected first.
CANCELLABLE_TRIP_STATUSES = frozenset({"PLANNED", "INCIDENT"})
# What proves that a completed booking was really run.
_EVIDENCE_FIELDS = frozenset({"booking_id", "vehicle_id", "driver_id", "actual_start", "actual_end"})
TRIP_CANCEL_REASON = "A reason is required to cancel a trip"
TRIP_IS_CANCELLED = "A CANCELLED trip cannot be changed; create a new trip"
TRIP_IS_EVIDENCE = "This trip proves a completed booking and cannot be changed"
BOOKING_CLOSED = "The booking is closed: its trip can only be cancelled"


class TripService:
    def get_multi(
        self,
        db: Session,
        current_user: User,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        status: Optional[str] = None,
        booking_id: Optional[UUID] = None,
        vehicle_id: Optional[UUID] = None,
        driver_id: Optional[UUID] = None,
    ):
        scoped_driver_id: Optional[UUID] = None
        if current_user.role == DRIVER_ROLE:
            driver = trip_repo.get_driver_by_user_id(db, current_user.id)
            if not driver:
                # The driver account has no driver profile, so it has no
                # assigned trips. Returning an empty page avoids exposing data.
                return {
                    "items": [],
                    "total": 0,
                    "skip": skip,
                    "limit": limit,
                }
            scoped_driver_id = driver.id
        elif current_user.role not in MANAGEMENT_ROLES:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

        # A driver can never widen the scope through the driver_id query
        # parameter; their own profile always wins.
        effective_driver_id = (
            scoped_driver_id if scoped_driver_id is not None else driver_id
        )

        items = trip_repo.get_multi(
            db,
            skip=skip,
            limit=limit,
            search=search,
            status=status,
            booking_id=booking_id,
            vehicle_id=vehicle_id,
            driver_id=effective_driver_id,
        )
        total = trip_repo.count(
            db,
            search=search,
            status=status,
            booking_id=booking_id,
            vehicle_id=vehicle_id,
            driver_id=effective_driver_id,
        )
        return {"items": items, "total": total, "skip": skip, "limit": limit}

    def get(self, db: Session, trip_id: UUID, current_user: User) -> Trip:
        trip = trip_repo.get(db, trip_id)
        if not trip:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Trip not found",
            )
        self._ensure_can_view(db, current_user, trip)
        return trip

    def get_stops(self, db: Session, trip_id: UUID, current_user: User):
        # Reuse the scoped trip lookup so a driver cannot read stops of a trip
        # assigned to another driver.
        self.get(db, trip_id, current_user)
        return trip_repo.get_stops(db, trip_id)

    def create(
        self, db: Session, trip_in: TripCreate, current_user: User
    ) -> Trip:
        self._ensure_can_manage(current_user)
        self._ensure_links_exist(
            db,
            trip_in.booking_id,
            trip_in.vehicle_id,
            trip_in.driver_id,
        )

        # Vehicle/driver overlap is checked under advisory locks shared with
        # every other Trip writer (trip_guard). No buffer: OPEN Q6. The
        # booking must say when the vehicle and driver are free again.
        obj_data = trip_in.model_dump()
        try:
            lock_resources(db, [trip_in.vehicle_id], [trip_in.driver_id])
            # Locked, so the booking cannot be closed while its trip is created.
            booking = charter_states.lock_booking(db, trip_in.booking_id)
            charter_states.ensure_accepts_trip(booking)
            start, end = booking_window(booking.departure_time, booking.return_time)
            ensure_no_conflict(
                db,
                vehicle_id=trip_in.vehicle_id,
                driver_id=trip_in.driver_id,
                start=start,
                end=end,
            )
            return trip_repo.create(db, obj_data)
        except IntegrityError as exc:
            db.rollback()
            raise self._integrity_error(exc) from exc
        except Exception:
            db.rollback()  # releases the advisory locks
            raise

    def update(
        self,
        db: Session,
        trip_id: UUID,
        trip_in: TripUpdate,
        current_user: User,
    ) -> Trip:
        self._ensure_can_manage(current_user)

        trip = trip_repo.get(db, trip_id)
        if not trip:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Trip not found",
            )

        obj_data = trip_in.model_dump(exclude_unset=True)
        self._ensure_links_exist(
            db,
            obj_data.get("booking_id"),
            obj_data.get("vehicle_id"),
            obj_data.get("driver_id"),
        )
        self._validate_updated_times(trip, obj_data)

        try:
            if _EVIDENCE_FIELDS & obj_data.keys():
                locked = self._lock_for_update(db, trip, obj_data)
                new_booking_id = obj_data.get("booking_id", trip.booking_id)
                self._validate_updated_times(trip, obj_data)
                self._ensure_editable(trip, locked[trip.booking_id])
                if new_booking_id != trip.booking_id:
                    charter_states.ensure_accepts_trip(locked[new_booking_id])
            if {"booking_id", "vehicle_id", "driver_id"} & obj_data.keys():
                # The trip moves to another booking window or resource:
                # re-check overlap for the resulting assignment.
                vehicle_id = obj_data.get("vehicle_id", trip.vehicle_id)
                driver_id = obj_data.get("driver_id", trip.driver_id)
                booking = locked[new_booking_id]
                start, end = booking_window(booking.departure_time, booking.return_time)
                ensure_no_conflict(
                    db,
                    vehicle_id=vehicle_id,
                    driver_id=driver_id,
                    start=start,
                    end=end,
                    exclude_trip_ids=[trip.id],
                    # D-03: schedules linked to this trip are not a conflict.
                    exclude_schedules_of_trip_ids=[trip.id],
                )
            return trip_repo.update(db, trip, obj_data)
        except IntegrityError as exc:
            db.rollback()
            raise self._integrity_error(exc) from exc
        except Exception:
            db.rollback()
            raise

    def update_status(
        self,
        db: Session,
        trip_id: UUID,
        new_status: str,
        current_user: User,
        reason: Optional[str] = None,
    ) -> Trip:
        self._ensure_can_manage(current_user)

        trip = trip_repo.get(db, trip_id)
        if not trip:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Trip not found",
            )

        # Allowed values are enforced (trip_guard.TRIP_STATUSES). Apart from
        # CANCELLED (D-10) the order is not: INCIDENT recovery is still open.
        try:
            normalized = normalize_trip_status(new_status)
        except ValueError as exc:
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

        try:
            booking = charter_states.lock_booking(db, trip.booking_id)
            db.refresh(trip, with_for_update={"key_share": True, "of": Trip})
            current = charter_states.canonical(trip.status)
            if normalized == current:
                db.rollback()
                return trip_repo.get(db, trip_id)
            self._ensure_editable(trip, booking)
            cancelling = normalized == NON_OCCUPYING_STATUS
            if not cancelling and charter_states.canonical(booking.status) in charter_states.NOT_PROCEEDING:
                raise charter_states.conflict(BOOKING_CLOSED)
            if cancelling:
                if current not in CANCELLABLE_TRIP_STATUSES:
                    raise charter_states.conflict(f"A {current} trip cannot be cancelled")
                if not reason:
                    raise charter_states.unprocessable(TRIP_CANCEL_REASON)
                self._cancel_linked_schedules(db, trip, current_user)
            elif is_finished(current):
                # Reopened, it occupies its window again: that window must be known.
                booking_window(booking.departure_time, booking.return_time)
            audit.stage(
                db, current_user, "trip.status_change", target=trip,
                before={"status": trip.status}, after={"status": normalized},
                booking_id=trip.booking_id, **({"reason": reason} if reason else {}),
            )
            return trip_repo.update(db, trip, {"status": normalized})
        except IntegrityError as exc:
            db.rollback()
            raise self._integrity_error(exc) from exc
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def _lock_for_update(db: Session, trip: Trip, changes: dict) -> dict:
        """Lock what the trip uses now and after the change, then re-read it.

        Another writer may have reassigned the trip while this one waited. The
        locks would then be on the wrong rows, and taking more of them now
        would break the lock order, so the transaction starts again.
        """
        for _ in range(LOCK_ATTEMPTS):
            vehicles = {trip.vehicle_id, changes.get("vehicle_id")}
            drivers = {trip.driver_id, changes.get("driver_id")}
            booking_ids = {trip.booking_id, changes.get("booking_id", trip.booking_id)}
            lock_resources(db, vehicles, drivers)
            locked = {bid: charter_states.lock_booking(db, bid) for bid in sorted(booking_ids)}
            db.refresh(trip)
            if trip.vehicle_id in vehicles and trip.driver_id in drivers and trip.booking_id in booking_ids:
                return locked
            db.rollback()
        raise changed_meanwhile()

    @staticmethod
    def _ensure_editable(trip: Trip, booking) -> None:
        if charter_states.canonical(trip.status) == NON_OCCUPYING_STATUS:
            raise charter_states.conflict(TRIP_IS_CANCELLED)
        if (
            charter_states.canonical(booking.status) == charter_states.COMPLETED
            and charter_states.canonical(trip.status) == "COMPLETED"
        ):
            raise charter_states.conflict(TRIP_IS_EVIDENCE)

    @staticmethod
    def _cancel_linked_schedules(db: Session, trip: Trip, current_user: User) -> None:
        """A schedule linked to a trip is the same occupancy (D-03), so it is
        released with it. Otherwise the vehicle and driver would stay blocked."""
        schedules = (
            db.query(Schedule)
            .filter(Schedule.trip_id == trip.id, func.upper(Schedule.status) != NON_OCCUPYING_STATUS)
            .populate_existing().with_for_update(key_share=True).all()
        )
        for schedule in schedules:
            audit.stage(
                db, current_user, "schedule.status_change", target=schedule,
                before={"status": schedule.status}, after={"status": NON_OCCUPYING_STATUS},
                cancelled_with_trip=trip.id,
            )
            schedule.status = NON_OCCUPYING_STATUS

    def _ensure_can_view(
        self, db: Session, current_user: User, trip: Trip
    ) -> None:
        if current_user.role == DRIVER_ROLE:
            driver = trip_repo.get_driver_by_user_id(db, current_user.id)
            if not driver or trip.driver_id != driver.id:
                raise HTTPException(
                    status_code=http_status.HTTP_403_FORBIDDEN,
                    detail="You do not have access to this trip",
                )
        elif current_user.role not in MANAGEMENT_ROLES:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

    @staticmethod
    def _ensure_can_manage(current_user: User) -> None:
        if current_user.role not in MANAGEMENT_ROLES:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

    @staticmethod
    def _ensure_links_exist(
        db: Session,
        booking_id: Optional[UUID],
        vehicle_id: Optional[UUID],
        driver_id: Optional[UUID],
    ) -> None:
        if booking_id is not None and not trip_repo.get_booking(
            db, booking_id
        ):
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Booking not found",
            )
        if vehicle_id is not None and not trip_repo.get_vehicle(
            db, vehicle_id
        ):
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Vehicle not found",
            )
        if driver_id is not None:
            driver = trip_repo.get_driver(db, driver_id)
            if not driver:
                raise HTTPException(
                    status_code=http_status.HTTP_404_NOT_FOUND,
                    detail="Driver not found",
                )
            # TASK 21: a driver profile whose account is no longer DRIVER (role
            # changed by an ADMIN, profile kept for history) cannot be assigned.
            if driver.user is None or (driver.user.role or "").upper() != DRIVER_ROLE:
                raise HTTPException(
                    status_code=http_status.HTTP_409_CONFLICT,
                    detail="This driver profile belongs to an account that is no longer a DRIVER",
                )

    @staticmethod
    def _validate_updated_times(trip: Trip, changes: dict) -> None:
        actual_start = changes.get("actual_start", trip.actual_start)
        if "actual_end" in changes:
            actual_end = changes["actual_end"]
        else:
            actual_end = trip.actual_end
        if actual_start is None or actual_end is None:
            return
        try:
            invalid = actual_end < actual_start
        except TypeError as exc:
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "actual_start and actual_end must use the same timezone "
                    "awareness"
                ),
            ) from exc
        if invalid:
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="actual_end must not be earlier than actual_start",
            )

    @staticmethod
    def _integrity_error(exc: IntegrityError) -> HTTPException:
        message = str(exc.orig).lower()
        for constraint, detail in (
            ("trips_booking_id_fkey", "Booking not found"),
            ("trips_vehicle_id_fkey", "Vehicle not found"),
            ("trips_driver_id_fkey", "Driver not found"),
        ):
            if constraint in message:
                return HTTPException(
                    status_code=http_status.HTTP_404_NOT_FOUND,
                    detail=detail,
                )
        return HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Trip data conflicts with existing data",
        )


trip_service = TripService()
