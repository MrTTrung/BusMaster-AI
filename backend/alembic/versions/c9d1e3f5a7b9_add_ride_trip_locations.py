"""Live Trip: positions sent by the assigned driver's app (Smart Mobility Phase C)

Revision ID: c9d1e3f5a7b9
Revises: b5c7d9e1f3a5
Create Date: 2026-12-24

Design: docs/enterprise/SMART_MOBILITY_ARCHITECTURE.md §5. Only real positions
reported by the driver's device are stored; nothing is simulated (SM-06).
Append-only for the runtime role (SELECT, INSERT): a position is never edited.
recorded_at is the device time, received_at the server time.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c9d1e3f5a7b9"
down_revision = "b5c7d9e1f3a5"
branch_labels = None
depends_on = None

RLS_TABLES = ("ride_trip_locations",)
UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.create_table(
        "ride_trip_locations",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("organization_id", UUID, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("ride_trip_id", UUID, nullable=False),
        sa.Column("lat", sa.Numeric(9, 6), nullable=False),
        sa.Column("lng", sa.Numeric(9, 6), nullable=False),
        sa.Column("accuracy_m", sa.Numeric(8, 1), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("reported_by", UUID, sa.ForeignKey("users.id"), nullable=False),
        sa.ForeignKeyConstraint(["organization_id", "ride_trip_id"], ["ride_trips.organization_id", "ride_trips.id"],
                                name="fk_ride_trip_locations_org_trip", ondelete="CASCADE"),
        sa.CheckConstraint("lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180", name="ck_ride_trip_locations_coords"),
        sa.CheckConstraint("accuracy_m IS NULL OR accuracy_m >= 0", name="ck_ride_trip_locations_accuracy"),
    )
    op.create_index("ix_ride_trip_locations_organization_id", "ride_trip_locations", ["organization_id"])
    op.create_index("ix_ride_trip_locations_trip_time", "ride_trip_locations", ["ride_trip_id", "recorded_at"])

    from app.db.rls import grant_statements, policy_statements  # noqa: E402 - frozen list passed explicitly

    for statement in [*policy_statements(RLS_TABLES, include_organizations=False),
                      *grant_statements(RLS_TABLES, include_shared=False)]:
        op.execute(statement)


def downgrade() -> None:
    op.drop_table("ride_trip_locations")  # policies and grants go with the table
