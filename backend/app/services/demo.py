"""Demo organizations (SM-K): their data is for showing the product only.

Nothing in a demo organization can be booked. The flag is set by the owner
role when the organization is created (create_organization --demo).
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.organization import Organization

DEMO_REFUSAL = "Demo data cannot be booked"


def is_demo(db: Session, organization_id: uuid.UUID) -> bool:
    org = db.get(Organization, organization_id)
    return bool(org is not None and org.is_demo)
