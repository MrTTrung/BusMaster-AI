"""app.cli.create_organization and create_user --organization (enterprise Q-01).

create_organization is an owner tool (the runtime role cannot insert
organizations, RLS grants): it runs on an owner-role session here, as in the
Docker "migrate" service. create_user runs as the runtime role.
"""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from app.cli.create_organization import OrganizationCreationError, create_organization
from app.cli.create_user import UserCreationError, create_user
from app.core.tenancy import clear_organization
from app.db.session import SessionLocal


@pytest.fixture
def cleanup(owner_db):
    codes = []
    yield codes
    with owner_db.begin() as db:
        for code in codes:
            db.execute(text("DELETE FROM users WHERE organization_id IN (SELECT id FROM organizations WHERE code = :c)"), {"c": code})
            db.execute(text("DELETE FROM organizations WHERE code = :c"), {"c": code})


def test_create_organization_and_its_admin(cleanup, owner_db):
    code = f"pyt-cli-{uuid.uuid4().hex[:6]}"
    cleanup.append(code)
    with Session(owner_db) as db:
        org = create_organization(db, code=code.upper(), name="  Nhà xe CLI  ")
        assert org.code == code and org.name == "Nhà xe CLI" and org.is_active
        org_id = org.id
    with SessionLocal() as db:
        clear_organization(db)  # as in the real CLI: no organization until --organization
        user = create_user(db, email=f"{code}@pytest-cli.example.com", full_name="Admin CLI",
                           role="ADMIN", password="Pytest-Cli-Passw0rd", organization_code=code)
        assert user.organization_id == org_id


def test_runtime_role_cannot_create_an_organization():
    with SessionLocal() as db:
        clear_organization(db)
        with pytest.raises(ProgrammingError):  # permission denied for table organizations
            create_organization(db, code=f"pyt-rt-{uuid.uuid4().hex[:6]}", name="N")


@pytest.mark.parametrize("code", ["a", "-bad", "bad-", "has space", "x" * 60, "ÄÖ"])
def test_invalid_codes_are_refused(code, owner_db):
    with Session(owner_db) as db, pytest.raises(OrganizationCreationError):
        create_organization(db, code=code, name="N")


def test_duplicate_code_and_unknown_organization(cleanup, owner_db):
    code = f"pyt-cli-{uuid.uuid4().hex[:6]}"
    cleanup.append(code)
    with Session(owner_db) as db:
        create_organization(db, code=code, name="N")
    with Session(owner_db) as db, pytest.raises(OrganizationCreationError):
        create_organization(db, code=code, name="N2")
    with SessionLocal() as db, pytest.raises(UserCreationError):
        clear_organization(db)
        create_user(db, email=f"x.{code}@pytest-cli.example.com", full_name="X", role="STAFF",
                    password="Pytest-Cli-Passw0rd", organization_code="does-not-exist")
    with owner_db.connect() as db:
        assert db.execute(text("SELECT count(*) FROM organizations WHERE code = :c"), {"c": code}).scalar() == 1


def test_demo_organization_rules(cleanup, owner_db):
    code = f"demo-pyt-{uuid.uuid4().hex[:6]}"
    with Session(owner_db) as db:
        with pytest.raises(OrganizationCreationError):  # never on production
            create_organization(db, code=code, name="Thử", is_demo=True, deployment_environment="production")
        with pytest.raises(OrganizationCreationError):  # a demo code starts with demo-
            create_organization(db, code=f"pyt-{uuid.uuid4().hex[:6]}", name="Thử", is_demo=True)
        with pytest.raises(OrganizationCreationError):  # demo- is reserved for demo organizations
            create_organization(db, code=code, name="Thử")
        cleanup.append(code)
        org = create_organization(db, code=code, name="Nhà xe mẫu", is_demo=True, deployment_environment="staging")
        assert org.is_demo and org.name == "[DEMO] Nhà xe mẫu"
    with Session(owner_db) as db:
        plain = f"pyt-cli-{uuid.uuid4().hex[:6]}"
        cleanup.append(plain)
        assert create_organization(db, code=plain, name="Nhà xe thật").is_demo is False
