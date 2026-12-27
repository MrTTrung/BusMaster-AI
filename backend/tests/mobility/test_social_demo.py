"""Social DEMO seed and the read-only demo network (docs/enterprise/SOCIAL_DEMO.md).

The seed runs through its own functions with the owner role, as in operation;
the API is then used as the RLS runtime role."""

from __future__ import annotations

import os
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.cli import seed_social_demo as cli
from app.core.config import settings
from app.core.security import create_access_token
from app.db.session import SessionLocal, engine
from app.main import app
from app.services.social.demo_dataset import BY_SLUG, DOMAIN, OPERATORS, email, people
from tests.mobility.conftest import client
from tests.mobility.test_shared_ride import API, Net
from tests.mobility.test_social import FORBIDDEN_KEYS, SOCIAL, _keys

SLUGS = ",".join(op.slug for op in OPERATORS)
IN_DEMO = "organization_id IN (SELECT id FROM organizations WHERE code = ANY(:c))"
CODES = {"c": [op.slug for op in OPERATORS]}


@pytest.fixture(scope="module")
def demo():
    owner = create_engine(os.environ["TEST_OWNER_DATABASE_URL"])
    patch = pytest.MonkeyPatch()
    patch.setattr(cli, "SessionLocal", sessionmaker(bind=owner, autoflush=False))
    patch.setattr(settings, "DEPLOYMENT_ENVIRONMENT", "local")
    first = cli.seed("pytest-demo-password")
    yield {"owner": owner, "first": first}
    cli.reset()
    with owner.begin() as o:
        o.execute(text("DELETE FROM organizations WHERE code = ANY(:c)"), CODES)
    patch.undo()
    owner.dispose()


@pytest.fixture
def network(demo, monkeypatch):
    monkeypatch.setattr(settings, "PUBLIC_ORGANIZATION_CODE", OPERATORS[0].slug)
    monkeypatch.setattr(settings, "DEMO_NETWORK_ORGANIZATION_CODES", SLUGS)
    return demo


def _headers(demo, slug, key):
    op = BY_SLUG[slug]
    person, role = next((p, r) for p, r in people(op) if p.key == key)
    with demo["owner"].connect() as o:
        uid = o.execute(text("SELECT id FROM users WHERE email = :e"), {"e": email(op, person)}).scalar()
    return {"Authorization": f"Bearer {create_access_token(uid, role)}"}


def _get(path, headers=None, **params):
    r = client.get(path, headers=headers, params=params)
    assert r.status_code == 200, r.text
    return r.json()


# ---- seed ------------------------------------------------------------------------
def test_seed_volumes_and_idempotency(demo):
    n = demo["first"]["created"]
    assert n["organizations"] == 6 and n["drivers"] == 18 and n["vehicles"] == 20 and n["ride_trips"] == 48
    for table, low, high in (("social_trip_likes", 80, 150), ("social_comments", 30, 60), ("operator_follows", 15, 25),
                             ("social_trip_saves", 20, 30), ("blog_posts", 10, 20), ("social_reports", 6, 12)):
        assert low <= n[table] <= high, (table, n[table])
    again = cli.seed("another-password")
    assert again["created"] == {} and again["skipped"]["ride_trips"] == 48
    r = cli.report()
    assert len(r["organizations"]) == 6 and all(x.startswith("[DEMO]") for x in r["organizations"])
    assert set(r["trips_by_status"]) == {"SCHEDULED", "OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED"}


def test_seeded_data_respects_the_business_rules(demo):
    with demo["owner"].connect() as o:
        q = lambda sql: o.execute(text(sql), CODES).all()  # noqa: E731
        for column in ("vehicle_id", "driver_id"):  # no vehicle or driver on two trips at once
            busy = defaultdict(list)
            for who, a, b in q(f"SELECT {column}, departure_time, arrival_time FROM ride_trips WHERE status <> 'CANCELLED' AND {IN_DEMO}"):
                busy[who].append((a, b))
            for spans in busy.values():
                spans.sort()
                assert all(x[1] <= y[0] for x, y in zip(spans, spans[1:]))
        assert q(f"SELECT 1 FROM stops WHERE (status <> 'APPROVED' OR approval_authority NOT LIKE '[DEMO]%') AND {IN_DEMO}") == []
        assert q(f"SELECT s.seat_no FROM ride_seat_segments s JOIN ride_trips t ON t.id = s.ride_trip_id "
                 f"WHERE s.seat_no > t.seat_capacity AND s.{IN_DEMO}") == []
        # every live booking owns seats * segments rows; a cancelled one owns none
        assert q("SELECT b.id FROM ride_bookings b LEFT JOIN ride_seat_segments s ON s.booking_id = b.id "
                 f"WHERE b.{IN_DEMO} GROUP BY b.id HAVING count(s.booking_id) <> CASE WHEN b.status = 'CANCELLED' THEN 0 "
                 "ELSE b.seats * (b.dropoff_order - b.pickup_order) END") == []
        # no GPS, no money
        for table in ("ride_trip_locations", "payments", "refunds", "bookings"):
            assert q(f"SELECT count(*) FROM {table} WHERE {IN_DEMO}")[0][0] == 0
        assert q(f"SELECT 1 FROM users WHERE (email NOT LIKE '%@{DOMAIN}' OR phone NOT LIKE '0000%') AND {IN_DEMO}") == []
        assert q(f"SELECT 1 FROM vehicles WHERE license_plate NOT LIKE 'DEMO-%' AND {IN_DEMO}") == []


def test_dry_run_and_reset_touch_demo_data_only(demo):
    def others(o):
        return [o.execute(text(f"SELECT count(*) FROM {t} WHERE NOT {IN_DEMO}"), CODES).scalar()
                for t in ("users", "vehicles", "ride_trips", "audit_logs")]
    with demo["owner"].connect() as o:
        before = others(o)
    assert cli.reset(dry_run=True)["deleted"]["ride_trips"] == 48
    assert cli.report()["rows"]["ride_trips"] == 48  # nothing was deleted
    cli.reset()
    assert cli.report()["rows"] == {}
    assert cli.seed("pytest-demo-password", dry_run=True)["created"]["ride_trips"] == 48
    assert cli.report()["rows"] == {}  # nothing was written
    cli.seed("pytest-demo-password")
    with demo["owner"].connect() as o:
        assert others(o) == before


def test_seed_refuses_production_unset_environment_and_wrong_database(demo, monkeypatch, capsys):
    name = demo["owner"].url.database
    assert cli.main(["report", "--confirm-database", name]) == 0
    for env in ("production", None):
        monkeypatch.setattr(settings, "DEPLOYMENT_ENVIRONMENT", env)
        for command in (["seed", "--credentials-file", "must-not-exist.json"], ["reset"], ["report"]):
            assert cli.main([*command, "--confirm-database", name]) == 2
        assert "DEPLOYMENT_ENVIRONMENT" in capsys.readouterr().err
    assert not os.path.exists("must-not-exist.json")
    monkeypatch.setattr(settings, "DEPLOYMENT_ENVIRONMENT", "staging")
    assert cli.main(["reset", "--confirm-database", "some_other_db"]) == 2


def test_seed_refuses_a_real_company_that_uses_a_demo_code(demo):
    slug = OPERATORS[-1].slug
    with demo["owner"].begin() as o:
        o.execute(text("UPDATE organizations SET is_demo = false WHERE code = :c"), {"c": slug})
    try:
        for run in (cli.reset, lambda: cli.seed("pytest-demo-password")):
            with pytest.raises(cli.SeedRefused):
                run()
    finally:
        with demo["owner"].begin() as o:
            o.execute(text("UPDATE organizations SET is_demo = true WHERE code = :c"), {"c": slug})
        cli.seed("pytest-demo-password")


# ---- demo network -------------------------------------------------------------------
def test_network_feed_merges_companies_filters_and_marks_demo(network):
    f = _get(f"{SOCIAL}/public/feed", limit=50)
    assert f["total"] == len(f["items"]) == 42  # 48 trips without the 6 cancelled ones
    assert {p["operator"]["slug"] for p in f["items"]} == {op.slug for op in OPERATORS}
    assert all(p["operator"]["is_demo"] and p["operator"]["name"].startswith("[DEMO]") for p in f["items"])
    assert all(p["gps_status"] is None and p["last_position_at"] is None for p in f["items"])  # never a GPS claim
    assert not FORBIDDEN_KEYS & _keys(f)
    ids = [p["id"] for p in _get(f"{SOCIAL}/public/feed", limit=10)["items"]]
    ids += [p["id"] for p in _get(f"{SOCIAL}/public/feed", limit=50, skip=10)["items"]]
    assert ids == [p["id"] for p in f["items"]]  # stable pages
    for status, n in (("IN_PROGRESS", 6), ("OPEN", 12), ("SCHEDULED", 12), ("COMPLETED", 12)):
        assert _get(f"{SOCIAL}/public/feed", status=status)["total"] == n
    assert _get(f"{SOCIAL}/public/feed", operator="demo-sen-do")["total"] == 7
    assert _get(f"{SOCIAL}/public/feed", operator="default")["total"] == 0  # not in the list: nothing
    flt = _get(f"{SOCIAL}/public/filters")
    assert len(flt["operators"]) == 6 and len(flt["routes"]) == 12 and len(flt["vehicle_types"]) == 4


def test_network_pages_have_content(network):
    ops = _get(f"{SOCIAL}/public/operators")
    assert len(ops) == 6 and all(o["follower_count"] >= 3 and o["rating_count"] > 0 and o["is_following"] is None for o in ops)
    d = _get(f"{SOCIAL}/public/operators/demo-nui-cuc")
    assert len(d["vehicles"]) == 3 and len(d["drivers"]) == 3
    assert _get(f"/api/v1/showcase/drivers/{d['drivers'][0]['id']}")["bio"].startswith("[DEMO]")
    assert _get(f"/api/v1/showcase/vehicles/{d['vehicles'][0]['id']}")
    assert len(_get("/api/v1/showcase/vehicles")) == 20 and len(_get("/api/v1/showcase/drivers")) == 18
    posts = _get("/api/v1/blog/public/posts")
    assert len(posts) == 15 and len({p["operator"]["slug"] for p in posts}) == 6
    assert _get(f"/api/v1/blog/public/posts/{posts[-1]['id']}")["body"].endswith("[DEMO] Bài viết minh họa.")
    cats = _get("/api/v1/blog/public/categories")
    assert sum(len(_get("/api/v1/blog/public/posts", category_id=c["id"])) for c in cats) == 15
    members = _get(f"{SOCIAL}/public/members")
    assert len(members) == sum(1 for op in OPERATORS for p, _ in people(op) if p.active)
    assert not FORBIDDEN_KEYS & _keys(members)
    running = _get(f"{SOCIAL}/public/feed", status="IN_PROGRESS")["items"][0]
    threads = _get(f"{SOCIAL}/public/trips/{running['id']}/comments")
    assert threads["total"] >= 2 and any(t["replies"] for t in threads["items"])
    assert all(t["author"]["avatar"] for t in threads["items"])


def test_demo_accounts_act_in_their_own_company_only(network):
    h = _headers(network, "demo-may-tra", "khach1")
    feed = _get(f"{SOCIAL}/feed", h, limit=50)["items"]
    own = next(p for p in feed if p["operator"]["slug"] == "demo-may-tra" and p["status"] == "OPEN")
    other = next(p for p in feed if p["operator"]["slug"] == "demo-sen-do")
    assert own["interactive"] and own["viewer"] is not None
    assert not other["interactive"] and other["viewer"] is None
    url = f"{SOCIAL}/trips/{own['id']}"
    for action in ("like", "save"):
        assert client.put(f"{url}/{action}", headers=h).json()["active"] is True
        assert client.delete(f"{url}/{action}", headers=h).json()["active"] is False
        assert client.put(f"{SOCIAL}/trips/{other['id']}/{action}", headers=h).status_code == 404  # RLS unchanged
    assert client.put(f"{SOCIAL}/operator/follow", headers=h).json()["active"] is True
    c = client.post(f"{url}/comments", headers=h, json={"body": "Bình luận thử của pytest"})
    assert c.status_code == 201 and c.json()["author"]["label"] == "Nguyễn Khánh Vy"
    assert client.delete(f"{SOCIAL}/comments/{c.json()['id']}", headers=h).status_code == 204
    assert _get(f"{SOCIAL}/notifications", h)["total"] == 3
    # the 409 guard is untouched, also inside the account's own company
    stops = own["stops"]
    r = client.post(f"{API}/bookings", headers=h, json={"ride_trip_id": own["id"], "pickup_stop_id": stops[0]["stop_id"],
                                                         "dropoff_stop_id": stops[-1]["stop_id"], "seats": 1})
    assert r.status_code == 409 and r.json()["code"] == "DEMO_NOT_BOOKABLE"


def test_network_never_mixes_with_a_real_company(world, demo, monkeypatch):
    net = Net(world)  # company A is real
    monkeypatch.setattr(settings, "DEMO_NETWORK_ORGANIZATION_CODES", SLUGS + ",default")
    real = _get(f"{SOCIAL}/public/feed", limit=50)["items"]  # the public site is the real company
    assert any(p["id"] == net.trip for p in real) and all(p["operator"]["is_demo"] is False for p in real)
    assert _get(f"{SOCIAL}/public/members") == []
    customer, _ = world.customer()
    assert all(not p["operator"]["is_demo"] for p in _get(f"{SOCIAL}/feed", customer.headers, limit=50)["items"])
    monkeypatch.setattr(settings, "PUBLIC_ORGANIZATION_CODE", OPERATORS[0].slug)  # demo site, real company listed by mistake
    shown = _get(f"{SOCIAL}/public/feed", limit=50)
    assert shown["total"] == 42 and all(p["id"] != net.trip for p in shown["items"])
    assert client.get(f"{SOCIAL}/public/trips/{net.trip}").status_code == 404


def test_network_is_off_without_configuration_and_on_production(demo, monkeypatch):
    monkeypatch.setattr(settings, "PUBLIC_ORGANIZATION_CODE", OPERATORS[0].slug)
    assert _get(f"{SOCIAL}/public/feed")["total"] == 7  # one company, as on a real site
    monkeypatch.setattr(settings, "DEMO_NETWORK_ORGANIZATION_CODES", SLUGS)
    monkeypatch.setattr(settings, "DEPLOYMENT_ENVIRONMENT", "production")
    assert client.get(f"{SOCIAL}/public/feed").status_code == 403
    assert client.get(f"{SOCIAL}/feed", headers=_headers(demo, "demo-may-tra", "khach1")).status_code == 403


# ---- database connections of the network (SMV-7) -----------------------------------------
# A request that kept its first connection while it opened the session of another company
# needed two: about fifteen at once took the whole pool and waited for each other.
@contextmanager
def _pool(size, overflow, timeout):
    """The application on a connection pool of its own, as the runtime role."""
    small = create_engine(engine.url, pool_size=size, max_overflow=overflow, pool_timeout=timeout)
    SessionLocal.configure(bind=small)
    try:
        yield small.pool
    finally:
        SessionLocal.configure(bind=engine)
        small.dispose()


def _network_urls(network):
    """Every endpoint that reads the network: (path, headers)."""
    h = _headers(network, "demo-may-tra", "khach1")
    trip = _get(f"{SOCIAL}/public/feed", operator="demo-may-tra")["items"][0]["id"]
    other = _get(f"{SOCIAL}/public/feed", operator="demo-nui-cuc")["items"][0]["id"]  # last company of the list
    op = _get(f"{SOCIAL}/public/operators/demo-nui-cuc")
    post = _get("/api/v1/blog/public/posts")[-1]["id"]
    category = _get("/api/v1/blog/public/categories")[0]["id"]
    public = [f"{SOCIAL}/public/{p}" for p in ("feed?limit=50", "filters", f"trips/{trip}", f"trips/{other}/comments", "operators",
                                               "operators/demo-nui-cuc", "members")]
    public += [f"/api/v1/showcase/{p}" for p in ("vehicles", f"vehicles/{op['vehicles'][0]['id']}", "drivers", f"drivers/{op['drivers'][0]['id']}")]
    public += [f"/api/v1/blog/public/{p}" for p in ("categories", "posts", f"posts?category_id={category}", f"posts/{post}")]
    signed_in = [f"{SOCIAL}/{p}" for p in ("feed?limit=50", "filters", f"trips/{trip}", f"trips/{other}", f"trips/{trip}/comments", "operators",
                                           "operators/demo-may-tra")]
    return [(p, None) for p in public] + [(p, h) for p in signed_in]


def test_a_network_request_never_needs_a_second_connection(network):
    urls = _network_urls(network)
    before = [_get(p, h) for p, h in urls]
    quiet = TestClient(app, raise_server_exceptions=False)
    with _pool(1, 0, 1) as pool:  # a request waiting for a second connection would wait for itself
        answers = [quiet.get(p, headers=h) for p, h in urls]
        assert [(p, r.status_code) for (p, _), r in zip(urls, answers) if r.status_code != 200] == []
        missing = quiet.get(f"{SOCIAL}/public/trips/00000000-0000-4000-8000-000000000000")
        assert missing.status_code == 404  # asked in every company
        assert pool.checkedout() == 0  # nothing leaked, also after an error
    assert [r.json() for r in answers] == before  # same answers, with the viewer's own likes and follows


def _demo_rows(network):
    tables = ("ride_trips", "ride_trip_stops", "ride_trip_locations", "ride_bookings", "social_trip_likes", "social_trip_saves",
              "social_comments", "social_reports", "operator_follows", "notifications")
    with network["owner"].connect() as o:
        return {t: tuple(o.execute(text(f"SELECT count(*), md5(string_agg(md5(t::text), '' ORDER BY md5(t::text))) FROM {t} t WHERE {IN_DEMO}"),
                                   CODES).one()) for t in tables}


@pytest.mark.parametrize("on", [True, False], ids=["network on", "network off"])
@pytest.mark.parametrize("n", [20, 40])
def test_many_requests_at_once_on_the_default_pool(network, monkeypatch, on, n):
    if not on:
        monkeypatch.setattr(settings, "DEMO_NETWORK_ORGANIZATION_CODES", "")
    h = _headers(network, "demo-may-tra", "khach1")
    mix = [(f"{SOCIAL}/public/feed?limit=20", None), (f"{SOCIAL}/feed?limit=20", h), ("/api/v1/blog/public/posts", None), ("/api/v1/auth/me", h)]
    expected, rows = [_get(p, x) for p, x in mix], _demo_rows(network)
    quiet, start = TestClient(app, raise_server_exceptions=False), threading.Barrier(n)

    def call(i):
        start.wait(30)
        path, headers = mix[i % len(mix)]
        return quiet.get(path, headers=headers)

    with _pool(5, 10, 10) as pool, ThreadPoolExecutor(n) as threads:  # the size of the real pool, a shorter wait
        began = time.monotonic()
        answers = list(threads.map(call, range(n)))
        took = time.monotonic() - began
        assert pool.checkedout() == 0
    assert [r.status_code for r in answers] == [200] * n
    assert all(r.json() == expected[i % len(mix)] for i, r in enumerate(answers))
    assert took < 10  # nobody waited for the pool to give up
    assert _demo_rows(network) == rows  # reading changes nothing


# ---- demo-busmaster -------------------------------------------------------------------
def test_busmaster_volumes_idempotency_rules_and_scoped_reset(demo):
    """demo-busmaster also holds rows of another seed: they must survive the reset."""
    bus, code = (cli.BUSMASTER,), {"c": ["demo-busmaster"]}
    owner = demo["owner"]
    with owner.begin() as o:
        org = o.execute(text("INSERT INTO organizations (id, code, name, is_active, is_demo) VALUES "
                             "(gen_random_uuid(), 'demo-busmaster', '[DEMO] BusMaster', true, true) RETURNING id")).scalar()
        o.execute(text("SELECT set_config('app.organization_id', :o, true)"), {"o": str(org)})
        o.execute(text("INSERT INTO blog_categories (id, organization_id, name) VALUES (gen_random_uuid(), :o, 'Tin vận hành')"), {"o": org})
        o.execute(text("INSERT INTO vehicles (id, organization_id, license_plate, vehicle_type, seat_capacity, status, is_active) "
                       "VALUES (gen_random_uuid(), :o, 'DEMO-OLD-1', 'Xe 16 chỗ', 16, 'AVAILABLE', true)"), {"o": org})
    try:
        n = cli.seed("pytest-demo-password", bus)["created"]
        # added to the 1 ADMIN, 2 STAFF, 5 DRIVER, 8 CUSTOMER and 6 vehicles of the first seed
        assert (n["users"], n["drivers"], n["customers"], n["vehicles"]) == (34, 10, 22, 14)
        assert n["ride_trips"] == 40 and n["blog_posts"] == 20 and n["operator_follows"] == 30
        assert n["social_trip_saves"] == 30 and n["notifications"] == 20 and n["social_reports"] == 7
        assert 100 <= n["social_trip_likes"] <= 200 and 50 <= n["social_comments"] <= 80
        assert "blog_categories" not in n or n["blog_categories"] == 3  # reuses the existing one
        assert cli.report(bus)["trips_by_status"] == {"SCHEDULED": 10, "OPEN": 10, "IN_PROGRESS": 8, "COMPLETED": 8, "CANCELLED": 4}
        assert cli.seed("another-password", bus)["created"] == {}
        with owner.connect() as o:
            for column in ("vehicle_id", "driver_id"):
                assert o.execute(text(
                    f"SELECT count(*) FROM ride_trips a JOIN ride_trips b ON a.{column} = b.{column} AND a.id < b.id "
                    "AND a.departure_time < b.arrival_time AND b.departure_time < a.arrival_time "
                    f"WHERE a.status <> 'CANCELLED' AND b.status <> 'CANCELLED' AND a.{IN_DEMO}"), code).scalar() == 0
            # a running trip has left its first stop and has not reached its last one
            assert o.execute(text(
                "SELECT count(*) FROM ride_trips t WHERE t.status = 'IN_PROGRESS' AND t." + IN_DEMO + " AND "
                "((SELECT departed_at FROM ride_trip_stops s WHERE s.ride_trip_id = t.id AND s.stop_order = 0) IS NULL OR "
                "(SELECT arrived_at FROM ride_trip_stops s WHERE s.ride_trip_id = t.id ORDER BY stop_order DESC LIMIT 1) IS NOT NULL)"), code).scalar() == 0
            assert o.execute(text(f"SELECT count(*) FROM ride_trip_locations WHERE {IN_DEMO}"), code).scalar() == 0
        assert cli.reset(bus, dry_run=True)["deleted"]["ride_trips"] == 40
        assert cli.report(bus)["rows"]["ride_trips"] == 40
        cli.reset(bus)
        left = cli.report(bus)["rows"]
        assert {k: v for k, v in left.items() if k != "audit_logs"} == {"vehicles": 1, "blog_categories": 1}
        cli.seed("pytest-demo-password", bus)  # and it can be seeded again
    finally:
        cli.reset(bus)
        with owner.begin() as o:
            o.execute(text("SELECT set_config('app.organization_id', :o, true)"), {"o": str(org)})
            for table in ("vehicles", "blog_categories", "audit_logs"):
                o.execute(text(f"DELETE FROM {table} WHERE organization_id = :o"), {"o": org})
            o.execute(text("DELETE FROM organizations WHERE id = :o"), {"o": org})


def test_driver_filter_and_avatar_of_a_demo_driver(network):
    d = _get(f"{SOCIAL}/public/operators/demo-may-tra")["drivers"][0]
    assert d["is_demo"] and d["avatar"]
    f = _get(f"{SOCIAL}/public/feed", driver_id=d["id"], limit=50)
    assert f["total"] > 0 and {p["driver"]["display_name"] for p in f["items"]} == {d["display_name"]}
