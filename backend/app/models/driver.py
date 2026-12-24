import uuid
from datetime import datetime, date

from sqlalchemy import String, DateTime, Date, ForeignKey, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.tenant import TenantScoped


class Driver(TenantScoped, Base):
    __tablename__ = "drivers"
    # Unique per organization (enterprise Q-01); was globally unique.
    __table_args__ = (UniqueConstraint("organization_id", "license_number", name="uq_drivers_org_license_number"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, unique=True
    )
    license_number: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    license_class: Mapped[str] = mapped_column(String(10), nullable=False)
    license_expiry: Mapped[date] = mapped_column(Date, nullable=False)
    # Driver status values are unresolved in DATABASE.md §9. This is a plain
    # string on purpose; no status enum or transition rules are encoded yet.
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="ACTIVE", index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    user = relationship("User", back_populates="driver")
