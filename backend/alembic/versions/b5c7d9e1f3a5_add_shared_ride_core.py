"""Shared Ride core: stops, routes, fares, ride trips, segment bookings (Smart Mobility Phase B)

Revision ID: b5c7d9e1f3a5
Revises: a2c4e6f8b0d1
Create Date: 2026-12-24

Design: docs/enterprise/SMART_MOBILITY_ARCHITECTURE.md (decision SM-01).
Only new tables and one new nullable column: Charter tables are untouched.

- Every table carries organization_id, composite keys to parents of the same
  company, FORCE ROW LEVEL SECURITY and the tenant_isolation policy, and the
  runtime-group grants (app.db.rls with this revision's frozen table list).
- ride_seat_segments: one row per (seat, segment) sold. The primary key
  (ride_trip_id, seat_no, segment_order) makes the database refuse two
  bookings holding the same seat on the same segment.
- organizations.ride_customer_cancel_cutoff_minutes: NULL = customers cannot
  cancel by themselves (default); the value is set by the company (SM-Q2).
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "b5c7d9e1f3a5"
down_revision = "a2c4e6f8b0d1"
branch_labels = None
depends_on = None

RLS_TABLES = (
    "stops", "routes", "route_stops", "route_fares", "ride_trips", "ride_trip_stops",
    "ride_bookings", "ride_seat_segments",
)
STOP_STATUSES = ("PENDING_APPROVAL", "APPROVED", "INACTIVE")
TRIP_STATUSES = ("SCHEDULED", "OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED")
BOOKING_STATUSES = ("BOOKED", "BOARDED", "COMPLETED", "CANCELLED", "NO_SHOW")

UUID = postgresql.UUID(as_uuid=True)


def _id():
    return sa.Column("id", UUID, primary_key=True)


def _org():
    return sa.Column("organization_id", UUID, sa.ForeignKey("organizations.id"), nullable=False)


def _times():
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    ]


def _in(column, values):
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _fk(table, cols, parent, name, ondelete=None):
    return sa.ForeignKeyConstraint(
        ["organization_id", *cols], [f"{parent}.organization_id", f"{parent}.id"], name=name, ondelete=ondelete,
    )


def upgrade() -> None:
    op.add_column("organizations", sa.Column("ride_customer_cancel_cutoff_minutes", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_organizations_ride_cancel_cutoff", "organizations",
        "ride_customer_cancel_cutoff_minutes IS NULL OR ride_customer_cancel_cutoff_minutes >= 0",
    )

    op.create_table(
        "stops", _id(), _org(),
        sa.Column("branch_id", UUID, nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("lat", sa.Numeric(9, 6), nullable=True),
        sa.Column("lng", sa.Numeric(9, 6), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="PENDING_APPROVAL"),
        sa.Column("approved_by", UUID, nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        *_times(),
        sa.UniqueConstraint("organization_id", "code", name="uq_stops_org_code"),
        sa.UniqueConstraint("organization_id", "id", name="uq_stops_org_id"),
        _fk("stops", ["branch_id"], "branches", "fk_stops_org_branch"),
        _fk("stops", ["approved_by"], "users", "fk_stops_org_approver"),
        sa.CheckConstraint(_in("status", STOP_STATUSES), name="ck_stops_status"),
        sa.CheckConstraint("lat IS NULL OR (lat BETWEEN -90 AND 90)", name="ck_stops_lat"),
        sa.CheckConstraint("lng IS NULL OR (lng BETWEEN -180 AND 180)", name="ck_stops_lng"),
        sa.CheckConstraint("(lat IS NULL) = (lng IS NULL)", name="ck_stops_lat_lng_pair"),
    )
    op.create_index("ix_stops_organization_id", "stops", ["organization_id"])
    op.create_index("ix_stops_branch_status", "stops", ["branch_id", "status"])

    op.create_table(
        "routes", _id(), _org(),
        sa.Column("branch_id", UUID, nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        *_times(),
        sa.UniqueConstraint("organization_id", "code", name="uq_routes_org_code"),
        sa.UniqueConstraint("organization_id", "id", name="uq_routes_org_id"),
        _fk("routes", ["branch_id"], "branches", "fk_routes_org_branch"),
    )
    op.create_index("ix_routes_organization_id", "routes", ["organization_id"])
    op.create_index("ix_routes_branch_id", "routes", ["branch_id"])

    op.create_table(
        "route_stops", _id(), _org(),
        sa.Column("route_id", UUID, nullable=False),
        sa.Column("stop_id", UUID, nullable=False),
        sa.Column("stop_order", sa.Integer(), nullable=False),
        sa.Column("minutes_from_start", sa.Integer(), nullable=False),
        sa.Column("allow_pickup", sa.Boolean(), nullable=False),
        sa.Column("allow_dropoff", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("route_id", "stop_order", name="uq_route_stops_order"),
        sa.UniqueConstraint("route_id", "stop_id", name="uq_route_stops_stop"),
        _fk("route_stops", ["route_id"], "routes", "fk_route_stops_org_route", ondelete="CASCADE"),
        _fk("route_stops", ["stop_id"], "stops", "fk_route_stops_org_stop"),
        sa.CheckConstraint("stop_order >= 0", name="ck_route_stops_order"),
        sa.CheckConstraint("minutes_from_start >= 0", name="ck_route_stops_minutes"),
    )
    op.create_index("ix_route_stops_organization_id", "route_stops", ["organization_id"])

    op.create_table(
        "route_fares", _id(), _org(),
        sa.Column("route_id", UUID, nullable=False),
        sa.Column("from_stop_id", UUID, nullable=False),
        sa.Column("to_stop_id", UUID, nullable=False),
        sa.Column("amount_per_seat", sa.Numeric(12, 2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        *_times(),
        sa.UniqueConstraint("route_id", "from_stop_id", "to_stop_id", name="uq_route_fares_pair"),
        _fk("route_fares", ["route_id"], "routes", "fk_route_fares_org_route"),
        _fk("route_fares", ["from_stop_id"], "stops", "fk_route_fares_org_from"),
        _fk("route_fares", ["to_stop_id"], "stops", "fk_route_fares_org_to"),
        sa.CheckConstraint("amount_per_seat > 0", name="ck_route_fares_amount"),
        sa.CheckConstraint("from_stop_id <> to_stop_id", name="ck_route_fares_distinct"),
    )
    op.create_index("ix_route_fares_organization_id", "route_fares", ["organization_id"])

    op.create_table(
        "ride_trips", _id(), _org(),
        sa.Column("branch_id", UUID, nullable=False),
        sa.Column("route_id", UUID, nullable=False),
        sa.Column("vehicle_id", UUID, nullable=False),
        sa.Column("driver_id", UUID, nullable=False),
        sa.Column("departure_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("arrival_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("seat_capacity", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="SCHEDULED"),
        sa.Column("actual_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        *_times(),
        sa.UniqueConstraint("organization_id", "id", name="uq_ride_trips_org_id"),
        _fk("ride_trips", ["branch_id"], "branches", "fk_ride_trips_org_branch"),
        _fk("ride_trips", ["route_id"], "routes", "fk_ride_trips_org_route"),
        _fk("ride_trips", ["vehicle_id"], "vehicles", "fk_ride_trips_org_vehicle"),
        _fk("ride_trips", ["driver_id"], "drivers", "fk_ride_trips_org_driver"),
        sa.CheckConstraint(_in("status", TRIP_STATUSES), name="ck_ride_trips_status"),
        sa.CheckConstraint("seat_capacity > 0", name="ck_ride_trips_capacity"),
        sa.CheckConstraint("arrival_time > departure_time", name="ck_ride_trips_window"),
    )
    op.create_index("ix_ride_trips_organization_id", "ride_trips", ["organization_id"])
    op.create_index("ix_ride_trips_branch_departure", "ride_trips", ["branch_id", "departure_time"])
    op.create_index("ix_ride_trips_vehicle", "ride_trips", ["vehicle_id", "departure_time"])
    op.create_index("ix_ride_trips_driver", "ride_trips", ["driver_id", "departure_time"])

    op.create_table(
        "ride_trip_stops", _id(), _org(),
        sa.Column("ride_trip_id", UUID, nullable=False),
        sa.Column("stop_id", UUID, nullable=False),
        sa.Column("stop_order", sa.Integer(), nullable=False),
        sa.Column("planned_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("allow_pickup", sa.Boolean(), nullable=False),
        sa.Column("allow_dropoff", sa.Boolean(), nullable=False),
        sa.Column("arrived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("departed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("ride_trip_id", "stop_order", name="uq_ride_trip_stops_order"),
        _fk("ride_trip_stops", ["ride_trip_id"], "ride_trips", "fk_ride_trip_stops_org_trip", ondelete="CASCADE"),
        _fk("ride_trip_stops", ["stop_id"], "stops", "fk_ride_trip_stops_org_stop"),
        sa.CheckConstraint("stop_order >= 0", name="ck_ride_trip_stops_order"),
    )
    op.create_index("ix_ride_trip_stops_organization_id", "ride_trip_stops", ["organization_id"])
    op.create_index("ix_ride_trip_stops_stop", "ride_trip_stops", ["stop_id"])

    op.create_table(
        "ride_bookings", _id(), _org(),
        sa.Column("branch_id", UUID, nullable=False),
        sa.Column("ride_trip_id", UUID, nullable=False),
        sa.Column("customer_id", UUID, nullable=False),
        sa.Column("pickup_order", sa.Integer(), nullable=False),
        sa.Column("dropoff_order", sa.Integer(), nullable=False),
        sa.Column("seats", sa.Integer(), nullable=False),
        sa.Column("fare_per_seat", sa.Numeric(12, 2), nullable=False),
        sa.Column("total_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="BOOKED"),
        sa.Column("booked_by", UUID, nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column("cancelled_by", UUID, nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("boarded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("alighted_at", sa.DateTime(timezone=True), nullable=True),
        *_times(),
        sa.UniqueConstraint("organization_id", "id", name="uq_ride_bookings_org_id"),
        sa.UniqueConstraint("ride_trip_id", "id", name="uq_ride_bookings_trip_id"),
        _fk("ride_bookings", ["branch_id"], "branches", "fk_ride_bookings_org_branch"),
        _fk("ride_bookings", ["ride_trip_id"], "ride_trips", "fk_ride_bookings_org_trip"),
        _fk("ride_bookings", ["customer_id"], "customers", "fk_ride_bookings_org_customer"),
        _fk("ride_bookings", ["booked_by"], "users", "fk_ride_bookings_org_booked_by"),
        _fk("ride_bookings", ["cancelled_by"], "users", "fk_ride_bookings_org_cancelled_by"),
        sa.CheckConstraint(_in("status", BOOKING_STATUSES), name="ck_ride_bookings_status"),
        sa.CheckConstraint("pickup_order >= 0 AND pickup_order < dropoff_order", name="ck_ride_bookings_segment"),
        sa.CheckConstraint("seats > 0", name="ck_ride_bookings_seats"),
        sa.CheckConstraint("fare_per_seat > 0 AND total_amount = fare_per_seat * seats", name="ck_ride_bookings_amount"),
    )
    op.create_index("ix_ride_bookings_organization_id", "ride_bookings", ["organization_id"])
    op.create_index("ix_ride_bookings_trip", "ride_bookings", ["ride_trip_id"])
    op.create_index("ix_ride_bookings_customer", "ride_bookings", ["customer_id"])
    op.create_index("ix_ride_bookings_branch", "ride_bookings", ["branch_id"])

    op.create_table(
        "ride_seat_segments", _org(),
        sa.Column("ride_trip_id", UUID, nullable=False),
        sa.Column("seat_no", sa.Integer(), nullable=False),
        sa.Column("segment_order", sa.Integer(), nullable=False),
        sa.Column("booking_id", UUID, nullable=False),
        sa.PrimaryKeyConstraint("ride_trip_id", "seat_no", "segment_order", name="pk_ride_seat_segments"),
        _fk("ride_seat_segments", ["ride_trip_id"], "ride_trips", "fk_ride_seat_segments_org_trip"),
        sa.ForeignKeyConstraint(
            ["ride_trip_id", "booking_id"], ["ride_bookings.ride_trip_id", "ride_bookings.id"],
            name="fk_ride_seat_segments_booking", ondelete="CASCADE",
        ),
        sa.CheckConstraint("seat_no >= 1", name="ck_ride_seat_segments_seat"),
        sa.CheckConstraint("segment_order >= 0", name="ck_ride_seat_segments_segment"),
    )
    op.create_index("ix_ride_seat_segments_organization_id", "ride_seat_segments", ["organization_id"])
    op.create_index("ix_ride_seat_segments_booking", "ride_seat_segments", ["booking_id"])

    from app.db.rls import (  # noqa: E402 - frozen lists passed explicitly
        RUNTIME_GROUP, grant_statements, policy_statements,
    )

    columns = ("name", "updated_at", "ride_customer_cancel_cutoff_minutes")
    for statement in [*policy_statements(RLS_TABLES, include_organizations=False),
                      *grant_statements(RLS_TABLES, include_shared=False),
                      f"GRANT UPDATE ({', '.join(columns)}) ON public.organizations TO {RUNTIME_GROUP}"]:
        op.execute(statement)


def downgrade() -> None:
    op.execute("REVOKE UPDATE (ride_customer_cancel_cutoff_minutes) ON public.organizations FROM bus_app_runtime")
    for table in reversed(RLS_TABLES):
        op.drop_table(table)  # policies and grants go with the table
    op.drop_constraint("ck_organizations_ride_cancel_cutoff", "organizations", type_="check")
    op.drop_column("organizations", "ride_customer_cancel_cutoff_minutes")
