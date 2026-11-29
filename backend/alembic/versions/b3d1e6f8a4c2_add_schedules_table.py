"""add schedules table

Revision ID: b3d1e6f8a4c2
Revises: a1c9d7e5f3b2
Create Date: 2026-11-03 01:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b3d1e6f8a4c2"
down_revision: Union[str, None] = "a1c9d7e5f3b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "schedules",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("vehicle_id", sa.UUID(), nullable=False),
        sa.Column("driver_id", sa.UUID(), nullable=False),
        # trip_id / booking_id are documented as nullable links.
        sa.Column("trip_id", sa.UUID(), nullable=True),
        sa.Column("booking_id", sa.UUID(), nullable=True),
        sa.Column(
            "start_time", sa.DateTime(timezone=True), nullable=False
        ),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=False),
        # Status values and transitions are unresolved. Plain VARCHAR; no
        # enum, default or workflow is created.
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "include_deadhead",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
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
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"]),
        sa.ForeignKeyConstraint(["driver_id"], ["drivers.id"]),
        sa.ForeignKeyConstraint(["trip_id"], ["trips.id"]),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_schedules_vehicle_id"),
        "schedules",
        ["vehicle_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_schedules_driver_id"),
        "schedules",
        ["driver_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_schedules_trip_id"),
        "schedules",
        ["trip_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_schedules_booking_id"),
        "schedules",
        ["booking_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_schedules_start_time"),
        "schedules",
        ["start_time"],
        unique=False,
    )
    op.create_index(
        op.f("ix_schedules_status"), "schedules", ["status"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_schedules_status"), table_name="schedules")
    op.drop_index(
        op.f("ix_schedules_start_time"), table_name="schedules"
    )
    op.drop_index(
        op.f("ix_schedules_booking_id"), table_name="schedules"
    )
    op.drop_index(op.f("ix_schedules_trip_id"), table_name="schedules")
    op.drop_index(
        op.f("ix_schedules_driver_id"), table_name="schedules"
    )
    op.drop_index(
        op.f("ix_schedules_vehicle_id"), table_name="schedules"
    )
    op.drop_table("schedules")
