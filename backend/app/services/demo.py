"""Demo organizations (SM-K): their data is for showing the product only.

Nothing in a demo organization can be booked. The flag is set by the owner
role when the organization is created (create_organization --demo).
"""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.organization import Organization

DEMO_REFUSAL = "Demo data cannot be booked"
DEMO_NOT_HERE = "Demo organizations are not available on this deployment"


def is_demo(db: Session, organization_id: uuid.UUID) -> bool:
    org = db.get(Organization, organization_id)
    return bool(org is not None and org.is_demo)


def refuse_on_production(organization: Organization | None) -> None:
    """SM-K-Q3: a demo organization never operates on a production deployment (403)."""
    if organization is not None and organization.is_demo and not settings.demo_allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=DEMO_NOT_HERE)
