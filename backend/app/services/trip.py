from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.trip import Trip
from app.models.user import User
from app.repositories.trip import trip_repo
from app.schemas.trip import TripCreate, TripUpdate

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

        # No conflict / overlap check is performed here. Schedule/occupancy
        # windows and buffer rules are not implemented (OPEN Q6), so claiming
        # conflict detection would be unsupported.
        obj_data = trip_in.model_dump()

        try:
            return trip_repo.create(db, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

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
            return trip_repo.update(db, trip, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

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

        # Trip status values and transitions are not finalized by the
        # business. Validate shape only; no invented list or workflow.
        normalized = new_status.strip()
        if not normalized:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail="Status must not be empty",
            )
        if len(normalized) > 20:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail="Status must be at most 20 characters",
            )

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
        if driver_id is not None and not trip_repo.get_driver(db, driver_id):
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Driver not found",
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
