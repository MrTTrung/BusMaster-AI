from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.booking import Booking
from app.models.driver import Driver
from app.models.schedule import Schedule
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle


class ScheduleRepository:
    def _apply_filters(
        self,
        query,
        search: Optional[str],
        status: Optional[str],
        vehicle_id: Optional[UUID],
        driver_id: Optional[UUID],
        trip_id: Optional[UUID],
        day_start: Optional[datetime],
        day_end: Optional[datetime],
    ):
        if search:
            term = f"%{search.strip()}%"
            query = (
                query.outerjoin(Vehicle, Schedule.vehicle_id == Vehicle.id)
                .outerjoin(Driver, Schedule.driver_id == Driver.id)
                .outerjoin(User, Driver.user_id == User.id)
                .outerjoin(Booking, Schedule.booking_id == Booking.id)
                .filter(
                    or_(
                        Vehicle.license_plate.ilike(term),
                        User.full_name.ilike(term),
                        User.phone.ilike(term),
                        Booking.pickup_address.ilike(term),
                        Booking.destination.ilike(term),
                    )
                )
            )
        if status:
            query = query.filter(
                Schedule.status.ilike(status.strip())
            )
        if vehicle_id is not None:
            query = query.filter(Schedule.vehicle_id == vehicle_id)
        if driver_id is not None:
            query = query.filter(Schedule.driver_id == driver_id)
        if trip_id is not None:
            query = query.filter(Schedule.trip_id == trip_id)
        if day_start is not None:
            query = query.filter(Schedule.start_time >= day_start)
        if day_end is not None:
            query = query.filter(Schedule.start_time < day_end)
        return query

    def get(self, db: Session, schedule_id: UUID) -> Optional[Schedule]:
        return (
            db.query(Schedule)
            .options(
                joinedload(Schedule.vehicle),
                joinedload(Schedule.driver).joinedload(Driver.user),
            )
            .filter(Schedule.id == schedule_id)
            .first()
        )

    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        status: Optional[str] = None,
        vehicle_id: Optional[UUID] = None,
        driver_id: Optional[UUID] = None,
        trip_id: Optional[UUID] = None,
        day_start: Optional[datetime] = None,
        day_end: Optional[datetime] = None,
    ) -> List[Schedule]:
        query = self._apply_filters(
            db.query(Schedule),
            search,
            status,
            vehicle_id,
            driver_id,
            trip_id,
            day_start,
            day_end,
        )
        return (
            query.options(
                joinedload(Schedule.vehicle),
                joinedload(Schedule.driver).joinedload(Driver.user),
            )
            .order_by(Schedule.start_time, Schedule.id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count(
        self,
        db: Session,
        search: Optional[str] = None,
        status: Optional[str] = None,
        vehicle_id: Optional[UUID] = None,
        driver_id: Optional[UUID] = None,
        trip_id: Optional[UUID] = None,
        day_start: Optional[datetime] = None,
        day_end: Optional[datetime] = None,
    ) -> int:
        return self._apply_filters(
            db.query(Schedule),
            search,
            status,
            vehicle_id,
            driver_id,
            trip_id,
            day_start,
            day_end,
        ).count()

    def get_vehicle(self, db: Session, vehicle_id: UUID) -> Optional[Vehicle]:
        return db.get(Vehicle, vehicle_id)

    def get_driver(self, db: Session, driver_id: UUID) -> Optional[Driver]:
        return db.get(Driver, driver_id)

    def get_trip(self, db: Session, trip_id: UUID) -> Optional[Trip]:
        return db.get(Trip, trip_id)

    def get_booking(self, db: Session, booking_id: UUID) -> Optional[Booking]:
        return db.get(Booking, booking_id)

    def create(self, db: Session, obj_in: dict) -> Schedule:
        db_obj = Schedule(**obj_in)
        db.add(db_obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
        db.refresh(db_obj)
        return db_obj

    def update(self, db: Session, db_obj: Schedule, obj_in: dict) -> Schedule:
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


schedule_repo = ScheduleRepository()
