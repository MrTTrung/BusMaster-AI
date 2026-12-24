"""Tenant (organization) ownership for business tables (enterprise Q-01).

Every business table carries ``organization_id``. Queries are filtered and new
rows are stamped by ``app.core.tenancy``; the database itself refuses a row
that references another organization's row through composite foreign keys
``(organization_id, parent_id) -> parent (organization_id, id)`` created in
migration ``e1a2b3c4d5f6``. Those composite keys live in the migration only:
the models keep their single-column foreign keys so relationships stay simple.
"""

import uuid

from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, declared_attr, mapped_column


class TenantScoped:
    """Mixin: the row belongs to exactly one organization, never changed."""

    @declared_attr
    def organization_id(cls) -> Mapped[uuid.UUID]:
        return mapped_column(
            UUID(as_uuid=True),
            ForeignKey("organizations.id"),
            nullable=False,
            index=True,
        )
