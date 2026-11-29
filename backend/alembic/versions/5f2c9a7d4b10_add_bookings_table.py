"""add bookings table

Revision ID: 5f2c9a7d4b10
Revises: 18c3bebc33a3
Create Date: 2026-11-02 22:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "5f2c9a7d4b10"
down_revision: Union[str, None] = "18c3bebc33a3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "bookings",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("customer_id", sa.UUID(), nullable=False),
        sa.Column("pickup_address", sa.Text(), nullable=False),
        sa.Column("destination", sa.Text(), nullable=False),
        sa.Column(
            "departure_time", sa.DateTime(timezone=True), nullable=False
        ),
        sa.Column(
            "return_time", sa.DateTime(timezone=True), nullable=True
        ),
        sa.Column("passenger_count", sa.Integer(), nullable=False),
        sa.Column("requested_seat_capacity", sa.Integer(), nullable=False),
        sa.Column(
            "quoted_price", sa.Numeric(precision=12, scale=2), nullable=True
        ),
        sa.Column(
            "confirmed_price", sa.Numeric(precision=12, scale=2), nullable=True
        ),
        # Status values and transitions are unresolved. This is a plain
        # VARCHAR, matching the driver status approach; no enum is created.
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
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
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_bookings_customer_id"),
        "bookings",
        ["customer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_bookings_status"), "bookings", ["status"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_bookings_status"), table_name="bookings")
    op.drop_index(op.f("ix_bookings_customer_id"), table_name="bookings")
    op.drop_table("bookings")
