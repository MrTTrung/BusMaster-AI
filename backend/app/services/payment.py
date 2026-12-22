from decimal import Decimal
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.payment import Payment
from app.models.user import User
from app.services import audit
from app.repositories.payment import payment_repo
from app.repositories.refund import ZERO, refund_repo
from app.schemas.payment import REFUND_DERIVED_PAYMENT_STATUSES

REFUND_MANAGED_STATUS = (
    "Payment status is managed by the refund workflow and cannot be changed manually"
)
from app.schemas.payment import PaymentCreate

PAYMENT_ROLES = frozenset({"ADMIN", "STAFF"})


class PaymentService:
    def get_multi(
        self,
        db: Session,
        current_user: User,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        booking_id: Optional[UUID] = None,
        status: Optional[str] = None,
    ):
        self._ensure_can_manage_finance(current_user)
        items = payment_repo.get_multi(
            db,
            skip=skip,
            limit=limit,
            search=search,
            booking_id=booking_id,
            status=status,
        )
        total = payment_repo.count(
            db,
            search=search,
            booking_id=booking_id,
            status=status,
        )
        return {
            "items": items,
            "total": total,
            "skip": skip,
            "limit": limit,
            "totals": refund_repo.totals_for_payments(
                db, [payment.id for payment in items]
            ),
        }

    def get(
        self, db: Session, payment_id: UUID, current_user: User
    ) -> Payment:
        self._ensure_can_manage_finance(current_user)
        payment = payment_repo.get(db, payment_id)
        if not payment:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Payment not found",
            )
        return payment

    def refund_totals(
        self, db: Session, payment: Payment
    ) -> dict[str, Decimal]:
        totals = refund_repo.totals_for_payments(db, [payment.id])
        return totals.get(
            payment.id, {"succeeded": ZERO, "committed": ZERO}
        )

    def create(
        self,
        db: Session,
        payment_in: PaymentCreate,
        current_user: User,
    ) -> Payment:
        self._ensure_can_manage_finance(current_user)

        booking = payment_repo.get_booking(db, payment_in.booking_id)
        if not booking:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Booking not found",
            )

        try:
            audit.stage(
                db, current_user, "payment.create", new_of=Payment,
                after=lambda p: audit.snapshot(p, ("booking_id", "amount", "method", "status")),
            )
            return payment_repo.create(db, payment_in.model_dump())
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def update_status(
        self,
        db: Session,
        payment_id: UUID,
        new_status: str,
        current_user: User,
    ) -> Payment:
        self._ensure_can_manage_finance(current_user)

        # Lock the payment row so an operator status change cannot overwrite a
        # concurrent refund-derived status recalculation.
        payment = payment_repo.get_for_update(db, payment_id)
        if not payment:
            db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Payment not found",
            )

        # Approved decision (TASK 19): once the refund workflow has set
        # PARTIALLY_REFUNDED or REFUNDED, an ordinary status update must not
        # move the payment back (for example to SETTLED). Only a succeeded
        # refund changes these statuses, so refund history and the payment
        # status stay consistent. Checked under the row lock above.
        if (payment.status or "").strip().upper() in REFUND_DERIVED_PAYMENT_STATUSES:
            db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail=REFUND_MANAGED_STATUS,
            )

        audit.stage(
            db, current_user, "payment.status_change", target=payment,
            before={"status": payment.status}, after={"status": new_status},
        )
        try:
            return payment_repo.update(
                db, payment, {"status": new_status}
            )
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    @staticmethod
    def _ensure_can_manage_finance(current_user: User) -> None:
        if current_user.role not in PAYMENT_ROLES:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

    @staticmethod
    def _integrity_error(exc: IntegrityError) -> HTTPException:
        message = str(exc.orig).lower()
        if "bookings" in message or "foreign key" in message:
            return HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Booking not found",
            )
        if "ck_payments_amount_positive" in message:
            return HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Payment amount must be greater than zero",
            )
        return HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Payment data conflicts with existing data",
        )


payment_service = PaymentService()
