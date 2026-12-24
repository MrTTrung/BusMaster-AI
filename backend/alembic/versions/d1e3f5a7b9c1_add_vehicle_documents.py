"""Vehicle documents with expiry alerts (Smart Mobility SM-D1, decision part 3)

Revision ID: d1e3f5a7b9c1
Revises: c9d1e3f5a7b9
Create Date: 2026-12-24

One current document per (vehicle, type), except OTHER: a renewal updates the
row and the audit log keeps every earlier version and who verified it.
Status (PENDING_VERIFICATION / EXPIRED / EXPIRING / VALID) and the 30/15/7/1
day alerts are computed when read, so no background job is needed. No file
is stored: file storage is not approved yet (Q-04).
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "d1e3f5a7b9c1"
down_revision = "c9d1e3f5a7b9"
branch_labels = None
depends_on = None

RLS_TABLES = ("vehicle_documents",)
DOC_TYPES = ("REGISTRATION", "INSURANCE", "INSPECTION", "BADGE", "TRANSPORT_LICENSE", "OTHER")
UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.create_table(
        "vehicle_documents",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("organization_id", UUID, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("vehicle_id", UUID, nullable=False),
        sa.Column("doc_type", sa.String(30), nullable=False),
        sa.Column("title", sa.String(255), nullable=True),
        sa.Column("document_number", sa.String(100), nullable=True),
        sa.Column("issuer", sa.String(255), nullable=True),
        sa.Column("issued_on", sa.Date(), nullable=True),
        sa.Column("expires_on", sa.Date(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("verified_by", UUID, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", UUID, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["organization_id", "vehicle_id"], ["vehicles.organization_id", "vehicles.id"],
                                name="fk_vehicle_documents_org_vehicle"),
        sa.CheckConstraint("doc_type IN (" + ", ".join(repr(t) for t in DOC_TYPES) + ")", name="ck_vehicle_documents_type"),
        sa.CheckConstraint("expires_on IS NULL OR issued_on IS NULL OR expires_on >= issued_on",
                           name="ck_vehicle_documents_dates"),
        sa.CheckConstraint("(verified_by IS NULL) = (verified_at IS NULL)", name="ck_vehicle_documents_verified"),
        sa.CheckConstraint("doc_type <> 'OTHER' OR title IS NOT NULL", name="ck_vehicle_documents_other_title"),
    )
    op.create_index("ix_vehicle_documents_organization_id", "vehicle_documents", ["organization_id"])
    op.create_index("ix_vehicle_documents_expires_on", "vehicle_documents", ["expires_on"])
    op.create_index("uq_vehicle_documents_vehicle_type", "vehicle_documents", ["vehicle_id", "doc_type"], unique=True,
                    postgresql_where=sa.text("doc_type <> 'OTHER'"))

    from app.db.rls import grant_statements, policy_statements  # noqa: E402 - frozen list passed explicitly

    for statement in [*policy_statements(RLS_TABLES, include_organizations=False),
                      *grant_statements(RLS_TABLES, include_shared=False)]:
        op.execute(statement)


def downgrade() -> None:
    op.drop_table("vehicle_documents")  # policies and grants go with the table
