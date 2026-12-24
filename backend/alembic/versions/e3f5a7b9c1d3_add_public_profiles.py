"""Driver and vehicle public profiles with ADMIN approval (Smart Mobility SM-D2)

Revision ID: e3f5a7b9c1d3
Revises: d1e3f5a7b9c1
Create Date: 2026-12-24

Decision SM-04: a profile is public only after ADMIN approval, important
changes are reviewed again, and no phone, document or other sensitive data
is published. Each row keeps the editable content and, separately, the
last approved snapshot (published): the public only ever sees the snapshot,
so an edit waiting for review never replaces what was approved.
Photos are not here: file storage is not approved (Q-04, SM-D3).
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "e3f5a7b9c1d3"
down_revision = "d1e3f5a7b9c1"
branch_labels = None
depends_on = None

RLS_TABLES = ("vehicle_profiles", "driver_profiles")
STATUSES = ("DRAFT", "PENDING_REVIEW", "APPROVED", "REJECTED")
UUID = postgresql.UUID(as_uuid=True)
JSONB = postgresql.JSONB()


def _workflow(table):
    return [
        sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT"),
        sa.Column("published", JSONB, nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by", UUID, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("updated_by", UUID, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("status IN (" + ", ".join(repr(s) for s in STATUSES) + ")", name=f"ck_{table}_status"),
        sa.CheckConstraint("(published IS NULL) = (published_at IS NULL)", name=f"ck_{table}_published"),
    ]


def upgrade() -> None:
    op.create_table(
        "vehicle_profiles",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("organization_id", UUID, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("vehicle_id", UUID, nullable=False),
        sa.Column("headline", sa.String(120), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("amenities", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        *_workflow("vehicle_profiles"),
        sa.ForeignKeyConstraint(["organization_id", "vehicle_id"], ["vehicles.organization_id", "vehicles.id"],
                                name="fk_vehicle_profiles_org_vehicle"),
        sa.UniqueConstraint("vehicle_id", name="uq_vehicle_profiles_vehicle"),
    )
    op.create_table(
        "driver_profiles",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("organization_id", UUID, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("driver_id", UUID, nullable=False),
        sa.Column("display_name", sa.String(80), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("years_experience", sa.Integer(), nullable=True),
        sa.Column("languages", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        *_workflow("driver_profiles"),
        sa.ForeignKeyConstraint(["organization_id", "driver_id"], ["drivers.organization_id", "drivers.id"],
                                name="fk_driver_profiles_org_driver"),
        sa.UniqueConstraint("driver_id", name="uq_driver_profiles_driver"),
        sa.CheckConstraint("years_experience IS NULL OR years_experience BETWEEN 0 AND 60",
                           name="ck_driver_profiles_years"),
    )
    for table in RLS_TABLES:
        op.create_index(f"ix_{table}_organization_id", table, ["organization_id"])
        op.create_index(f"ix_{table}_status", table, ["status"])

    from app.db.rls import grant_statements, policy_statements  # noqa: E402 - frozen list passed explicitly

    for statement in [*policy_statements(RLS_TABLES, include_organizations=False),
                      *grant_statements(RLS_TABLES, include_shared=False)]:
        op.execute(statement)


def downgrade() -> None:
    for table in reversed(RLS_TABLES):
        op.drop_table(table)
