"""Demo organizations (SM-K): organizations.is_demo

Revision ID: c1d3e5f7a9b2
Revises: b9c1d3e5f7a9
Create Date: 2026-12-24

Demo data lives in its own organization, separated from real companies by
tenant isolation (RLS). is_demo marks such an organization: nothing in it can
be booked (Shared Ride tickets and charter requests are refused). Only the
owner role sets it (create_organization --demo); the runtime role keeps
SELECT on organizations and UPDATE on its company-settings columns only.
"""

from alembic import op
import sqlalchemy as sa

revision = "c1d3e5f7a9b2"
down_revision = "b9c1d3e5f7a9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("organizations", sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")))


def downgrade() -> None:
    op.drop_column("organizations", "is_demo")
