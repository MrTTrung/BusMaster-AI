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
from app.services.charter_states import ensure_accepts_schedule
from app.services.trip_guard import ensure_no_conflict, is_occupying, lock_resources

MANAGEMENT_ROLES = frozenset({"ADMIN", "STAFF"})
# Fields whose change can create or remove an overlap (trip_id changes which
# trip is excluded as "own trip").
_GUARDED_FIELDS = frozenset({"vehicle_id", "driver_id", "start_time", "end_time", "trip_id"})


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

        # Module 7.1 (D-01/D-02): same overlap guard and advisory locks as
        # every Trip writer. A schedule created as CANCELLED occupies nothing
        # and is not checked. No buffer is added (OPEN Q6).
        obj_data = schedule_in.model_dump()
        try:
            if is_occupying(obj_data["status"]):
                lock_resources(db, [obj_data["vehicle_id"]], [obj_data["driver_id"]])
                ensure_accepts_schedule(db, obj_data["booking_id"], obj_data["trip_id"])
                self._ensure_no_conflict(
                    db,
                    vehicle_id=obj_data["vehicle_id"],
                    driver_id=obj_data["driver_id"],
                    start=obj_data["start_time"],
                    end=obj_data["end_time"],
                    schedule_id=None,
                    trip_id=obj_data["trip_id"],
                )
            return self._persist_create(db, obj_data)
        except Exception:
            db.rollback()  # releases the advisory locks
            raise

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
            if _GUARDED_FIELDS & changes.keys():
                # Lock the current and the new resources, so this write is
                # serialised with any other writer touching either of them
                # (including a concurrent PATCH that re-activates this row),
                # then re-read the row and check the merged result.
                lock_resources(
                    db,
                    [schedule.vehicle_id, changes.get("vehicle_id")],
                    [schedule.driver_id, changes.get("driver_id")],
                )
                db.refresh(schedule)
                self._validate_merged_window(schedule, changes)
                if is_occupying(schedule.status):
                    self._ensure_no_conflict(
                        db,
                        vehicle_id=changes.get("vehicle_id", schedule.vehicle_id),
                        driver_id=changes.get("driver_id", schedule.driver_id),
                        start=changes.get("start_time", schedule.start_time),
                        end=changes.get("end_time", schedule.end_time),
                        schedule_id=schedule.id,
                        trip_id=changes["trip_id"] if "trip_id" in changes else schedule.trip_id,
                    )
            if {"booking_id", "trip_id"} & changes.keys() and is_occupying(schedule.status):
                ensure_accepts_schedule(
                    db,
                    changes.get("booking_id", schedule.booking_id),
                    changes.get("trip_id", schedule.trip_id),
                )
            return schedule_repo.update(db, schedule, changes)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc
        except Exception:
            db.rollback()  # releases the advisory locks
            raise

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
            if is_occupying(normalized):
                # Leaving CANCELLED makes the row occupy again: re-run the
                # guard. Lock first and re-read so the decision uses the
                # latest committed status and window. Moving to CANCELLED, or
                # between two non-cancelled values, is not re-checked (the
                # window does not change; no transition rules exist).
                lock_resources(db, [schedule.vehicle_id], [schedule.driver_id])
                db.refresh(schedule)
                if not is_occupying(schedule.status):
                    ensure_accepts_schedule(db, schedule.booking_id, schedule.trip_id)
                    self._ensure_no_conflict(
                        db,
                        vehicle_id=schedule.vehicle_id,
                        driver_id=schedule.driver_id,
                        start=schedule.start_time,
                        end=schedule.end_time,
                        schedule_id=schedule.id,
                        trip_id=schedule.trip_id,
                    )
            return schedule_repo.update(
                db, schedule, {"status": normalized}
            )
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc
        except Exception:
            db.rollback()  # releases the advisory locks
            raise

    @staticmethod
    def _ensure_no_conflict(
        db: Session,
        *,
        vehicle_id: UUID,
        driver_id: UUID,
        start: datetime,
        end: datetime,
        schedule_id: Optional[UUID],
        trip_id: Optional[UUID],
    ) -> None:
        # The schedule itself and the trip it is linked to (D-03) are not a
        # conflict. Other schedules of that trip are still checked.
        ensure_no_conflict(
            db,
            vehicle_id=vehicle_id,
            driver_id=driver_id,
            start=start,
            end=end,
            exclude_trip_ids=[trip_id] if trip_id else [],
            exclude_schedule_ids=[schedule_id] if schedule_id else [],
        )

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
