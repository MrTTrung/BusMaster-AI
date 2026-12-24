import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.tenant import TenantScoped


class Payment(TenantScoped, Base):
    """Payment record per docs/DATABASE.md §3.6.

    The BA defines the documented columns but leaves `payments.status` values
    unresolved (DATABASE.md §9). The column is therefore stored as a
    free-form operator-supplied string. The only automatic status changes are
    the refund-derived values applied by the refund service when a refund
    reaches SUCCEEDED; see docs and the module report.

    No gateway, payment-method list, fee, deposit rule, or automatic payment
    behaviour is encoded here.
    """

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payments_amount_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    booking_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("bookings.id"),
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    # Cash / transfer are documented examples only. The supported method list
    # is unconfirmed, so the value is not constrained to an invented enum.
    payment_method: Mapped[str] = mapped_column(String(50), nullable=False)
    # Deposit / payment are documented examples only; no deposit policy is
    # applied by this module.
    payment_type: Mapped[str] = mapped_column(String(50), nullable=False)
    payment_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    # Values are unresolved in DATABASE.md §9. Only refund-derived changes made
    # by the refund service are automatic.
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
    )

    booking = relationship("Booking")
    refunds = relationship("Refund", back_populates="payment")
