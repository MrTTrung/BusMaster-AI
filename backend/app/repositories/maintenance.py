from typing import List, Optional
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.maintenance import Maintenance
from app.models.vehicle import Vehicle


class MaintenanceRepository:
    def _apply_filters(
        self,
        query,
        vehicle_id: Optional[UUID],
    ):
        if vehicle_id is not None:
            query = query.filter(Maintenance.vehicle_id == vehicle_id)
        return query

    def get(
        self, db: Session, maintenance_id: UUID
    ) -> Optional[Maintenance]:
        return (
            db.query(Maintenance)
            .options(joinedload(Maintenance.vehicle))
            .filter(Maintenance.id == maintenance_id)
            .first()
        )

    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        vehicle_id: Optional[UUID] = None,
    ) -> List[Maintenance]:
        query = self._apply_filters(db.query(Maintenance), vehicle_id)
        return (
            query.order_by(
                Maintenance.start_date.desc(),
                Maintenance.created_at.desc(),
                Maintenance.id,
            )
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count(
        self,
        db: Session,
        vehicle_id: Optional[UUID] = None,
    ) -> int:
        return self._apply_filters(
            db.query(Maintenance), vehicle_id
        ).count()

    def get_vehicle(self, db: Session, vehicle_id: UUID) -> Optional[Vehicle]:
        return db.get(Vehicle, vehicle_id)

    def create(self, db: Session, obj_in: dict) -> Maintenance:
        db_obj = Maintenance(**obj_in)
        db.add(db_obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
        db.refresh(db_obj)
        return db_obj

    def update(
        self, db: Session, db_obj: Maintenance, obj_in: dict
    ) -> Maintenance:
        for field, value in obj_in.items():
            setattr(db_obj, field, value)
        db.add(db_obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
        db.refresh(db_obj)
        return db_obj


maintenance_repo = MaintenanceRepository()
