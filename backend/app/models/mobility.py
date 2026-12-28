"""Shared Ride models (Smart Mobility Phase B, decision SM-01).

Tables come from migrations b5c7d9e1f3a5 and c9d1e3f5a7b9 (Live Trip). Composite foreign keys per company,
check constraints and row-level security live in the migration (as for the
Charter tables, see app/db/tenant.py); the models keep simple keys.
Design: docs/enterprise/SMART_MOBILITY_ARCHITECTURE.md.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.tenant import TenantScoped

STOP_STATUSES = ("PENDING_APPROVAL", "APPROVED", "INACTIVE")
TRIP_STATUSES = ("SCHEDULED", "OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED")
BOOKING_STATUSES = ("BOOKED", "BOARDED", "COMPLETED", "CANCELLED", "NO_SHOW")
ACTIVE_BOOKING_STATUSES = ("BOOKED", "BOARDED")


def _pk():
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _created():
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))


class Stop(TenantScoped, Base):
    __tablename__ = "stops"

    id: Mapped[uuid.UUID] = _pk()
    branch_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("branches.id"), nullable=False)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING_APPROVAL")
    approved_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # SM-K-Q1: basis of the approval (required by the service when approving)
    approval_authority: Mapped[str | None] = mapped_column(String(255), nullable=True)
    approval_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    approval_document_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    approval_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _created()


class Route(TenantScoped, Base):
    __tablename__ = "routes"

    id: Mapped[uuid.UUID] = _pk()
    branch_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("branches.id"), nullable=False)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _created()

    stops = relationship("RouteStop", order_by="RouteStop.stop_order", cascade="all, delete-orphan",
                         back_populates="route")


class RouteStop(TenantScoped, Base):
    __tablename__ = "route_stops"

    id: Mapped[uuid.UUID] = _pk()
    route_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("routes.id"), nullable=False)
    stop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("stops.id"), nullable=False)
    stop_order: Mapped[int] = mapped_column(Integer, nullable=False)
    minutes_from_start: Mapped[int] = mapped_column(Integer, nullable=False)
    allow_pickup: Mapped[bool] = mapped_column(Boolean, nullable=False)
    allow_dropoff: Mapped[bool] = mapped_column(Boolean, nullable=False)

    route = relationship("Route", back_populates="stops")
    stop = relationship("Stop")


class RouteFare(TenantScoped, Base):
    __tablename__ = "route_fares"

    id: Mapped[uuid.UUID] = _pk()
    route_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("routes.id"), nullable=False)
    from_stop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("stops.id"), nullable=False)
    to_stop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("stops.id"), nullable=False)
    amount_per_seat: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _created()


class RideTrip(TenantScoped, Base):
    __tablename__ = "ride_trips"

    id: Mapped[uuid.UUID] = _pk()
    branch_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("branches.id"), nullable=False)
    route_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("routes.id"), nullable=False)
    vehicle_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("vehicles.id"), nullable=False)
    driver_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("drivers.id"), nullable=False)
    departure_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    arrival_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    seat_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="SCHEDULED")
    actual_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _created()

    route = relationship("Route")
    vehicle = relationship("Vehicle")
    driver = relationship("Driver")
    stops = relationship("RideTripStop", order_by="RideTripStop.stop_order", cascade="all, delete-orphan",
                         back_populates="trip")


class RideTripStop(TenantScoped, Base):
    __tablename__ = "ride_trip_stops"

    id: Mapped[uuid.UUID] = _pk()
    ride_trip_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ride_trips.id"), nullable=False)
    stop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("stops.id"), nullable=False)
    stop_order: Mapped[int] = mapped_column(Integer, nullable=False)
    planned_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    allow_pickup: Mapped[bool] = mapped_column(Boolean, nullable=False)
    allow_dropoff: Mapped[bool] = mapped_column(Boolean, nullable=False)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    departed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    trip = relationship("RideTrip", back_populates="stops")
    stop = relationship("Stop")


class RideBooking(TenantScoped, Base):
    __tablename__ = "ride_bookings"

    id: Mapped[uuid.UUID] = _pk()
    branch_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("branches.id"), nullable=False)
    ride_trip_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ride_trips.id"), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("customers.id"), nullable=False)
    pickup_order: Mapped[int] = mapped_column(Integer, nullable=False)
    dropoff_order: Mapped[int] = mapped_column(Integer, nullable=False)
    seats: Mapped[int] = mapped_column(Integer, nullable=False)
    fare_per_seat: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="BOOKED")
    booked_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    boarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    alighted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _created()

    trip = relationship("RideTrip")
    customer = relationship("Customer")


class RideGuestBooking(TenantScoped, Base):
    """Code and idempotency key of a booking made without an account (migration c4e6a8b0d2f4)."""

    __tablename__ = "ride_guest_bookings"

    booking_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ride_bookings.id"), primary_key=True)
    booking_code: Mapped[str] = mapped_column(String(10), nullable=False, unique=True)
    idempotency_key: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = _created()


class RideSeatSegment(TenantScoped, Base):
    """One sold (seat, segment). The primary key is the no-double-booking guarantee."""

    __tablename__ = "ride_seat_segments"

    ride_trip_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ride_trips.id"), primary_key=True)
    seat_no: Mapped[int] = mapped_column(Integer, primary_key=True)
    segment_order: Mapped[int] = mapped_column(Integer, primary_key=True)
    booking_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ride_bookings.id"), nullable=False)


class RideTripLocation(TenantScoped, Base):
    """A position reported by the assigned driver's device (Phase C). Append-only."""

    __tablename__ = "ride_trip_locations"

    id: Mapped[uuid.UUID] = _pk()
    ride_trip_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ride_trips.id"), nullable=False)
    lat: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    lng: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    accuracy_m: Mapped[Decimal | None] = mapped_column(Numeric(8, 1), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = _created()
    reported_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
