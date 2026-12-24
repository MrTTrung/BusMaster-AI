"""add organizations, branches and organization_id on every business table (enterprise Q-01)

- organizations: one row per company (tenant). A "default" organization is
  created and every existing row is assigned to it, so a single-operator
  installation keeps working unchanged.
- branches: branches of an organization.
- organization_id (NOT NULL, indexed) on the 15 business tables, with
  UNIQUE (organization_id, id) so that children can reference it.
- Composite foreign keys (organization_id, parent_id) -> parent
  (organization_id, id): the database refuses a row that points at another
  organization's row. The original single-column foreign keys are kept.
- vehicles.license_plate and drivers.license_number become unique per
  organization instead of globally.

No row is deleted or changed except for the new column. Downgrade removes the
new tables and columns (organization assignment is lost) and restores the
global unique indexes; it stops if two organizations share a plate or a
licence number.

Revision ID: e1a2b3c4d5f6
Revises: c5e7a9d1f3b4
Create Date: 2026-12-24 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "e1a2b3c4d5f6"
down_revision: Union[str, None] = "c5e7a9d1f3b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TENANT_TABLES = (
    "users", "customers", "drivers", "driver_applications", "vehicles", "bookings",
    "trips", "trip_stops", "schedules", "price_rules", "payments", "refunds",
    "incidents", "maintenance", "audit_logs",
)

# (child table, child column, parent table). Foreign keys with ON DELETE SET NULL
# (audit_logs.actor_user_id, driver_applications.reviewed_by) are left single-column:
# SET NULL on a composite key would also clear organization_id.
COMPOSITE_FKS = (
    ("customers", "user_id", "users"),
    ("drivers", "user_id", "users"),
    ("driver_applications", "user_id", "users"),
    ("driver_applications", "driver_id", "drivers"),
    ("bookings", "customer_id", "customers"),
    ("trips", "booking_id", "bookings"),
    ("trips", "vehicle_id", "vehicles"),
    ("trips", "driver_id", "drivers"),
    ("trip_stops", "trip_id", "trips"),
    ("schedules", "vehicle_id", "vehicles"),
    ("schedules", "driver_id", "drivers"),
    ("schedules", "trip_id", "trips"),
    ("schedules", "booking_id", "bookings"),
    ("payments", "booking_id", "bookings"),
    ("refunds", "payment_id", "payments"),
    ("incidents", "vehicle_id", "vehicles"),
    ("incidents", "driver_id", "drivers"),
    ("incidents", "trip_id", "trips"),
    ("incidents", "schedule_id", "schedules"),
    ("maintenance", "vehicle_id", "vehicles"),
)


def _fk_name(child: str, column: str) -> str:
    return f"fk_{child}_org_{column}"


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_organizations_code", "organizations", ["code"], unique=True)
    op.execute(
        "INSERT INTO organizations (id, code, name) "
        "VALUES (gen_random_uuid(), 'default', 'Default organization')"
    )

    op.create_table(
        "branches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("organization_id", "code", name="uq_branches_org_code"),
        sa.UniqueConstraint("organization_id", "id", name="uq_branches_org_id"),
    )
    op.create_index("ix_branches_organization_id", "branches", ["organization_id"])

    for table in TENANT_TABLES:
        op.add_column(table, sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=True))
        op.execute(
            f"UPDATE {table} SET organization_id = "
            "(SELECT id FROM organizations WHERE code = 'default')"
        )
        op.alter_column(table, "organization_id", nullable=False)
        op.create_foreign_key(
            f"fk_{table}_organization_id", table, "organizations", ["organization_id"], ["id"]
        )
        op.create_index(f"ix_{table}_organization_id", table, ["organization_id"])
        op.create_unique_constraint(f"uq_{table}_org_id", table, ["organization_id", "id"])

    for child, column, parent in COMPOSITE_FKS:
        op.create_foreign_key(
            _fk_name(child, column), child, parent,
            ["organization_id", column], ["organization_id", "id"],
        )

    op.drop_index("ix_vehicles_license_plate", table_name="vehicles")
    op.create_index("ix_vehicles_license_plate", "vehicles", ["license_plate"])
    op.create_unique_constraint(
        "uq_vehicles_org_license_plate", "vehicles", ["organization_id", "license_plate"]
    )
    op.drop_index("ix_drivers_license_number", table_name="drivers")
    op.create_index("ix_drivers_license_number", "drivers", ["license_number"])
    op.create_unique_constraint(
        "uq_drivers_org_license_number", "drivers", ["organization_id", "license_number"]
    )


def downgrade() -> None:
    bind = op.get_bind()
    for table, column in (("vehicles", "license_plate"), ("drivers", "license_number")):
        shared = bind.execute(
            sa.text(f"SELECT count(*) FROM (SELECT {column} FROM {table} GROUP BY 1 HAVING count(*) > 1) d")
        ).scalar()
        if shared:
            raise RuntimeError(
                f"{shared} {column} value(s) are used by several organizations; "
                "the global unique index cannot be restored."
            )

    op.drop_constraint("uq_drivers_org_license_number", "drivers", type_="unique")
    op.drop_index("ix_drivers_license_number", table_name="drivers")
    op.create_index("ix_drivers_license_number", "drivers", ["license_number"], unique=True)
    op.drop_constraint("uq_vehicles_org_license_plate", "vehicles", type_="unique")
    op.drop_index("ix_vehicles_license_plate", table_name="vehicles")
    op.create_index("ix_vehicles_license_plate", "vehicles", ["license_plate"], unique=True)

    for child, column, _parent in COMPOSITE_FKS:
        op.drop_constraint(_fk_name(child, column), child, type_="foreignkey")
    for table in TENANT_TABLES:
        op.drop_constraint(f"uq_{table}_org_id", table, type_="unique")
        op.drop_index(f"ix_{table}_organization_id", table_name=table)
        op.drop_constraint(f"fk_{table}_organization_id", table, type_="foreignkey")
        op.drop_column(table, "organization_id")

    op.drop_index("ix_branches_organization_id", table_name="branches")
    op.drop_table("branches")
    op.drop_index("ix_organizations_code", table_name="organizations")
    op.drop_table("organizations")
