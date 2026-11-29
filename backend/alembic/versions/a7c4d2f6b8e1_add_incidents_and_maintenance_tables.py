"""add incidents and maintenance tables

Revision ID: a7c4d2f6b8e1
Revises: eef8690da9e5
Create Date: 2026-11-03 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a7c4d2f6b8e1"
down_revision: Union[str, None] = "eef8690da9e5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "incidents",
        sa.Column("id", sa.UUID(), nullable=False),
        # Values come from the current project requirement scope. Severity,
        # status and resolution workflow are not documented, so no columns
        # are invented for them.
        sa.Column("incident_type", sa.String(length=20), nullable=False),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        # All links are nullable because an incident may exist independently
        # and the documentation does not require every link.
        sa.Column("vehicle_id", sa.UUID(), nullable=True),
        sa.Column("driver_id", sa.UUID(), nullable=True),
        sa.Column("trip_id", sa.UUID(), nullable=True),
        sa.Column("schedule_id", sa.UUID(), nullable=True),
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
        sa.CheckConstraint(
            "incident_type IN ('VEHICLE', 'DRIVER', 'PASSENGER', "
            "'ROUTE', 'OTHER')",
            name="ck_incidents_type_allowed",
        ),
        sa.CheckConstraint(
            "category IN ('COLLISION', 'BREAKDOWN', 'SEVERE_TRAFFIC', "
            "'CUSTOMER_LATE', 'OTHER')",
            name="ck_incidents_category_allowed",
        ),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"]),
        sa.ForeignKeyConstraint(["driver_id"], ["drivers.id"]),
        sa.ForeignKeyConstraint(["trip_id"], ["trips.id"]),
        sa.ForeignKeyConstraint(["schedule_id"], ["schedules.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_incidents_incident_type"),
        "incidents",
        ["incident_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_incidents_category"),
        "incidents",
        ["category"],
        unique=False,
    )
    op.create_index(
        op.f("ix_incidents_occurred_at"),
        "incidents",
        ["occurred_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_incidents_vehicle_id"),
        "incidents",
        ["vehicle_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_incidents_driver_id"),
        "incidents",
        ["driver_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_incidents_trip_id"),
        "incidents",
        ["trip_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_incidents_schedule_id"),
        "incidents",
        ["schedule_id"],
        unique=False,
    )

    op.create_table(
        "maintenance",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("vehicle_id", sa.UUID(), nullable=False),
        # "Repair vs scheduled service" is named but not enumerated, so this
        # remains free text.
        sa.Column("maintenance_type", sa.String(length=50), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("odometer", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("cost", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("next_due_date", sa.Date(), nullable=True),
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
        sa.CheckConstraint(
            "cost IS NULL OR cost >= 0",
            name="ck_maintenance_cost_non_negative",
        ),
        sa.CheckConstraint(
            "odometer IS NULL OR odometer >= 0",
            name="ck_maintenance_odometer_non_negative",
        ),
        sa.CheckConstraint(
            "end_date >= start_date",
            name="ck_maintenance_dates_ordered",
        ),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_maintenance_vehicle_id"),
        "maintenance",
        ["vehicle_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_maintenance_start_date"),
        "maintenance",
        ["start_date"],
        unique=False,
    )
    op.create_index(
        op.f("ix_maintenance_next_due_date"),
        "maintenance",
        ["next_due_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_maintenance_next_due_date"), table_name="maintenance"
    )
    op.drop_index(
        op.f("ix_maintenance_start_date"), table_name="maintenance"
    )
    op.drop_index(
        op.f("ix_maintenance_vehicle_id"), table_name="maintenance"
    )
    op.drop_table("maintenance")

    op.drop_index(
        op.f("ix_incidents_schedule_id"), table_name="incidents"
    )
    op.drop_index(op.f("ix_incidents_trip_id"), table_name="incidents")
    op.drop_index(op.f("ix_incidents_driver_id"), table_name="incidents")
    op.drop_index(op.f("ix_incidents_vehicle_id"), table_name="incidents")
    op.drop_index(op.f("ix_incidents_occurred_at"), table_name="incidents")
    op.drop_index(op.f("ix_incidents_category"), table_name="incidents")
    op.drop_index(
        op.f("ix_incidents_incident_type"), table_name="incidents"
    )
    op.drop_table("incidents")
