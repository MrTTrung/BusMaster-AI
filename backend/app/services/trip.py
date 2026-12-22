from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.trip import Trip
from app.models.user import User
from app.repositories.trip import trip_repo
from app.schemas.trip import TripCreate, TripUpdate
from app.services.trip_guard import (
    booking_window,
    ensure_no_conflict,
    lock_resources,
    normalize_trip_status,
)

MANAGEMENT_ROLES = frozenset({"ADMIN", "STAFF"})
VIEW_ROLES = frozenset({"ADMIN", "STAFF", "DRIVER"})
DRIVER_ROLE = "DRIVER"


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
        # every other Trip writer (trip_guard). No buffer: OPEN Q6.
        obj_data = trip_in.model_dump()
        booking = trip_repo.get_booking(db, trip_in.booking_id)
        try:
            lock_resources(db, [trip_in.vehicle_id], [trip_in.driver_id])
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
            if {"booking_id", "vehicle_id", "driver_id"} & obj_data.keys():
                # The trip moves to another booking window or resource:
                # re-check overlap for the resulting assignment.
                vehicle_id = obj_data.get("vehicle_id", trip.vehicle_id)
                driver_id = obj_data.get("driver_id", trip.driver_id)
                booking = trip_repo.get_booking(db, obj_data.get("booking_id", trip.booking_id))
                lock_resources(db, [vehicle_id], [driver_id])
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
    ) -> Trip:
        self._ensure_can_manage(current_user)

        trip = trip_repo.get(db, trip_id)
        if not trip:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Trip not found",
            )

        # Allowed values are enforced (trip_guard.TRIP_STATUSES). Transitions
        # are not: the business has not decided them (INCIDENT recovery open).
        try:
            normalized = normalize_trip_status(new_status)
        except ValueError as exc:
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

        try:
            return trip_repo.update(db, trip, {"status": normalized})
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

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
