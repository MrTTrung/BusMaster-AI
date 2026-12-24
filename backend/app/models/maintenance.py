import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.tenant import TenantScoped


class Maintenance(TenantScoped, Base):
    """Vehicle maintenance history row per docs/DATABASE.md §4.5.

    Only the documented Recommended columns are implemented. maintenance_type
    is free text because the BA names "repair vs scheduled service" without
    confirmed values. No status, cost formula or vehicle-status transition is
    encoded; those remain OPEN with the BA.
    """

    __tablename__ = "maintenance"
    __table_args__ = (
        CheckConstraint(
            "cost IS NULL OR cost >= 0",
            name="ck_maintenance_cost_non_negative",
        ),
        CheckConstraint(
            "odometer IS NULL OR odometer >= 0",
            name="ck_maintenance_odometer_non_negative",
        ),
        CheckConstraint(
            "end_date >= start_date",
            name="ck_maintenance_dates_ordered",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vehicles.id"),
        nullable=False,
        index=True,
    )
    maintenance_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )
    start_date: Mapped[date] = mapped_column(
        Date, nullable=False, index=True
    )
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    odometer: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True
    )
    cost: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_due_date: Mapped[date | None] = mapped_column(
        Date, nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    vehicle = relationship("Vehicle")
