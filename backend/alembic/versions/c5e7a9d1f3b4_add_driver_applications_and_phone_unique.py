"""add driver_applications and unique account phone (TASK 21)

- users: one account per phone number. The check uses the canonical form
  (+84xxxxxxxxx is the same number as 0xxxxxxxxx). Accounts without a phone
  are still allowed. The upgrade stops with a clear message if existing
  accounts already share a number; it never changes or deletes data.
- driver_applications: CUSTOMER requests to become a driver, reviewed by an
  ADMIN. At most one PENDING application per account.

Revision ID: c5e7a9d1f3b4
Revises: b9e3f1a7c5d2
Create Date: 2026-12-22 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c5e7a9d1f3b4"
down_revision: Union[str, None] = "b9e3f1a7c5d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CANONICAL_PHONE = "regexp_replace(phone, '^\\+84', '0')"


def upgrade() -> None:
    bind = op.get_bind()
    duplicates = bind.execute(
        sa.text(
            f"SELECT count(*) FROM (SELECT {CANONICAL_PHONE} FROM users "
            "WHERE phone IS NOT NULL GROUP BY 1 HAVING count(*) > 1) d"
        )
    ).scalar()
    if duplicates:
        raise RuntimeError(
            f"{duplicates} phone number(s) are shared by several accounts. Give each "
            "account its own number (or clear it) before running this migration."
        )
    op.execute(
        f"CREATE UNIQUE INDEX uq_users_phone_canonical ON users ({CANONICAL_PHONE}) "
        "WHERE phone IS NOT NULL"
    )

    op.create_table(
        "driver_applications",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=50), nullable=False),
        sa.Column("license_number", sa.String(length=50), nullable=False),
        sa.Column("license_class", sa.String(length=10), nullable=False),
        sa.Column("license_expiry", sa.Date(), nullable=False),
        sa.Column("experience_years", sa.Integer(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="PENDING"),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.UUID(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("driver_id", sa.UUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED')",
            name="ck_driver_applications_status",
        ),
        sa.CheckConstraint(
            "experience_years >= 0 AND experience_years <= 60",
            name="ck_driver_applications_experience",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["driver_id"], ["drivers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_driver_applications_user_id", "driver_applications", ["user_id"])
    op.create_index("ix_driver_applications_status", "driver_applications", ["status"])
    op.create_index(
        "uq_driver_applications_one_pending_per_user",
        "driver_applications",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("status = 'PENDING'"),
    )


def downgrade() -> None:
    op.drop_index("uq_driver_applications_one_pending_per_user", table_name="driver_applications")
    op.drop_index("ix_driver_applications_status", table_name="driver_applications")
    op.drop_index("ix_driver_applications_user_id", table_name="driver_applications")
    op.drop_table("driver_applications")
    op.execute("DROP INDEX IF EXISTS uq_users_phone_canonical")
