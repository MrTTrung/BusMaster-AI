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

# Smart Mobility tables, children first: (table, parent column, parent table).
# A row goes when it has one of the world's branches, or its parent has.
# Extended as tables are added; missing tables are skipped.
BRANCH_SCOPED_CLEANUP = (
    ("ride_trip_locations", "ride_trip_id", "ride_trips"),
    ("ride_seat_segments", "ride_trip_id", "ride_trips"),
    ("ride_guest_bookings", "booking_id", "ride_bookings"),
    ("ride_bookings", None, None),
    ("ride_trip_stops", "ride_trip_id", "ride_trips"),
    ("ride_trips", None, None),
    ("route_fares", "route_id", "routes"),
    ("route_stops", "route_id", "routes"),
    ("routes", None, None),
    ("stops", None, None),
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

    def _org(self, org: str) -> uuid.UUID:
        return self.org_a if org == "a" else self.org_b

    def vehicle(self, seats: int = 4, org: str = "a", active: bool = True) -> uuid.UUID:
        vid = uuid.uuid4()
        with self.owner.begin() as o:
            o.execute(text("INSERT INTO vehicles (id, organization_id, license_plate, vehicle_type, seat_capacity, "
                           "status, is_active) VALUES (:i, :o, :p, 'Limousine', :s, 'AVAILABLE', :a)"),
                      {"i": vid, "o": self._org(org), "p": f"PYM{tok().upper()}", "s": seats, "a": active})
        return vid

    def driver(self, org: str = "a", status: str = "ACTIVE") -> tuple[Account, uuid.UUID]:
        account = self.user("DRIVER", org=org)
        did = uuid.uuid4()
        with self.owner.begin() as o:
            o.execute(text("INSERT INTO drivers (id, organization_id, user_id, license_number, license_class, "
                           "license_expiry, status) VALUES (:i, :o, :u, :n, 'D', current_date + 365, :s)"),
                      {"i": did, "o": self._org(org), "u": account.id, "n": f"PYM{tok().upper()}", "s": status})
        return account, did

    def customer(self, org: str = "a") -> tuple[Account, uuid.UUID]:
        account = self.user("CUSTOMER", org=org)
        cid = uuid.uuid4()
        with self.owner.begin() as o:
            o.execute(text("INSERT INTO customers (id, organization_id, user_id, full_name, phone, email) "
                           "VALUES (:i, :o, :u, 'Pytest Mobility Customer', :p, :e)"),
                      {"i": cid, "o": self._org(org), "u": account.id,
                       "p": f"09{uuid.uuid4().int % 10**8:08d}", "e": account.email})
        return account, cid

    def cleanup(self) -> None:
        branch_ids = list(self.branches.values())
        user_ids = [a.id for a in self.accounts]
        with self.owner.begin() as o:
            if o.execute(text("SELECT to_regclass('public.notifications')")).scalar() is not None:
                # Social Mobility rows of the world's users, trips (pytest branches) or company B, children first
                mine = "(SELECT id FROM users WHERE email LIKE :d)"
                trips = "(SELECT id FROM ride_trips WHERE branch_id IN (SELECT id FROM branches WHERE code LIKE 'PYM%'))"
                comments = f"(SELECT id FROM social_comments WHERE author_id IN {mine} OR ride_trip_id IN {trips})"
                p = {"ob": self.org_b, "d": f"%@{DOMAIN}"}
                o.execute(text(f"DELETE FROM notifications WHERE organization_id = :ob OR user_id IN {mine} "
                               f"OR ride_trip_id IN {trips} OR comment_id IN {comments}"), p)
                o.execute(text(f"DELETE FROM social_reports WHERE organization_id = :ob OR reporter_id IN {mine} "
                               f"OR comment_id IN {comments}"), p)
                o.execute(text(f"UPDATE social_comments SET parent_id = NULL WHERE organization_id = :ob "
                               f"OR id IN {comments}"), p)
                o.execute(text(f"DELETE FROM social_comments WHERE organization_id = :ob OR id IN {comments}"), p)
                for table in ("social_trip_likes", "social_trip_saves"):
                    o.execute(text(f"DELETE FROM {table} WHERE organization_id = :ob OR user_id IN {mine} "
                                   f"OR ride_trip_id IN {trips}"), p)
                o.execute(text(f"DELETE FROM operator_follows WHERE organization_id = :ob OR user_id IN {mine}"), p)
            if o.execute(text("SELECT to_regclass('public.reviews')")).scalar() is not None:
                o.execute(text("DELETE FROM reviews WHERE organization_id = :ob OR customer_id IN "
                               "(SELECT id FROM customers WHERE user_id IN (SELECT id FROM users WHERE email LIKE :d))"),
                          {"ob": self.org_b, "d": f"%@{DOMAIN}"})
            if o.execute(text("SELECT to_regclass('public.vehicle_costs')")).scalar() is not None:
                o.execute(text("DELETE FROM vehicle_costs WHERE organization_id = :ob OR vehicle_id IN "
                               "(SELECT id FROM vehicles WHERE license_plate LIKE 'PYM%')"), {"ob": self.org_b})
            o.execute(text("DELETE FROM maintenance WHERE organization_id = :ob OR vehicle_id IN "
                           "(SELECT id FROM vehicles WHERE license_plate LIKE 'PYM%')"), {"ob": self.org_b})
            if o.execute(text("SELECT to_regclass('public.blog_posts')")).scalar() is not None:
                mine = "(SELECT id FROM users WHERE email LIKE :d)"
                o.execute(text(f"DELETE FROM blog_bookmarks WHERE organization_id = :ob OR user_id IN {mine} "
                               f"OR post_id IN (SELECT id FROM blog_posts WHERE author_id IN {mine})"),
                          {"ob": self.org_b, "d": f"%@{DOMAIN}"})
                o.execute(text(f"DELETE FROM blog_posts WHERE organization_id = :ob OR author_id IN {mine}"),
                          {"ob": self.org_b, "d": f"%@{DOMAIN}"})
                o.execute(text("DELETE FROM blog_categories WHERE organization_id = :ob OR name LIKE 'PYM%'"),
                          {"ob": self.org_b})
            # Passengers without an account (guest bookings) of pytest trips; deleted after their bookings.
            guests = [r[0] for r in o.execute(text(
                "SELECT c.id FROM customers c JOIN ride_bookings b ON b.customer_id = c.id WHERE c.user_id IS NULL "
                "AND b.booked_by IS NULL AND b.branch_id IN (SELECT id FROM branches WHERE code LIKE 'PYM%')"))]
            for table, parent_col, parent in BRANCH_SCOPED_CLEANUP:
                if o.execute(text("SELECT to_regclass(:t)"), {"t": f"public.{table}"}).scalar() is None:
                    continue
                # every pytest branch (code PYM...), so rows left by an aborted run go too
                test_branch = "(branch_id = ANY(:b) OR branch_id IN (SELECT id FROM branches WHERE code LIKE 'PYM%'))"
                mine = (f"{parent_col} IN (SELECT id FROM {parent} WHERE {test_branch})" if parent else test_branch)
                o.execute(text(f"DELETE FROM {table} WHERE {mine} OR organization_id = :ob"),
                          {"b": branch_ids, "ob": self.org_b})
            o.execute(text("DELETE FROM audit_logs WHERE organization_id = :ob OR actor_user_id = ANY(:u) "
                           "OR target_id = ANY(:s)"),
                      {"ob": self.org_b, "u": user_ids, "s": [str(u) for u in user_ids] + [str(b) for b in branch_ids]})
            if o.execute(text("SELECT to_regclass('public.vehicle_profiles')")).scalar() is not None:
                o.execute(text("DELETE FROM vehicle_profiles WHERE organization_id = :ob OR vehicle_id IN "
                               "(SELECT id FROM vehicles WHERE license_plate LIKE 'PYM%')"), {"ob": self.org_b})
                o.execute(text("DELETE FROM driver_profiles WHERE organization_id = :ob OR driver_id IN "
                               "(SELECT id FROM drivers WHERE user_id = ANY(:u) OR license_number LIKE 'PYM%' "
                               "OR user_id IN (SELECT id FROM users WHERE email LIKE :d))"),
                          {"ob": self.org_b, "u": user_ids, "d": f"%@{DOMAIN}"})
            # Charter rows made by conflict tests (vehicles PYM..., customers of the world).
            o.execute(text("DELETE FROM schedules WHERE vehicle_id IN (SELECT id FROM vehicles WHERE license_plate "
                           "LIKE 'PYM%') OR organization_id = :ob"), {"ob": self.org_b})
            o.execute(text("DELETE FROM trips WHERE vehicle_id IN (SELECT id FROM vehicles WHERE license_plate "
                           "LIKE 'PYM%') OR organization_id = :ob"), {"ob": self.org_b})
            o.execute(text("DELETE FROM bookings WHERE customer_id IN (SELECT id FROM customers WHERE user_id = "
                           "ANY(:u) OR email LIKE :d) OR organization_id = :ob"),
                      {"u": user_ids, "ob": self.org_b, "d": f"%@{DOMAIN}"})
            o.execute(text("DELETE FROM customers WHERE id = ANY(:g)"), {"g": guests})
            o.execute(text("DELETE FROM customers WHERE user_id = ANY(:u) OR organization_id = :ob "
                           "OR user_id IN (SELECT id FROM users WHERE email LIKE :d)"),
                      {"u": user_ids, "ob": self.org_b, "d": f"%@{DOMAIN}"})
            o.execute(text("DELETE FROM drivers WHERE user_id = ANY(:u) OR organization_id = :ob "
                           "OR user_id IN (SELECT id FROM users WHERE email LIKE :d)"),
                      {"u": user_ids, "ob": self.org_b, "d": f"%@{DOMAIN}"})
            if o.execute(text("SELECT to_regclass('public.vehicle_documents')")).scalar() is not None:
                o.execute(text("DELETE FROM vehicle_documents WHERE organization_id = :ob OR vehicle_id IN "
                               "(SELECT id FROM vehicles WHERE license_plate LIKE 'PYM%')"), {"ob": self.org_b})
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
