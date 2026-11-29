from decimal import Decimal
from typing import Dict, Iterable, List, Optional
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.payment import Payment
from app.models.refund import Refund

ZERO = Decimal("0.00")


class RefundRepository:
    def _apply_filters(
        self,
        query,
        payment_id: Optional[UUID],
        booking_id: Optional[UUID],
        status: Optional[str],
    ):
        if booking_id is not None:
            query = query.join(
                Payment, Refund.payment_id == Payment.id
            ).filter(Payment.booking_id == booking_id)
        if payment_id is not None:
            query = query.filter(Refund.payment_id == payment_id)
        if status:
            query = query.filter(
                func.upper(Refund.status) == status.strip().upper()
            )
        return query

    def get(self, db: Session, refund_id: UUID) -> Optional[Refund]:
        return (
            db.query(Refund)
            .options(joinedload(Refund.payment))
            .filter(Refund.id == refund_id)
            .first()
        )

    def get_for_update(
        self, db: Session, refund_id: UUID
    ) -> Optional[Refund]:
        return (
            db.query(Refund)
            .filter(Refund.id == refund_id)
            .populate_existing()
            .with_for_update()
            .first()
        )

    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        payment_id: Optional[UUID] = None,
        booking_id: Optional[UUID] = None,
        status: Optional[str] = None,
    ) -> List[Refund]:
        query = self._apply_filters(
            db.query(Refund), payment_id, booking_id, status
        )
        return (
            query.options(joinedload(Refund.payment))
            .order_by(Refund.created_at.desc(), Refund.id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count(
        self,
        db: Session,
        payment_id: Optional[UUID] = None,
        booking_id: Optional[UUID] = None,
        status: Optional[str] = None,
    ) -> int:
        return self._apply_filters(
            db.query(Refund), payment_id, booking_id, status
        ).count()

    def sum_amount(
        self,
        db: Session,
        payment_id: UUID,
        statuses: Iterable[str],
    ) -> Decimal:
        value = (
            db.query(func.coalesce(func.sum(Refund.amount), 0))
            .filter(
                Refund.payment_id == payment_id,
                Refund.status.in_(tuple(statuses)),
            )
            .scalar()
        )
        return Decimal(value or 0).quantize(ZERO)

    def totals_for_payments(
        self, db: Session, payment_ids: Iterable[UUID]
    ) -> Dict[UUID, Dict[str, Decimal]]:
        """Return succeeded and committed refund totals per payment.

        SUCCEEDED is the only status counted as actual refunded money.
        PENDING + APPROVED + SUCCEEDED form the committed/hold total.
        """
        ids = list(payment_ids)
        result: Dict[UUID, Dict[str, Decimal]] = {
            payment_id: {"succeeded": ZERO, "committed": ZERO}
            for payment_id in ids
        }
        if not ids:
            return result

        rows = (
            db.query(
                Refund.payment_id,
                func.upper(Refund.status),
                func.sum(Refund.amount),
            )
            .filter(Refund.payment_id.in_(ids))
            .group_by(Refund.payment_id, func.upper(Refund.status))
            .all()
        )
        committed_statuses = {"PENDING", "APPROVED", "SUCCEEDED"}
        for payment_id, status, total in rows:
            if payment_id not in result:
                continue
            amount = Decimal(total or 0).quantize(ZERO)
            if status == "SUCCEEDED":
                result[payment_id]["succeeded"] += amount
            if status in committed_statuses:
                result[payment_id]["committed"] += amount
        return result

    def create(self, db: Session, obj_in: dict) -> Refund:
        db_obj = Refund(**obj_in)
        db.add(db_obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
        db.refresh(db_obj)
        return db_obj

    def update(self, db: Session, db_obj: Refund, obj_in: dict) -> Refund:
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


refund_repo = RefundRepository()
