from typing import List, Optional
from uuid import UUID

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.booking import Booking
from app.models.customer import Customer


class BookingRepository:
    def _apply_filters(
        self,
        query,
        search: Optional[str],
        status: Optional[str],
        customer_id: Optional[UUID],
    ):
        if search:
            term = f"%{search.strip()}%"
            query = query.join(
                Customer, Booking.customer_id == Customer.id
            ).filter(
                or_(
                    Booking.pickup_address.ilike(term),
                    Booking.destination.ilike(term),
                    Booking.notes.ilike(term),
                    Customer.full_name.ilike(term),
                    Customer.phone.ilike(term),
                    Customer.email.ilike(term),
                )
            )
        if status:
            query = query.filter(
                func.upper(Booking.status) == status.strip().upper()
            )
        if customer_id is not None:
            query = query.filter(Booking.customer_id == customer_id)
        return query

    def get(self, db: Session, booking_id: UUID) -> Optional[Booking]:
        return (
            db.query(Booking)
            .options(joinedload(Booking.customer))
            .filter(Booking.id == booking_id)
            .first()
        )

    def get_customer(self, db: Session, customer_id: UUID) -> Optional[Customer]:
        return db.get(Customer, customer_id)

    def get_customer_by_user_id(
        self, db: Session, user_id: UUID
    ) -> Optional[Customer]:
        return (
            db.query(Customer).filter(Customer.user_id == user_id).first()
        )

    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        status: Optional[str] = None,
        customer_id: Optional[UUID] = None,
    ) -> List[Booking]:
        query = self._apply_filters(
            db.query(Booking), search, status, customer_id
        )
        return (
            query.options(joinedload(Booking.customer))
            .order_by(Booking.created_at.desc(), Booking.id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count(
        self,
        db: Session,
        search: Optional[str] = None,
        status: Optional[str] = None,
        customer_id: Optional[UUID] = None,
    ) -> int:
        return self._apply_filters(
            db.query(Booking), search, status, customer_id
        ).count()

    def create(self, db: Session, obj_in: dict) -> Booking:
        db_obj = Booking(**obj_in)
        db.add(db_obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
        db.refresh(db_obj)
        return db_obj

    def update(self, db: Session, db_obj: Booking, obj_in: dict) -> Booking:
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


booking_repo = BookingRepository()
