"""Organization context for public (not signed-in) endpoints (enterprise Q-01)."""

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps.db import get_db
from app.core.config import settings
from app.core.tenancy import organization_id_for_code, set_organization
from app.models.organization import Organization
from app.services import demo


def public_organization_id(db: Session):
    return organization_id_for_code(db, settings.PUBLIC_ORGANIZATION_CODE)


def get_public_db(db: Session = Depends(get_db)) -> Session:
    """Session scoped to the configured public organization."""
    organization_id = public_organization_id(db)
    if organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service is not configured",
        )
    set_organization(db, organization_id)
    demo.refuse_on_production(db.get(Organization, organization_id))  # SM-K-Q3
    return db
