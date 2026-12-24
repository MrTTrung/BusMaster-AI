"""app.cli.create_organization and create_user --organization (enterprise Q-01)."""

import uuid

import pytest
from sqlalchemy import text

from app.cli.create_organization import OrganizationCreationError, create_organization
from app.cli.create_user import UserCreationError, create_user
from app.core.tenancy import clear_organization, system_scope
from app.db.session import SessionLocal
from app.models.organization import Organization


@pytest.fixture
def cleanup():
    codes = []
    yield codes
    with SessionLocal() as db, system_scope(db):
        for code in codes:
            db.execute(text("DELETE FROM users WHERE organization_id IN (SELECT id FROM organizations WHERE code = :c)"), {"c": code})
            db.execute(text("DELETE FROM organizations WHERE code = :c"), {"c": code})
        db.commit()


def test_create_organization_and_its_admin(cleanup):
    code = f"pyt-cli-{uuid.uuid4().hex[:6]}"
    cleanup.append(code)
    with SessionLocal() as db:
        org = create_organization(db, code=code.upper(), name="  Nhà xe CLI  ")
        assert org.code == code and org.name == "Nhà xe CLI" and org.is_active
    with SessionLocal() as db:
        clear_organization(db)  # as in the real CLI: no organization until --organization
        user = create_user(db, email=f"{code}@pytest-cli.example.com", full_name="Admin CLI",
                           role="ADMIN", password="Pytest-Cli-Passw0rd", organization_code=code)
        assert user.organization_id == org.id


@pytest.mark.parametrize("code", ["a", "-bad", "bad-", "has space", "x" * 60, "ÄÖ"])
def test_invalid_codes_are_refused(code):
    with SessionLocal() as db, pytest.raises(OrganizationCreationError):
        create_organization(db, code=code, name="N")


def test_duplicate_code_and_unknown_organization(cleanup):
    code = f"pyt-cli-{uuid.uuid4().hex[:6]}"
    cleanup.append(code)
    with SessionLocal() as db:
        create_organization(db, code=code, name="N")
    with SessionLocal() as db, pytest.raises(OrganizationCreationError):
        create_organization(db, code=code, name="N2")
    with SessionLocal() as db, pytest.raises(UserCreationError):
        create_user(db, email=f"x.{code}@pytest-cli.example.com", full_name="X", role="STAFF",
                    password="Pytest-Cli-Passw0rd", organization_code="does-not-exist")
    with SessionLocal() as db:
        assert db.query(Organization).filter(Organization.code == code).count() == 1
