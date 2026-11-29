"""add price_rules table

Revision ID: c7e2f4b9d1a3
Revises: b3d1e6f8a4c2
Create Date: 2026-11-03 02:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "c7e2f4b9d1a3"
down_revision: Union[str, None] = "b3d1e6f8a4c2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "price_rules",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("vehicle_type", sa.String(length=50), nullable=True),
        sa.Column("seat_capacity", sa.Integer(), nullable=True),
        # The pricing formula is unresolved (Q5). The payload is opaque JSON
        # data; no tariff, default or money column is invented.
        sa.Column(
            "rule_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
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
            "(vehicle_type IS NULL) <> (seat_capacity IS NULL)",
            name="ck_price_rules_single_selector",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_price_rules_vehicle_type"),
        "price_rules",
        ["vehicle_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_price_rules_seat_capacity"),
        "price_rules",
        ["seat_capacity"],
        unique=False,
    )
    op.create_index(
        op.f("ix_price_rules_is_active"),
        "price_rules",
        ["is_active"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_price_rules_is_active"), table_name="price_rules"
    )
    op.drop_index(
        op.f("ix_price_rules_seat_capacity"), table_name="price_rules"
    )
    op.drop_index(
        op.f("ix_price_rules_vehicle_type"), table_name="price_rules"
    )
    op.drop_table("price_rules")
