import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.tenant import TenantScoped


class TripStop(TenantScoped, Base):
    """Recommended table per docs/DATABASE.md §4.2.

    Only the documented recommended columns are implemented. Stops are read
    through the Trip API; stop write endpoints are not implemented because
    the business has not confirmed the stop workflow (OPEN Q3).
    """

    __tablename__ = "trip_stops"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    trip_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("trips.id"),
        nullable=False,
        index=True,
    )
    stop_order: Mapped[int] = mapped_column(Integer, nullable=False)
    # Values such as pickup / drop / intermediate are recommended, not a
    # confirmed enum, so no enum or allowed-value validation is encoded.
    stop_type: Mapped[str] = mapped_column(String(20), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    planned_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    trip = relationship("Trip", back_populates="stops")
