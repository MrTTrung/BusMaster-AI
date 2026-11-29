from typing import List, Optional
from uuid import UUID

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.booking import Booking
from app.models.driver import Driver
from app.models.trip import Trip
from app.models.trip_stop import TripStop
from app.models.user import User
from app.models.vehicle import Vehicle


class TripRepository:
    def _apply_filters(
        self,
        query,
        search: Optional[str],
        status: Optional[str],
        booking_id: Optional[UUID],
        vehicle_id: Optional[UUID],
        driver_id: Optional[UUID],
    ):
        if search:
            term = f"%{search.strip()}%"
            query = (
                query.outerjoin(Booking, Trip.booking_id == Booking.id)
                .outerjoin(Vehicle, Trip.vehicle_id == Vehicle.id)
                .outerjoin(Driver, Trip.driver_id == Driver.id)
                .outerjoin(User, Driver.user_id == User.id)
                .filter(
                    or_(
                        Booking.pickup_address.ilike(term),
                        Booking.destination.ilike(term),
                        Vehicle.license_plate.ilike(term),
                        User.full_name.ilike(term),
                        User.phone.ilike(term),
                    )
                )
            )
        if status:
            query = query.filter(
                func.upper(Trip.status) == status.strip().upper()
            )
        if booking_id is not None:
            query = query.filter(Trip.booking_id == booking_id)
        if vehicle_id is not None:
            query = query.filter(Trip.vehicle_id == vehicle_id)
        if driver_id is not None:
            query = query.filter(Trip.driver_id == driver_id)
        return query

    def get(self, db: Session, trip_id: UUID) -> Optional[Trip]:
        return (
            db.query(Trip)
            .options(
                joinedload(Trip.booking),
                joinedload(Trip.vehicle),
                joinedload(Trip.driver).joinedload(Driver.user),
            )
            .filter(Trip.id == trip_id)
            .first()
        )

    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        status: Optional[str] = None,
        booking_id: Optional[UUID] = None,
        vehicle_id: Optional[UUID] = None,
        driver_id: Optional[UUID] = None,
    ) -> List[Trip]:
        query = self._apply_filters(
            db.query(Trip), search, status, booking_id, vehicle_id, driver_id
        )
        return (
            query.options(
                joinedload(Trip.booking),
                joinedload(Trip.vehicle),
                joinedload(Trip.driver).joinedload(Driver.user),
            )
            .order_by(Trip.created_at.desc(), Trip.id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count(
        self,
        db: Session,
        search: Optional[str] = None,
        status: Optional[str] = None,
        booking_id: Optional[UUID] = None,
        vehicle_id: Optional[UUID] = None,
        driver_id: Optional[UUID] = None,
    ) -> int:
        return self._apply_filters(
            db.query(Trip), search, status, booking_id, vehicle_id, driver_id
        ).count()

    def get_booking(self, db: Session, booking_id: UUID) -> Optional[Booking]:
        return db.get(Booking, booking_id)

    def get_vehicle(self, db: Session, vehicle_id: UUID) -> Optional[Vehicle]:
        return db.get(Vehicle, vehicle_id)

    def get_driver(self, db: Session, driver_id: UUID) -> Optional[Driver]:
        return db.get(Driver, driver_id)

    def get_driver_by_user_id(
        self, db: Session, user_id: UUID
    ) -> Optional[Driver]:
        return db.query(Driver).filter(Driver.user_id == user_id).first()

    def get_stops(self, db: Session, trip_id: UUID) -> List[TripStop]:
        return (
            db.query(TripStop)
            .filter(TripStop.trip_id == trip_id)
            .order_by(TripStop.stop_order, TripStop.id)
            .all()
        )

    def create(self, db: Session, obj_in: dict) -> Trip:
        db_obj = Trip(**obj_in)
        db.add(db_obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
        db.refresh(db_obj)
        return db_obj

    def update(self, db: Session, db_obj: Trip, obj_in: dict) -> Trip:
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


trip_repo = TripRepository()
