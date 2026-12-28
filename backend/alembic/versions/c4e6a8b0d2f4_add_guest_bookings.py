"""Guest booking: booking code and idempotency key of a Shared Ride booking made without an account

Revision ID: c4e6a8b0d2f4
Revises: b2d4f6a8c0e2
Create Date: 2026-12-28

Additive only: one new table, no change to an existing table, column or row.
The booking itself is an ordinary ride_bookings row (booked_by NULL); the
passenger is a customers row without a user account. Tenant-scoped with a
composite foreign key and FORCE row-level security, like the other tables.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c4e6a8b0d2f4"
down_revision = "b2d4f6a8c0e2"
branch_labels = None
depends_on = None

RLS_TABLES = ("ride_guest_bookings",)
UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.create_table(
        "ride_guest_bookings",
        sa.Column("booking_id", UUID, nullable=False),
        sa.Column("organization_id", UUID, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("booking_code", sa.String(10), nullable=False),
        sa.Column("idempotency_key", UUID, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("booking_id", name="pk_ride_guest_bookings"),
        sa.UniqueConstraint("booking_code", name="uq_ride_guest_bookings_code"),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_ride_guest_bookings_org_key"),
        sa.ForeignKeyConstraint(["organization_id", "booking_id"],
                                ["ride_bookings.organization_id", "ride_bookings.id"],
                                name="fk_ride_guest_bookings_org_booking"),
        sa.CheckConstraint("booking_code ~ '^[2-9A-HJ-NP-Z]{10}$'", name="ck_ride_guest_bookings_code"),
    )
    op.create_index("ix_ride_guest_bookings_organization_id", "ride_guest_bookings", ["organization_id"])

    from app.db.rls import grant_statements, policy_statements  # noqa: E402 - frozen list passed explicitly

    for statement in [*policy_statements(RLS_TABLES, include_organizations=False),
                      *grant_statements(RLS_TABLES, include_shared=False)]:
        op.execute(statement)


def downgrade() -> None:
    op.drop_table("ride_guest_bookings")
