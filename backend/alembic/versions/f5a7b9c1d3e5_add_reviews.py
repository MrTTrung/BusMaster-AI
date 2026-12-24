"""Vehicle and driver reviews from completed trips (Smart Mobility SM-E2)

Revision ID: f5a7b9c1d3e5
Revises: e3f5a7b9c1d3
Create Date: 2026-12-24

Decision SM-05: reviews only after a completed trip, separate reviews for
the vehicle and the driver, no duplicates, no fake reviews.
- A review comes from exactly one source: a COMPLETED Shared Ride booking
  or a COMPLETED Charter trip of the reviewing customer (checked by the
  service; the source and subject are database-linked).
- One review per source and subject (partial unique indexes).
- The vehicle/driver is taken from the source, never from the client.
- Moderation hides a review (with reason); nothing is deleted or edited.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "f5a7b9c1d3e5"
down_revision = "e3f5a7b9c1d3"
branch_labels = None
depends_on = None

RLS_TABLES = ("reviews",)
UUID = postgresql.UUID(as_uuid=True)


def _fk(cols, parent, name):
    return sa.ForeignKeyConstraint(["organization_id", *cols], [f"{parent}.organization_id", f"{parent}.id"], name=name)


def upgrade() -> None:
    op.create_table(
        "reviews",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("organization_id", UUID, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("subject_type", sa.String(10), nullable=False),
        sa.Column("vehicle_id", UUID, nullable=True),
        sa.Column("driver_id", UUID, nullable=True),
        sa.Column("ride_booking_id", UUID, nullable=True),
        sa.Column("charter_trip_id", UUID, nullable=True),
        sa.Column("customer_id", UUID, nullable=False),
        sa.Column("rating", sa.SmallInteger(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("status", sa.String(10), nullable=False, server_default="VISIBLE"),
        sa.Column("hidden_reason", sa.Text(), nullable=True),
        sa.Column("hidden_by", UUID, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("hidden_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        _fk(["vehicle_id"], "vehicles", "fk_reviews_org_vehicle"),
        _fk(["driver_id"], "drivers", "fk_reviews_org_driver"),
        _fk(["ride_booking_id"], "ride_bookings", "fk_reviews_org_ride_booking"),
        _fk(["charter_trip_id"], "trips", "fk_reviews_org_trip"),
        _fk(["customer_id"], "customers", "fk_reviews_org_customer"),
        sa.CheckConstraint("subject_type IN ('VEHICLE', 'DRIVER')", name="ck_reviews_subject_type"),
        sa.CheckConstraint("(subject_type = 'VEHICLE' AND vehicle_id IS NOT NULL AND driver_id IS NULL) OR "
                           "(subject_type = 'DRIVER' AND driver_id IS NOT NULL AND vehicle_id IS NULL)",
                           name="ck_reviews_subject"),
        sa.CheckConstraint("(ride_booking_id IS NULL) <> (charter_trip_id IS NULL)", name="ck_reviews_one_source"),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating"),
        sa.CheckConstraint("status IN ('VISIBLE', 'HIDDEN')", name="ck_reviews_status"),
        sa.CheckConstraint("(status = 'HIDDEN') = (hidden_at IS NOT NULL)", name="ck_reviews_hidden"),
    )
    op.create_index("ix_reviews_organization_id", "reviews", ["organization_id"])
    op.create_index("ix_reviews_vehicle", "reviews", ["vehicle_id"])
    op.create_index("ix_reviews_driver", "reviews", ["driver_id"])
    op.create_index("uq_reviews_ride_booking_subject", "reviews", ["ride_booking_id", "subject_type"], unique=True,
                    postgresql_where=sa.text("ride_booking_id IS NOT NULL"))
    op.create_index("uq_reviews_charter_trip_subject", "reviews", ["charter_trip_id", "subject_type"], unique=True,
                    postgresql_where=sa.text("charter_trip_id IS NOT NULL"))

    from app.db.rls import grant_statements, policy_statements  # noqa: E402 - frozen list passed explicitly

    for statement in [*policy_statements(RLS_TABLES, include_organizations=False),
                      *grant_statements(RLS_TABLES, include_shared=False)]:
        op.execute(statement)


def downgrade() -> None:
    op.drop_table("reviews")
