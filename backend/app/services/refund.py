from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.refund import Refund
from app.models.user import User
from app.services import audit
from app.repositories.payment import payment_repo
from app.repositories.refund import refund_repo
from app.schemas.refund import RefundCreate

REFUND_ROLES = frozenset({"ADMIN", "STAFF"})
# TASK 18.2 (owner decision Q1): only ADMIN may move a refund through the
# workflow (APPROVED, REJECTED, SUCCEEDED, FAILED). STAFF keeps read/create.
REFUND_PROCESS_ROLES = frozenset({"ADMIN"})

INITIAL_REFUND_STATUS = "PENDING"
SUCCEEDED_STATUS = "SUCCEEDED"
# Money held against the payment: these refunds can still consume the limit.
COMMITTED_STATUSES = ("PENDING", "APPROVED", "SUCCEEDED")
# Only SUCCEEDED moves money; REJECTED/FAILED release the hold.
SUCCEEDED_STATUSES = ("SUCCEEDED",)

# Confirmed workflow. Every state not listed as a source is terminal.
ALLOWED_TRANSITIONS = {
    "PENDING": frozenset({"APPROVED", "REJECTED"}),
    "APPROVED": frozenset({"SUCCEEDED", "FAILED"}),
    "REJECTED": frozenset(),
    "SUCCEEDED": frozenset(),
    "FAILED": frozenset(),
}

# Refund-derived payments.status values. payments.status values are unresolved
# in DATABASE.md §9, so these two values are an implementation detail used only
# when a refund actually succeeds; they are not treated as a general payment
# enum. Operator-supplied values remain untouched until then.
PAYMENT_STATUS_PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED"
PAYMENT_STATUS_REFUNDED = "REFUNDED"


class RefundService:
    def get_multi(
        self,
        db: Session,
        current_user: User,
        skip: int = 0,
        limit: int = 100,
        payment_id: Optional[UUID] = None,
        booking_id: Optional[UUID] = None,
        status: Optional[str] = None,
    ):
        self._ensure_can_manage_finance(current_user)
        items = refund_repo.get_multi(
            db,
            skip=skip,
            limit=limit,
            payment_id=payment_id,
            booking_id=booking_id,
            status=status,
        )
        total = refund_repo.count(
            db,
            payment_id=payment_id,
            booking_id=booking_id,
            status=status,
        )
        return {"items": items, "total": total, "skip": skip, "limit": limit}

    def get(
        self, db: Session, refund_id: UUID, current_user: User
    ) -> Refund:
        self._ensure_can_manage_finance(current_user)
        refund = refund_repo.get(db, refund_id)
        if not refund:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Refund not found",
            )
        return refund

    def create(
        self,
        db: Session,
        refund_in: RefundCreate,
        current_user: User,
    ) -> Refund:
        self._ensure_can_manage_finance(current_user)

        # Lock the payment row before reading committed refunds. This serialises
        # concurrent refund requests for the same payment so the limit check
        # cannot be bypassed by a race condition.
        payment = payment_repo.get_for_update(db, refund_in.payment_id)
        if not payment:
            db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Payment not found",
            )

        committed = refund_repo.sum_amount(
            db, payment.id, COMMITTED_STATUSES
        )
        if committed + refund_in.amount > payment.amount:
            db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail=(
                    "Refund amount exceeds the remaining refundable amount "
                    "for this payment"
                ),
            )

        audit.stage(
            db, current_user, "refund.create", new_of=Refund,
            after=lambda r: audit.snapshot(r, ("payment_id", "amount", "status", "reason")),
        )
        try:
            return refund_repo.create(
                db,
                {
                    "payment_id": payment.id,
                    "amount": refund_in.amount,
                    # A new request always starts in the confirmed initial
                    # state; PATCH is the only way to move it.
                    "status": INITIAL_REFUND_STATUS,
                },
            )
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def update_status(
        self,
        db: Session,
        refund_id: UUID,
        new_status: str,
        current_user: User,
    ) -> Refund:
        # Checked before any row is read or locked.
        self._ensure_can_process_refund(current_user)

        preview = refund_repo.get(db, refund_id)
        if not preview:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Refund not found",
            )

        # Consistent lock order (payment then refund) with create(), and with
        # status changes on the same payment, prevents deadlock and stale
        # transition decisions.
        payment = payment_repo.get_for_update(db, preview.payment_id)
        if not payment:
            db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Payment not found",
            )

        refund = refund_repo.get_for_update(db, refund_id)
        if not refund:
            db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Refund not found",
            )

        current = (refund.status or "").strip().upper()
        target = new_status.strip().upper()
        if target not in ALLOWED_TRANSITIONS.get(current, frozenset()):
            db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail=(
                    "Invalid refund status transition: "
                    f"{current} -> {target}"
                ),
            )

        refund.status = target
        db.add(refund)
        db.flush()

        # Only an actually SUCCEEDED refund may recalculate payment status.
        # PENDING, APPROVED, REJECTED and FAILED never do.
        if target == SUCCEEDED_STATUS:
            succeeded = refund_repo.sum_amount(
                db, payment.id, SUCCEEDED_STATUSES
            )
            if succeeded > payment.amount:
                db.rollback()
                raise HTTPException(
                    status_code=http_status.HTTP_409_CONFLICT,
                    detail=(
                        "Refund total exceeds the payment amount"
                    ),
                )
            payment.status = (
                PAYMENT_STATUS_REFUNDED
                if succeeded == payment.amount
                else PAYMENT_STATUS_PARTIALLY_REFUNDED
            )
            db.add(payment)

        audit.stage(
            db, current_user, "refund.status_change", target=refund,
            before={"status": current},
            after={"status": target, "payment_status": payment.status},
            payment_id=payment.id,
        )
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise self._integrity_error(exc) from exc

        db.refresh(refund)
        return refund

    @staticmethod
    def _ensure_can_manage_finance(current_user: User) -> None:
        if current_user.role not in REFUND_ROLES:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

    @staticmethod
    def _ensure_can_process_refund(current_user: User) -> None:
        if (current_user.role or "").upper() not in REFUND_PROCESS_ROLES:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

    @staticmethod
    def _integrity_error(exc: IntegrityError) -> HTTPException:
        message = str(exc.orig).lower()
        if "ck_refunds_status_allowed" in message:
            return HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Unsupported refund status",
            )
        if "ck_refunds_amount_positive" in message:
            return HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Refund amount must be greater than zero",
            )
        if "payments" in message or "foreign key" in message:
            return HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Payment not found",
            )
        return HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Refund data conflicts with existing data",
        )


refund_service = RefundService()
