"""Blog: categories, posts with review, bookmarks (Smart Mobility SM-F1)

Revision ID: a7b9c1d3e5f7
Revises: f5a7b9c1d3e5
Create Date: 2026-12-24

BR-25: only reviewed posts are public; a DRIVER author can only submit,
ADMIN/STAFF review and publish. Like profiles (SM-04), a post keeps its
working copy and, separately, the last published snapshot, so an edit under
review never replaces what is public. Plain text only: images wait for file
storage (Q-04).
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "a7b9c1d3e5f7"
down_revision = "f5a7b9c1d3e5"
branch_labels = None
depends_on = None

RLS_TABLES = ("blog_categories", "blog_posts", "blog_bookmarks")
STATUSES = ("DRAFT", "PENDING_REVIEW", "PUBLISHED", "REJECTED")
UUID = postgresql.UUID(as_uuid=True)


def _fk(cols, parent, name):
    return sa.ForeignKeyConstraint(["organization_id", *cols], [f"{parent}.organization_id", f"{parent}.id"], name=name)


def upgrade() -> None:
    op.create_table(
        "blog_categories",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("organization_id", UUID, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("organization_id", "id", name="uq_blog_categories_org_id"),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_blog_categories_name"),
    )
    op.create_index("uq_blog_categories_org_name", "blog_categories", ["organization_id", sa.text("lower(name)")], unique=True)
    op.create_table(
        "blog_posts",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("organization_id", UUID, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("author_id", UUID, nullable=False),
        sa.Column("category_id", UUID, nullable=True),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("excerpt", sa.String(300), nullable=True),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT"),
        sa.Column("published", postgresql.JSONB(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by", UUID, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        _fk(["author_id"], "users", "fk_blog_posts_org_author"),
        _fk(["category_id"], "blog_categories", "fk_blog_posts_org_category"),
        sa.UniqueConstraint("organization_id", "id", name="uq_blog_posts_org_id"),
        sa.CheckConstraint("status IN (" + ", ".join(repr(s) for s in STATUSES) + ")", name="ck_blog_posts_status"),
        sa.CheckConstraint("(published IS NULL) = (published_at IS NULL)", name="ck_blog_posts_published"),
        sa.CheckConstraint("length(btrim(title)) > 0", name="ck_blog_posts_title"),
    )
    op.create_index("ix_blog_posts_status", "blog_posts", ["status"])
    op.create_index("ix_blog_posts_author", "blog_posts", ["author_id"])
    op.create_index("ix_blog_posts_published_at", "blog_posts", ["published_at"])
    op.create_table(
        "blog_bookmarks",
        sa.Column("organization_id", UUID, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("user_id", UUID, primary_key=True),
        sa.Column("post_id", UUID, primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        _fk(["user_id"], "users", "fk_blog_bookmarks_org_user"),
        _fk(["post_id"], "blog_posts", "fk_blog_bookmarks_org_post"),
    )
    for table in RLS_TABLES:
        op.create_index(f"ix_{table}_organization_id", table, ["organization_id"])

    from app.db.rls import grant_statements, policy_statements  # noqa: E402 - frozen list passed explicitly

    for statement in [*policy_statements(RLS_TABLES, include_organizations=False),
                      *grant_statements(RLS_TABLES, include_shared=False)]:
        op.execute(statement)


def downgrade() -> None:
    for table in reversed(RLS_TABLES):
        op.drop_table(table)
