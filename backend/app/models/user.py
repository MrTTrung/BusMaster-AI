import uuid
from datetime import datetime
from sqlalchemy import Boolean, String, DateTime, Enum, ForeignKeyConstraint, Index, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.tenant import TenantScoped


class User(TenantScoped, Base):
    __tablename__ = "users"
    __table_args__ = (
        # TASK 21: one account per phone number, compared in canonical form
        # (+84... equals 0...). Accounts without a phone are allowed.
        Index(
            "uq_users_phone_canonical",
            func.regexp_replace(text("phone"), "^\\+84", "0"),
            unique=True,
            postgresql_where=text("phone IS NOT NULL"),
        ),
        # SM-A2: the branch belongs to the user's own company (composite key).
        ForeignKeyConstraint(
            ["organization_id", "branch_id"], ["branches.organization_id", "branches.id"],
            name="fk_users_org_branch",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        Enum("ADMIN", "STAFF", "DRIVER", "CUSTOMER", name="user_role", create_type=False),
        nullable=False,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # SM-A2: branch of a STAFF account (ADMIN sees every branch; NULL = none).
    branch_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    driver = relationship("Driver", back_populates="user", uselist=False)
    customer = relationship("Customer", back_populates="user", uselist=False)
