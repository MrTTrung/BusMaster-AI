"""users.branch_id: branch assignment of STAFF accounts (Smart Mobility SM-A2)

Revision ID: a2c4e6f8b0d1
Revises: f2b3c4d5e6a7
Create Date: 2026-12-24

Decision SM-02 (docs/BUSINESS_DECISION_MATRIX.md §14): STAFF works only in
the branch assigned to it; ADMIN sees every branch of its company.

- users.branch_id: nullable. Existing accounts keep NULL (no branch), so no
  data changes. The composite key (organization_id, branch_id) -> branches
  keeps the branch inside the user's own company at the database level.
- Row-level security on users is unchanged (the table already has it).
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "a2c4e6f8b0d1"
down_revision = "f2b3c4d5e6a7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_index("ix_users_branch_id", "users", ["branch_id"])
    op.create_foreign_key(
        "fk_users_org_branch", "users", "branches",
        ["organization_id", "branch_id"], ["organization_id", "id"],
    )


def downgrade() -> None:
    op.drop_constraint("fk_users_org_branch", "users", type_="foreignkey")
    op.drop_index("ix_users_branch_id", table_name="users")
    op.drop_column("users", "branch_id")
