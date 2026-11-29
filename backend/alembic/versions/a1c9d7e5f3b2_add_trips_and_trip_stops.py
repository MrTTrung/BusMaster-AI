"""add trips and trip_stops tables

Revision ID: a1c9d7e5f3b2
Revises: 5f2c9a7d4b10
Create Date: 2026-11-03 00:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a1c9d7e5f3b2"
down_revision: Union[str, None] = "5f2c9a7d4b10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "trips",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("booking_id", sa.UUID(), nullable=False),
        sa.Column("vehicle_id", sa.UUID(), nullable=False),
        sa.Column("driver_id", sa.UUID(), nullable=False),
        sa.Column(
            "actual_start", sa.DateTime(timezone=True), nullable=True
        ),
        sa.Column("actual_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "distance_km", sa.Numeric(precision=10, scale=2), nullable=True
        ),
        # Status values and transitions are unresolved. Plain VARCHAR; no
        # enum or workflow is created.
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"]),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"]),
        sa.ForeignKeyConstraint(["driver_id"], ["drivers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_trips_booking_id"), "trips", ["booking_id"], unique=False
    )
    op.create_index(
        op.f("ix_trips_vehicle_id"), "trips", ["vehicle_id"], unique=False
    )
    op.create_index(
        op.f("ix_trips_driver_id"), "trips", ["driver_id"], unique=False
    )
    op.create_index(
        op.f("ix_trips_status"), "trips", ["status"], unique=False
    )

    op.create_table(
        "trip_stops",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("trip_id", sa.UUID(), nullable=False),
        sa.Column("stop_order", sa.Integer(), nullable=False),
        # stop_type values are recommended only; plain VARCHAR on purpose.
        sa.Column("stop_type", sa.String(length=20), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("lat", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("lng", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column(
            "planned_time", sa.DateTime(timezone=True), nullable=True
        ),
        sa.ForeignKeyConstraint(["trip_id"], ["trips.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_trip_stops_trip_id"),
        "trip_stops",
        ["trip_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_trip_stops_trip_id"), table_name="trip_stops"
    )
    op.drop_table("trip_stops")
    op.drop_index(op.f("ix_trips_status"), table_name="trips")
    op.drop_index(op.f("ix_trips_driver_id"), table_name="trips")
    op.drop_index(op.f("ix_trips_vehicle_id"), table_name="trips")
    op.drop_index(op.f("ix_trips_booking_id"), table_name="trips")
    op.drop_table("trips")
