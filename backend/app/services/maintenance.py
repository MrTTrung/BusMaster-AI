from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.maintenance import Maintenance
from app.repositories.maintenance import maintenance_repo
from app.schemas.maintenance import MaintenanceCreate, MaintenanceUpdate


class MaintenanceService:
    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        vehicle_id: Optional[UUID] = None,
    ):
        items = maintenance_repo.get_multi(
            db, skip=skip, limit=limit, vehicle_id=vehicle_id
        )
        total = maintenance_repo.count(db, vehicle_id=vehicle_id)
        return {"items": items, "total": total, "skip": skip, "limit": limit}

    def get_for_vehicle(
        self,
        db: Session,
        vehicle_id: UUID,
        skip: int = 0,
        limit: int = 100,
    ):
        self._ensure_vehicle_exists(db, vehicle_id)
        return self.get_multi(
            db, skip=skip, limit=limit, vehicle_id=vehicle_id
        )

    def get(self, db: Session, maintenance_id: UUID) -> Maintenance:
        record = maintenance_repo.get(db, maintenance_id)
        if not record:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Maintenance record not found",
            )
        return record

    def create(
        self,
        db: Session,
        vehicle_id: UUID,
        maintenance_in: MaintenanceCreate,
    ) -> Maintenance:
        self._ensure_vehicle_exists(db, vehicle_id)
        obj_data = maintenance_in.model_dump()
        obj_data["vehicle_id"] = vehicle_id
        try:
            return maintenance_repo.create(db, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def update(
        self,
        db: Session,
        maintenance_id: UUID,
        maintenance_in: MaintenanceUpdate,
    ) -> Maintenance:
        record = self.get(db, maintenance_id)
        obj_data = maintenance_in.model_dump(exclude_unset=True)

        # Validate the merged dates because an update may change only one end.
        start_date = obj_data.get("start_date", record.start_date)
        end_date = obj_data.get("end_date", record.end_date)
        if end_date < start_date:
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="end_date must not be earlier than start_date",
            )

        try:
            return maintenance_repo.update(db, record, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    @staticmethod
    def _ensure_vehicle_exists(db: Session, vehicle_id: UUID) -> None:
        if not maintenance_repo.get_vehicle(db, vehicle_id):
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Vehicle not found",
            )

    @staticmethod
    def _integrity_error(exc: IntegrityError) -> HTTPException:
        message = str(exc.orig).lower()
        if "maintenance_vehicle_id_fkey" in message:
            return HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Vehicle not found",
            )
        if "ck_maintenance_" in message:
            return HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Maintenance data violates a database rule",
            )
        return HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Maintenance data conflicts with existing data",
        )


maintenance_service = MaintenanceService()
