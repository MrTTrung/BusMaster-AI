from typing import List, Optional
from uuid import UUID

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.booking import Booking
from app.models.customer import Customer
from app.models.payment import Payment


class PaymentRepository:
    def _apply_filters(
        self,
        query,
        search: Optional[str],
        booking_id: Optional[UUID],
        status: Optional[str],
    ):
        if search:
            term = f"%{search.strip()}%"
            query = (
                query.join(Booking, Payment.booking_id == Booking.id)
                .join(Customer, Booking.customer_id == Customer.id)
                .filter(
                    or_(
                        Payment.payment_method.ilike(term),
                        Payment.payment_type.ilike(term),
                        Payment.status.ilike(term),
                        Booking.pickup_address.ilike(term),
                        Booking.destination.ilike(term),
                        Customer.full_name.ilike(term),
                        Customer.phone.ilike(term),
                        Customer.email.ilike(term),
                    )
                )
            )
        if booking_id is not None:
            query = query.filter(Payment.booking_id == booking_id)
        if status:
            query = query.filter(
                func.upper(Payment.status) == status.strip().upper()
            )
        return query

    def get(self, db: Session, payment_id: UUID) -> Optional[Payment]:
        return (
            db.query(Payment)
            .options(joinedload(Payment.booking))
            .filter(Payment.id == payment_id)
            .first()
        )

    def get_for_update(
        self, db: Session, payment_id: UUID
    ) -> Optional[Payment]:
        return (
            db.query(Payment)
            .filter(Payment.id == payment_id)
            .populate_existing()
            .with_for_update()
            .first()
        )

    def get_booking(self, db: Session, booking_id: UUID) -> Optional[Booking]:
        return db.get(Booking, booking_id)

    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        booking_id: Optional[UUID] = None,
        status: Optional[str] = None,
    ) -> List[Payment]:
        query = self._apply_filters(
            db.query(Payment), search, booking_id, status
        )
        return (
            query.options(joinedload(Payment.booking))
            .order_by(Payment.payment_date.desc(), Payment.id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count(
        self,
        db: Session,
        search: Optional[str] = None,
        booking_id: Optional[UUID] = None,
        status: Optional[str] = None,
    ) -> int:
        return self._apply_filters(
            db.query(Payment), search, booking_id, status
        ).count()

    def create(self, db: Session, obj_in: dict) -> Payment:
        db_obj = Payment(**obj_in)
        db.add(db_obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
        db.refresh(db_obj)
        return db_obj

    def update(self, db: Session, db_obj: Payment, obj_in: dict) -> Payment:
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


payment_repo = PaymentRepository()
