"""Stop approval basis (SM-K-Q1, approved 2026-12-25)

Revision ID: d3e5f7a9b1c4
Revises: c1d3e5f7a9b2
Create Date: 2026-12-25

A Shared Ride stop is approved only with a recorded basis: the approving
authority or unit, the reference (document number or other basis), and
optionally the document date and a note. approved_by / approved_at already
exist. The rule is enforced by the API and the service, not by a CHECK
constraint: stops approved before this migration have no basis, and a CHECK
would refuse every later edit of those rows. They show "basis not recorded"
and get one when an ADMIN approves them again.
"""

from alembic import op
import sqlalchemy as sa

revision = "d3e5f7a9b1c4"
down_revision = "c1d3e5f7a9b2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("stops", sa.Column("approval_authority", sa.String(255), nullable=True))
    op.add_column("stops", sa.Column("approval_reference", sa.String(255), nullable=True))
    op.add_column("stops", sa.Column("approval_document_date", sa.Date(), nullable=True))
    op.add_column("stops", sa.Column("approval_note", sa.Text(), nullable=True))


def downgrade() -> None:
    for column in ("approval_note", "approval_document_date", "approval_reference", "approval_authority"):
        op.drop_column("stops", column)
