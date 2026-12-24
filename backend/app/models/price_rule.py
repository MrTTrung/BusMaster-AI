import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.tenant import TenantScoped


class PriceRule(TenantScoped, Base):
    """Price rule storage per docs/DATABASE.md §4.4.

    Only the documented Recommended columns are implemented. The price
    formula is still unresolved (Q5), so `rule_payload` is stored as an
    opaque JSON object and never interpreted by the backend. No tariff,
    default rule or money column is invented.
    """

    __tablename__ = "price_rules"
    __table_args__ = (
        # Exactly one applicability selector is required because the
        # documented choice is "vehicle_type or seat_capacity". Whether a
        # global rule should exist later is OPEN.
        CheckConstraint(
            "(vehicle_type IS NULL) <> (seat_capacity IS NULL)",
            name="ck_price_rules_single_selector",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    vehicle_type: Mapped[str | None] = mapped_column(
        String(50), nullable=True, index=True
    )
    seat_capacity: Mapped[int | None] = mapped_column(
        Integer, nullable=True, index=True
    )
    # Opaque storage for the still-unresolved pricing formula. The backend
    # does not read, validate or apply any specific key inside this object.
    rule_payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, index=True
    )
    effective_from: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
