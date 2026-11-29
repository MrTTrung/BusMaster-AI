from datetime import date, datetime, time, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.schedule import Schedule
from app.models.user import User
from app.repositories.schedule import schedule_repo
from app.schemas.schedule import ScheduleCreate, ScheduleUpdate

MANAGEMENT_ROLES = frozenset({"ADMIN", "STAFF"})


def _day_bounds(day: date) -> tuple[datetime, datetime]:
    # Schedules are stored timezone-aware. The calendar day is interpreted in
    # UTC here because no business timezone rule has been confirmed.
    start = datetime.combine(day, time.min, tzinfo=timezone.utc)
    return start, start + timedelta(days=1)


class ScheduleService:
    def get_multi(
        self,
        db: Session,
        current_user: User,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        status: Optional[str] = None,
        vehicle_id: Optional[UUID] = None,
        driver_id: Optional[UUID] = None,
        trip_id: Optional[UUID] = None,
        day: Optional[date] = None,
    ):
        self._ensure_can_view(current_user)
        day_start = day_end = None
        if day is not None:
            day_start, day_end = _day_bounds(day)

        items = schedule_repo.get_multi(
            db,
            skip=skip,
            limit=limit,
            search=search,
            status=status,
            vehicle_id=vehicle_id,
            driver_id=driver_id,
            trip_id=trip_id,
            day_start=day_start,
            day_end=day_end,
        )
        total = schedule_repo.count(
            db,
            search=search,
            status=status,
            vehicle_id=vehicle_id,
            driver_id=driver_id,
            trip_id=trip_id,
            day_start=day_start,
            day_end=day_end,
        )
        return {"items": items, "total": total, "skip": skip, "limit": limit}

    def get(
        self, db: Session, schedule_id: UUID, current_user: User
    ) -> Schedule:
        self._ensure_can_view(current_user)
        schedule = schedule_repo.get(db, schedule_id)
        if not schedule:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Schedule not found",
            )
        return schedule

    def create(
        self, db: Session, schedule_in: ScheduleCreate, current_user: User
    ) -> Schedule:
        self._ensure_can_manage(current_user)
        self._ensure_links_exist(
            db,
            schedule_in.vehicle_id,
            schedule_in.driver_id,
            schedule_in.trip_id,
            schedule_in.booking_id,
        )

        # No overlap / rest-gap enforcement is performed here. The confirmed
        # need exists, but the occupancy status semantics, cancelled-schedule
        # handling, buffer rules and the DB enforcement technique are still
        # unconfirmed (DATABASE.md §4.3/§9, API_SPEC.md §5, OPEN Q6).
        return self._persist_create(db, schedule_in.model_dump())

    def update(
        self,
        db: Session,
        schedule_id: UUID,
        schedule_in: ScheduleUpdate,
        current_user: User,
    ) -> Schedule:
        self._ensure_can_manage(current_user)

        schedule = schedule_repo.get(db, schedule_id)
        if not schedule:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Schedule not found",
            )

        changes = schedule_in.model_dump(exclude_unset=True)
        self._ensure_links_exist(
            db,
            changes.get("vehicle_id"),
            changes.get("driver_id"),
            changes.get("trip_id"),
            changes.get("booking_id"),
        )
        self._validate_merged_window(schedule, changes)

        try:
            return schedule_repo.update(db, schedule, changes)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def update_status(
        self,
        db: Session,
        schedule_id: UUID,
        new_status: str,
        current_user: User,
    ) -> Schedule:
        self._ensure_can_manage(current_user)

        schedule = schedule_repo.get(db, schedule_id)
        if not schedule:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Schedule not found",
            )

        normalized = self._normalize_status(new_status)
        try:
            return schedule_repo.update(
                db, schedule, {"status": normalized}
            )
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def _persist_create(self, db: Session, obj_data: dict) -> Schedule:
        try:
            return schedule_repo.create(db, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    @staticmethod
    def _normalize_status(value: str) -> str:
        normalized = value.strip() if isinstance(value, str) else ""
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
        return normalized

    @staticmethod
    def _ensure_can_view(current_user: User) -> None:
        if current_user.role not in MANAGEMENT_ROLES:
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
        vehicle_id: Optional[UUID],
        driver_id: Optional[UUID],
        trip_id: Optional[UUID],
        booking_id: Optional[UUID],
    ) -> None:
        if vehicle_id is not None and not schedule_repo.get_vehicle(
            db, vehicle_id
        ):
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Vehicle not found",
            )
        if driver_id is not None and not schedule_repo.get_driver(
            db, driver_id
        ):
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Driver not found",
            )
        if trip_id is not None and not schedule_repo.get_trip(db, trip_id):
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Trip not found",
            )
        if booking_id is not None and not schedule_repo.get_booking(
            db, booking_id
        ):
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Booking not found",
            )

    @staticmethod
    def _validate_merged_window(schedule: Schedule, changes: dict) -> None:
        start_time = changes.get("start_time", schedule.start_time)
        end_time = changes.get("end_time", schedule.end_time)
        try:
            invalid = end_time <= start_time
        except TypeError as exc:
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "start_time and end_time must use the same timezone "
                    "awareness"
                ),
            ) from exc
        if invalid:
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="end_time must be later than start_time",
            )

    @staticmethod
    def _integrity_error(exc: IntegrityError) -> HTTPException:
        message = str(exc.orig).lower()
        for constraint, detail in (
            ("schedules_vehicle_id_fkey", "Vehicle not found"),
            ("schedules_driver_id_fkey", "Driver not found"),
            ("schedules_trip_id_fkey", "Trip not found"),
            ("schedules_booking_id_fkey", "Booking not found"),
        ):
            if constraint in message:
                return HTTPException(
                    status_code=http_status.HTTP_404_NOT_FOUND,
                    detail=detail,
                )
        return HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Schedule data conflicts with existing data",
        )


schedule_service = ScheduleService()
