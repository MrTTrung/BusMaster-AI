from typing import List, Optional
from uuid import UUID

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.driver import Driver
from app.models.incident import Incident
from app.models.schedule import Schedule
from app.models.trip import Trip
from app.models.vehicle import Vehicle


class IncidentRepository:
    def _apply_filters(
        self,
        query,
        search: Optional[str],
        incident_type: Optional[str],
        category: Optional[str],
        vehicle_id: Optional[UUID],
        driver_id: Optional[UUID],
        trip_id: Optional[UUID],
        schedule_id: Optional[UUID],
    ):
        if search:
            term = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    Incident.description.ilike(term),
                    Incident.incident_type.ilike(term),
                    Incident.category.ilike(term),
                )
            )
        if incident_type:
            query = query.filter(
                func.upper(Incident.incident_type)
                == incident_type.strip().upper()
            )
        if category:
            query = query.filter(
                func.upper(Incident.category) == category.strip().upper()
            )
        if vehicle_id is not None:
            query = query.filter(Incident.vehicle_id == vehicle_id)
        if driver_id is not None:
            query = query.filter(Incident.driver_id == driver_id)
        if trip_id is not None:
            query = query.filter(Incident.trip_id == trip_id)
        if schedule_id is not None:
            query = query.filter(Incident.schedule_id == schedule_id)
        return query

    def get(self, db: Session, incident_id: UUID) -> Optional[Incident]:
        return (
            db.query(Incident)
            .options(
                joinedload(Incident.vehicle),
                joinedload(Incident.driver),
                joinedload(Incident.trip),
                joinedload(Incident.schedule),
            )
            .filter(Incident.id == incident_id)
            .first()
        )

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
    ) -> List[Incident]:
        query = self._apply_filters(
            db.query(Incident),
            search,
            incident_type,
            category,
            vehicle_id,
            driver_id,
            trip_id,
            schedule_id,
        )
        return (
            query.order_by(
                Incident.occurred_at.desc(),
                Incident.created_at.desc(),
                Incident.id,
            )
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count(
        self,
        db: Session,
        search: Optional[str] = None,
        incident_type: Optional[str] = None,
        category: Optional[str] = None,
        vehicle_id: Optional[UUID] = None,
        driver_id: Optional[UUID] = None,
        trip_id: Optional[UUID] = None,
        schedule_id: Optional[UUID] = None,
    ) -> int:
        return self._apply_filters(
            db.query(Incident),
            search,
            incident_type,
            category,
            vehicle_id,
            driver_id,
            trip_id,
            schedule_id,
        ).count()

    def get_vehicle(self, db: Session, vehicle_id: UUID) -> Optional[Vehicle]:
        return db.get(Vehicle, vehicle_id)

    def get_driver(self, db: Session, driver_id: UUID) -> Optional[Driver]:
        return db.get(Driver, driver_id)

    def get_driver_by_user_id(
        self, db: Session, user_id: UUID
    ) -> Optional[Driver]:
        return db.query(Driver).filter(Driver.user_id == user_id).first()

    def get_trip(self, db: Session, trip_id: UUID) -> Optional[Trip]:
        return db.get(Trip, trip_id)

    def get_schedule(self, db: Session, schedule_id: UUID) -> Optional[Schedule]:
        return db.get(Schedule, schedule_id)

    def create(self, db: Session, obj_in: dict) -> Incident:
        db_obj = Incident(**obj_in)
        db.add(db_obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
        db.refresh(db_obj)
        return db_obj

    def update(
        self, db: Session, db_obj: Incident, obj_in: dict
    ) -> Incident:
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


incident_repo = IncidentRepository()
