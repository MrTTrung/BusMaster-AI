import uuid
from datetime import datetime, date
from decimal import Decimal
from sqlalchemy import Boolean, String, DateTime, Date, Integer, Numeric, Enum, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.tenant import TenantScoped


class Vehicle(TenantScoped, Base):
    __tablename__ = "vehicles"
    # Unique per organization (enterprise Q-01); was globally unique.
    __table_args__ = (UniqueConstraint("organization_id", "license_plate", name="uq_vehicles_org_license_plate"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    license_plate: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    vehicle_type: Mapped[str] = mapped_column(String(50), nullable=False)
    seat_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    brand: Mapped[str | None] = mapped_column(String(100), nullable=True)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    manufacture_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fuel_consumption: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    status: Mapped[str] = mapped_column(
        Enum("AVAILABLE", "RESERVED", "IN_TRIP", "MAINTENANCE", "INACTIVE", name="vehicle_status", create_type=False),
        nullable=False,
        default="AVAILABLE",
        index=True,
    )
    registration_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    insurance_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    current_odometer: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
