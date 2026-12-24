"""Current organization and its branches (enterprise Q-01).

Every query here runs inside the caller's organization (app.core.tenancy);
an id from another organization is simply "not found".
"""

from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.tenancy import current_organization
from app.models.organization import Branch, Organization
from app.models.user import User
from app.schemas.organization import BranchCreate, BranchUpdate, OrganizationUpdate
from app.services import audit

BRANCH_FIELDS = ("code", "name", "address", "phone", "is_active")
DUPLICATE_BRANCH = "A branch with this code already exists"


def _not_found(detail: str) -> HTTPException:
    return HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail=detail)


class OrganizationService:
    def current(self, db: Session) -> Organization:
        organization = db.get(Organization, current_organization(db))
        if organization is None:  # cannot happen after bind_organization
            raise _not_found("Organization not found")
        return organization

    def update_current(self, db: Session, data: OrganizationUpdate, actor: User) -> Organization:
        organization = self.current(db)
        before = {"name": organization.name}
        organization.name = data.name
        organization.updated_at = func.now()
        audit.stage(
            db, actor, "organization.update",
            target_type="organizations", target_id=organization.id,
            before=before, after={"name": data.name},
        )
        db.commit()
        db.refresh(organization)
        return organization

    # ---- branches -------------------------------------------------------------
    def list_branches(
        self, db: Session, *, skip: int, limit: int,
        search: Optional[str] = None, is_active: Optional[bool] = None,
    ) -> dict:
        query = db.query(Branch)
        if search:
            pattern = f"%{search.strip()}%"
            query = query.filter(or_(Branch.code.ilike(pattern), Branch.name.ilike(pattern)))
        if is_active is not None:
            query = query.filter(Branch.is_active.is_(is_active))
        total = query.count()
        items = query.order_by(Branch.code).offset(skip).limit(limit).all()
        return {"items": items, "total": total, "skip": skip, "limit": limit}

    def get_branch(self, db: Session, branch_id: UUID) -> Branch:
        branch = db.get(Branch, branch_id)
        if branch is None:
            raise _not_found("Branch not found")
        return branch

    def create_branch(self, db: Session, data: BranchCreate, actor: User) -> Branch:
        if db.query(Branch.id).filter(Branch.code == data.code).first():
            raise HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail=DUPLICATE_BRANCH)
        branch = Branch(**data.model_dump(), is_active=True)
        db.add(branch)
        audit.stage(db, actor, "branch.create", target=branch,
                    after=lambda b: audit.snapshot(b, BRANCH_FIELDS))
        self._commit(db)
        db.refresh(branch)
        return branch

    def update_branch(self, db: Session, branch_id: UUID, data: BranchUpdate, actor: User) -> Branch:
        branch = self.get_branch(db, branch_id)
        changes = data.model_dump(exclude_unset=True)
        if "name" in changes and changes["name"] is None:
            raise HTTPException(status_code=422, detail="Name must not be null")
        if "is_active" in changes and changes["is_active"] is None:
            raise HTTPException(status_code=422, detail="is_active must not be null")
        if not changes:
            return branch
        before = audit.snapshot(branch, BRANCH_FIELDS)
        for field, value in changes.items():
            setattr(branch, field, value)
        branch.updated_at = func.now()
        audit.stage(db, actor, "branch.update", target=branch, before=before,
                    after=lambda b: audit.snapshot(b, BRANCH_FIELDS))
        self._commit(db)
        db.refresh(branch)
        return branch

    @staticmethod
    def _commit(db: Session) -> None:
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            if "uq_branches_org_code" in str(exc.orig):
                raise HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail=DUPLICATE_BRANCH) from exc
            raise


organization_service = OrganizationService()
