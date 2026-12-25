"""Social Mobility: follows, likes, saves, comments, reports, notifications

Revision ID: b2d4f6a8c0e2
Revises: d3e5f7a9b1c4
Create Date: 2026-12-25

Design: docs/enterprise/SOCIAL_MOBILITY_SPEC.md. Additive only: no existing
table, column or row changes. A "post" is an existing ride_trip, so no trip
data is copied. Every table is tenant-scoped with composite foreign keys per
company and FORCE row-level security, like the Shared Ride tables.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "b2d4f6a8c0e2"
down_revision = "d3e5f7a9b1c4"
branch_labels = None
depends_on = None

RLS_TABLES = ("operator_follows", "social_trip_likes", "social_trip_saves", "social_comments",
              "social_reports", "notifications")
COMMENT_STATUSES = ("VISIBLE", "HIDDEN", "DELETED")
REPORT_REASONS = ("SPAM", "ABUSE", "PRIVACY", "IMPERSONATION", "OTHER")
REPORT_STATUSES = ("OPEN", "ACTIONED", "DISMISSED")
UUID = postgresql.UUID(as_uuid=True)


def _fk(cols, parent, name, ondelete=None):
    return sa.ForeignKeyConstraint(["organization_id", *cols], [f"{parent}.organization_id", f"{parent}.id"],
                                   name=name, ondelete=ondelete)


def _org():
    return sa.Column("organization_id", UUID, sa.ForeignKey("organizations.id"), nullable=False)


def _created():
    return sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"))


def _in(column, values):
    return f"{column} IN (" + ", ".join(repr(v) for v in values) + ")"


def upgrade() -> None:
    op.create_table(
        "operator_follows",
        _org(),
        sa.Column("user_id", UUID, nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("organization_id", "user_id", name="pk_operator_follows"),
        _fk(["user_id"], "users", "fk_operator_follows_org_user"),
    )
    for table, name in (("social_trip_likes", "likes"), ("social_trip_saves", "saves")):
        op.create_table(
            table,
            _org(),
            sa.Column("ride_trip_id", UUID, nullable=False),
            sa.Column("user_id", UUID, nullable=False),
            _created(),
            sa.PrimaryKeyConstraint("ride_trip_id", "user_id", name=f"pk_social_trip_{name}"),
            _fk(["ride_trip_id"], "ride_trips", f"fk_social_trip_{name}_org_trip"),
            _fk(["user_id"], "users", f"fk_social_trip_{name}_org_user"),
        )
        op.create_index(f"ix_social_trip_{name}_user", table, ["user_id", "created_at"])

    op.create_table(
        "social_comments",
        sa.Column("id", UUID, primary_key=True),
        _org(),
        sa.Column("ride_trip_id", UUID, nullable=False),
        sa.Column("author_id", UUID, nullable=False),
        sa.Column("parent_id", UUID, nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(10), nullable=False, server_default="VISIBLE"),
        sa.Column("moderation_reason", sa.Text(), nullable=True),
        sa.Column("moderated_by", UUID, nullable=True),
        sa.Column("moderated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("edited_at", sa.DateTime(timezone=True), nullable=True),
        _created(),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("organization_id", "id", name="uq_social_comments_org_id"),
        _fk(["ride_trip_id"], "ride_trips", "fk_social_comments_org_trip"),
        _fk(["author_id"], "users", "fk_social_comments_org_author"),
        _fk(["moderated_by"], "users", "fk_social_comments_org_moderator"),
        _fk(["parent_id"], "social_comments", "fk_social_comments_org_parent"),
        sa.CheckConstraint(_in("status", COMMENT_STATUSES), name="ck_social_comments_status"),
        sa.CheckConstraint("length(btrim(body)) BETWEEN 1 AND 1000", name="ck_social_comments_body"),
        sa.CheckConstraint("parent_id IS NULL OR parent_id <> id", name="ck_social_comments_parent"),
        sa.CheckConstraint("status <> 'HIDDEN' OR (moderation_reason IS NOT NULL AND moderated_by IS NOT NULL)",
                           name="ck_social_comments_hidden_reason"),
    )
    op.create_index("ix_social_comments_trip", "social_comments", ["ride_trip_id", "created_at"])
    op.create_index("ix_social_comments_parent", "social_comments", ["parent_id"])
    op.create_index("ix_social_comments_author", "social_comments", ["author_id", "created_at"])

    op.create_table(
        "social_reports",
        sa.Column("id", UUID, primary_key=True),
        _org(),
        sa.Column("comment_id", UUID, nullable=False),
        sa.Column("reporter_id", UUID, nullable=False),
        sa.Column("reason", sa.String(20), nullable=False),
        sa.Column("note", sa.String(500), nullable=True),
        sa.Column("status", sa.String(10), nullable=False, server_default="OPEN"),
        sa.Column("handled_by", UUID, nullable=True),
        sa.Column("handled_at", sa.DateTime(timezone=True), nullable=True),
        _created(),
        sa.UniqueConstraint("comment_id", "reporter_id", name="uq_social_reports_comment_reporter"),
        _fk(["comment_id"], "social_comments", "fk_social_reports_org_comment"),
        _fk(["reporter_id"], "users", "fk_social_reports_org_reporter"),
        _fk(["handled_by"], "users", "fk_social_reports_org_handler"),
        sa.CheckConstraint(_in("reason", REPORT_REASONS), name="ck_social_reports_reason"),
        sa.CheckConstraint(_in("status", REPORT_STATUSES), name="ck_social_reports_status"),
        sa.CheckConstraint("(status = 'OPEN') = (handled_at IS NULL)", name="ck_social_reports_handled"),
    )
    op.create_index("ix_social_reports_status", "social_reports", ["status", "created_at"])

    op.create_table(
        "notifications",
        sa.Column("id", UUID, primary_key=True),
        _org(),
        sa.Column("user_id", UUID, nullable=False),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.String(500), nullable=True),
        sa.Column("link", sa.String(300), nullable=True),
        sa.Column("ride_trip_id", UUID, nullable=True),
        sa.Column("comment_id", UUID, nullable=True),
        _created(),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        _fk(["user_id"], "users", "fk_notifications_org_user"),
        _fk(["ride_trip_id"], "ride_trips", "fk_notifications_org_trip"),
        _fk(["comment_id"], "social_comments", "fk_notifications_org_comment"),
        sa.CheckConstraint("length(btrim(title)) > 0", name="ck_notifications_title"),
        sa.CheckConstraint("link IS NULL OR link LIKE '/%'", name="ck_notifications_link_internal"),
    )
    op.create_index("ix_notifications_user_created", "notifications", ["user_id", "created_at"])
    op.create_index("ix_notifications_user_unread", "notifications", ["user_id"],
                    postgresql_where=sa.text("read_at IS NULL"))

    for table in RLS_TABLES:
        op.create_index(f"ix_{table}_organization_id", table, ["organization_id"])

    from app.db.rls import grant_statements, policy_statements  # noqa: E402 - frozen list passed explicitly

    for statement in [*policy_statements(RLS_TABLES, include_organizations=False),
                      *grant_statements(RLS_TABLES, include_shared=False)]:
        op.execute(statement)


def downgrade() -> None:
    for table in reversed(RLS_TABLES):
        op.drop_table(table)
