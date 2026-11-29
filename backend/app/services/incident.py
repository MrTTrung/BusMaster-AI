from datetime import datetime, timezone
from typing import Optional, get_args
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.trip import Trip
from app.models.user import User
from app.repositories.incident import incident_repo
from app.schemas.incident import (
    IncidentCategory,
    IncidentCreate,
    IncidentType,
    IncidentUpdate,
    TripIncidentCreate,
)

ALLOWED_TYPES = frozenset(get_args(IncidentType))
ALLOWED_CATEGORIES = frozenset(get_args(IncidentCategory))
DRIVER_ROLE = "DRIVER"
MANAGEMENT_ROLES = frozenset({"ADMIN", "STAFF"})


class IncidentService:
    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        incident_type: Optional[str] = None,
        category: Optional[str] = None,
        vehicle_id: Optional[UUID] = None,
        driver_id: Optional[UUID] = None,
        trip_id: Optional[UUID] = None,
        schedule_id: Optional[UUID] = None,
    ):
        incident_type = self._validate_filter(
            "incident_type", incident_type, ALLOWED_TYPES
        )
        category = self._validate_filter(
            "category", category, ALLOWED_CATEGORIES
        )
        items = incident_repo.get_multi(
            db,
            skip=skip,
            limit=limit,
            search=search,
            incident_type=incident_type,
            category=category,
            vehicle_id=vehicle_id,
            driver_id=driver_id,
            trip_id=trip_id,
            schedule_id=schedule_id,
        )
        total = incident_repo.count(
            db,
            search=search,
            incident_type=incident_type,
            category=category,
            vehicle_id=vehicle_id,
            driver_id=driver_id,
            trip_id=trip_id,
            schedule_id=schedule_id,
        )
        return {"items": items, "total": total, "skip": skip, "limit": limit}

    def get(self, db: Session, incident_id: UUID) -> Incident:
        incident = incident_repo.get(db, incident_id)
        if not incident:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Incident not found",
            )
        return incident

    def create(
        self, db: Session, incident_in: IncidentCreate
    ) -> Incident:
        obj_data = incident_in.model_dump()
        self._ensure_links_exist(
            db,
            vehicle_id=obj_data.get("vehicle_id"),
            driver_id=obj_data.get("driver_id"),
            trip_id=obj_data.get("trip_id"),
            schedule_id=obj_data.get("schedule_id"),
        )
        if obj_data.get("occurred_at") is None:
            obj_data["occurred_at"] = datetime.now(timezone.utc)
        try:
            return incident_repo.create(db, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def create_for_trip(
        self,
        db: Session,
        trip_id: UUID,
        incident_in: TripIncidentCreate,
        current_user: User,
    ) -> Incident:
        trip = incident_repo.get_trip(db, trip_id)
        if not trip:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Trip not found",
            )
        self._ensure_can_report_for_trip(db, current_user, trip)

        obj_data = incident_in.model_dump()
        if obj_data.get("occurred_at") is None:
            obj_data["occurred_at"] = datetime.now(timezone.utc)
        obj_data.update(
            {
                "trip_id": trip.id,
                "vehicle_id": trip.vehicle_id,
                "driver_id": trip.driver_id,
            }
        )
        try:
            return incident_repo.create(db, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def update(
        self, db: Session, incident_id: UUID, incident_in: IncidentUpdate
    ) -> Incident:
        incident = self.get(db, incident_id)
        obj_data = incident_in.model_dump(exclude_unset=True)
        self._ensure_links_exist(
            db,
            vehicle_id=obj_data.get("vehicle_id"),
            driver_id=obj_data.get("driver_id"),
            trip_id=obj_data.get("trip_id"),
            schedule_id=obj_data.get("schedule_id"),
        )
        try:
            return incident_repo.update(db, incident, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    @staticmethod
    def _validate_filter(
        field: str, value: Optional[str], allowed: frozenset[str]
    ) -> Optional[str]:
        if value is None:
            return None
        normalized = value.strip().upper()
        if normalized not in allowed:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Invalid {field}. Allowed: {sorted(allowed)}"
                ),
            )
        return normalized

    @staticmethod
    def _ensure_can_report_for_trip(
        db: Session, current_user: User, trip: Trip
    ) -> None:
        if current_user.role == DRIVER_ROLE:
            driver = incident_repo.get_driver_by_user_id(db, current_user.id)
            if not driver or trip.driver_id != driver.id:
                raise HTTPException(
                    status_code=http_status.HTTP_403_FORBIDDEN,
                    detail="You do not have access to this trip",
                )
            return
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
        schedule_id: Optional[UUID],
    ) -> None:
        if vehicle_id is not None and not incident_repo.get_vehicle(
            db, vehicle_id
        ):
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Vehicle not found",
            )
        if driver_id is not None and not incident_repo.get_driver(
            db, driver_id
        ):
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Driver not found",
            )
        if trip_id is not None and not incident_repo.get_trip(db, trip_id):
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Trip not found",
            )
        if schedule_id is not None and not incident_repo.get_schedule(
            db, schedule_id
        ):
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Schedule not found",
            )

    @staticmethod
    def _integrity_error(exc: IntegrityError) -> HTTPException:
        message = str(exc.orig).lower()
        for constraint, detail in (
            ("incidents_vehicle_id_fkey", "Vehicle not found"),
            ("incidents_driver_id_fkey", "Driver not found"),
            ("incidents_trip_id_fkey", "Trip not found"),
            ("incidents_schedule_id_fkey", "Schedule not found"),
        ):
            if constraint in message:
                return HTTPException(
                    status_code=http_status.HTTP_404_NOT_FOUND,
                    detail=detail,
                )
        if "ck_incidents_" in message:
            return HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Incident data violates a database rule",
            )
        return HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Incident data conflicts with existing data",
        )


incident_service = IncidentService()
