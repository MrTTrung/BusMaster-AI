"""Shared world for Smart Mobility tests (workstream SM).

Company A is the default company of the test database, company B is created
here. Rows are created with the owner role (setup only) or through the API,
and removed with the owner role at the end, so tests run as the RLS runtime
role like the application.

Branch codes start with "PYM" and e-mails end with @pytest-mobility.example.com.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.security import create_access_token, hash_password
from app.core.tenancy import ORG_KEY
from app.db.session import SessionLocal
from app.main import app

DOMAIN = "pytest-mobility.example.com"
PASSWORD = "Pytest-Mobility-Passw0rd"
client = TestClient(app)

# Tables holding branch-scoped Smart Mobility rows, children first. Extended
# as tables are added; missing tables are skipped.
BRANCH_SCOPED_CLEANUP = (
    "ride_trip_locations",
    "ride_seat_segments",
    "ride_bookings",
    "ride_trip_stops",
    "ride_trips",
    "route_fares",
    "route_stops",
    "routes",
    "stops",
)


def tok() -> str:
    return uuid.uuid4().hex[:8]


@dataclass
class Account:
    id: uuid.UUID
    role: str
    org: uuid.UUID
    branch: uuid.UUID | None
    email: str

    @property
    def headers(self) -> dict:
        return {"Authorization": f"Bearer {create_access_token(self.id, self.role)}"}


@dataclass
class World:
    owner: object
    org_a: uuid.UUID
    org_b: uuid.UUID
    branches: dict = field(default_factory=dict)  # name -> id
    accounts: list = field(default_factory=list)
    _pw_hash: str = ""

    def branch(self, name: str, org: str = "a", active: bool = True) -> uuid.UUID:
        bid = uuid.uuid4()
        with self.owner.begin() as o:
            o.execute(text("INSERT INTO branches (id, organization_id, code, name, is_active) "
                           "VALUES (:i, :o, :c, :n, :a)"),
                      {"i": bid, "o": self.org_a if org == "a" else self.org_b,
                       "c": f"PYM{tok().upper()}", "n": f"Pytest {name}", "a": active})
        self.branches[name] = bid
        return bid

    def user(self, role: str, org: str = "a", branch: uuid.UUID | None = None) -> Account:
        uid = uuid.uuid4()
        org_id = self.org_a if org == "a" else self.org_b
        email = f"{role.lower()}.{tok()}@{DOMAIN}"
        with self.owner.begin() as o:
            o.execute(text("INSERT INTO users (id, organization_id, full_name, email, phone, password_hash, role, "
                           "is_active, branch_id) VALUES (:i, :o, :n, :e, :p, :h, :r, true, :b)"),
                      {"i": uid, "o": org_id, "n": f"Pytest Mobility {role}", "e": email,
                       "p": f"09{uuid.uuid4().int % 10**8:08d}", "h": self._pw_hash, "r": role, "b": branch})
        account = Account(uid, role, org_id, branch, email)
        self.accounts.append(account)
        return account

    def cleanup(self) -> None:
        branch_ids = list(self.branches.values())
        user_ids = [a.id for a in self.accounts]
        with self.owner.begin() as o:
            for table in BRANCH_SCOPED_CLEANUP:
                if o.execute(text("SELECT to_regclass(:t)"), {"t": f"public.{table}"}).scalar() is None:
                    continue
                cols = {r[0] for r in o.execute(text(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = :t"), {"t": table})}
                if "branch_id" in cols:
                    o.execute(text(f"DELETE FROM {table} WHERE branch_id = ANY(:b) OR organization_id = :ob"),
                              {"b": branch_ids, "ob": self.org_b})
                else:
                    o.execute(text(f"DELETE FROM {table} WHERE organization_id = :ob"), {"ob": self.org_b})
            o.execute(text("DELETE FROM audit_logs WHERE organization_id = :ob OR actor_user_id = ANY(:u) "
                           "OR target_id = ANY(:s)"),
                      {"ob": self.org_b, "u": user_ids, "s": [str(u) for u in user_ids] + [str(b) for b in branch_ids]})
            o.execute(text("DELETE FROM customers WHERE user_id = ANY(:u) OR organization_id = :ob"),
                      {"u": user_ids, "ob": self.org_b})
            o.execute(text("DELETE FROM drivers WHERE user_id = ANY(:u) OR organization_id = :ob"),
                      {"u": user_ids, "ob": self.org_b})
            o.execute(text("DELETE FROM vehicles WHERE license_plate LIKE 'PYM%' OR organization_id = :ob"),
                      {"ob": self.org_b})
            o.execute(text("DELETE FROM users WHERE id = ANY(:u) OR email LIKE :d OR organization_id = :ob"),
                      {"u": user_ids, "d": f"%@{DOMAIN}", "ob": self.org_b})
            o.execute(text("DELETE FROM branches WHERE id = ANY(:b) OR organization_id = :ob"),
                      {"b": branch_ids, "ob": self.org_b})
            o.execute(text("DELETE FROM organizations WHERE id = :ob"), {"ob": self.org_b})


@pytest.fixture
def world(owner_db):
    with SessionLocal() as db:
        org_a = db.info[ORG_KEY]
    org_b = uuid.uuid4()
    with owner_db.begin() as o:
        o.execute(text("INSERT INTO organizations (id, code, name) VALUES (:i, :c, 'Pytest Mobility B')"),
                  {"i": org_b, "c": f"pytest-mob-{tok()}"})
    w = World(owner=owner_db, org_a=org_a, org_b=org_b, _pw_hash=hash_password(PASSWORD, rounds=4))
    try:
        yield w
    finally:
        w.cleanup()
