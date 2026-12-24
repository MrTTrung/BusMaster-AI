"""Vehicle running costs: fuel, tolls, other (ERP-1, decision Q-03)

Revision ID: b9c1d3e5f7a9
Revises: a7b9c1d3e5f7
Create Date: 2026-12-24

Q-03: no ledger and no payroll; record costs (fuel, tolls, vehicle costs)
so trip profit can later be computed from recorded data. A cost row is never
deleted or edited: a wrong entry is voided with a reason and entered again.
Optional link to the Charter trip or Shared Ride trip the cost belongs to.
Maintenance costs stay in the maintenance table and are only summed here.
Receipts (files) wait for storage (Q-04).
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "b9c1d3e5f7a9"
down_revision = "a7b9c1d3e5f7"
branch_labels = None
depends_on = None

RLS_TABLES = ("vehicle_costs",)
CATEGORIES = ("FUEL", "TOLL", "OTHER")
UUID = postgresql.UUID(as_uuid=True)


def _fk(cols, parent, name):
    return sa.ForeignKeyConstraint(["organization_id", *cols], [f"{parent}.organization_id", f"{parent}.id"], name=name)


def upgrade() -> None:
    op.create_table(
        "vehicle_costs",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("organization_id", UUID, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("vehicle_id", UUID, nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("incurred_on", sa.Date(), nullable=False),
        sa.Column("liters", sa.Numeric(10, 2), nullable=True),
        sa.Column("odometer", sa.Numeric(12, 1), nullable=True),
        sa.Column("charter_trip_id", UUID, nullable=True),
        sa.Column("ride_trip_id", UUID, nullable=True),
        sa.Column("note", sa.String(500), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="RECORDED"),
        sa.Column("void_reason", sa.Text(), nullable=True),
        sa.Column("voided_by", UUID, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_by", UUID, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        _fk(["vehicle_id"], "vehicles", "fk_vehicle_costs_org_vehicle"),
        _fk(["charter_trip_id"], "trips", "fk_vehicle_costs_org_trip"),
        _fk(["ride_trip_id"], "ride_trips", "fk_vehicle_costs_org_ride_trip"),
        sa.CheckConstraint("category IN (" + ", ".join(repr(c) for c in CATEGORIES) + ")", name="ck_vehicle_costs_category"),
        sa.CheckConstraint("amount > 0", name="ck_vehicle_costs_amount"),
        sa.CheckConstraint("liters IS NULL OR (category = 'FUEL' AND liters > 0)", name="ck_vehicle_costs_liters"),
        sa.CheckConstraint("odometer IS NULL OR odometer >= 0", name="ck_vehicle_costs_odometer"),
        sa.CheckConstraint("charter_trip_id IS NULL OR ride_trip_id IS NULL", name="ck_vehicle_costs_one_trip"),
        sa.CheckConstraint("status IN ('RECORDED', 'VOIDED')", name="ck_vehicle_costs_status"),
        sa.CheckConstraint("(status = 'VOIDED') = (voided_at IS NOT NULL)", name="ck_vehicle_costs_voided"),
    )
    op.create_index("ix_vehicle_costs_organization_id", "vehicle_costs", ["organization_id"])
    op.create_index("ix_vehicle_costs_vehicle_date", "vehicle_costs", ["vehicle_id", "incurred_on"])
    op.create_index("ix_vehicle_costs_charter_trip", "vehicle_costs", ["charter_trip_id"])
    op.create_index("ix_vehicle_costs_ride_trip", "vehicle_costs", ["ride_trip_id"])

    from app.db.rls import grant_statements, policy_statements  # noqa: E402 - frozen list passed explicitly

    for statement in [*policy_statements(RLS_TABLES, include_organizations=False),
                      *grant_statements(RLS_TABLES, include_shared=False)]:
        op.execute(statement)


def downgrade() -> None:
    op.drop_table("vehicle_costs")
