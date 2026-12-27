"""app/cli/demo_activity.py: demo companies keep running, history only grows.

Seeded with the owner role; the activity itself runs as the RLS runtime role."""

from __future__ import annotations

import os
import uuid
from datetime import datetime, time, timedelta, timezone

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.cli import demo_activity as act
from app.cli import seed_social_demo as cli
from app.core.config import settings
from app.services.mobility import common
from app.services.social.demo_dataset import OPERATORS
from tests.mobility.conftest import client

ONE = OPERATORS[0]
# The seed places its trips around "now", so which trips are due or already open depends on the hour of the run.
# The coming noon keeps every run the same, and stays ahead of the real clock as create_trip requires.
NOON = datetime.combine(datetime.now(cli.VN).date(), time(12), cli.VN)
BASE = (NOON if NOON > datetime.now(cli.VN) else NOON + timedelta(days=1)).astimezone(timezone.utc)
CODES = {"c": [op.slug for op in OPERATORS]}
IN_DEMO = "organization_id IN (SELECT id FROM organizations WHERE code = ANY(:c))"
HISTORY = ("users", "drivers", "vehicles", "customers", "ride_trips", "ride_trip_stops", "ride_bookings", "blog_posts", "social_trip_likes",
           "social_trip_saves", "social_comments", "social_reports", "operator_follows", "blog_bookmarks", "notifications", "reviews")
# what a person wrote: never changed afterwards by the activity
CONTENT = {"social_comments": "body, status, author_id, created_at", "blog_posts": "title, status", "social_trip_likes": "created_at",
           "operator_follows": "created_at", "notifications": "title, read_at", "reviews": "rating, comment", "users": "email, password_hash"}


@pytest.fixture
def world():
    owner = create_engine(os.environ["TEST_OWNER_DATABASE_URL"])
    patch = pytest.MonkeyPatch()
    patch.setattr(cli, "SessionLocal", sessionmaker(bind=owner, autoflush=False))
    patch.setattr(settings, "DEPLOYMENT_ENVIRONMENT", "staging")
    cli.seed("pytest-demo-password", now=BASE)
    yield World(owner)
    cli.reset()
    with owner.begin() as o:
        o.execute(text("DELETE FROM organizations WHERE code = ANY(:c)"), CODES)
    patch.undo()
    owner.dispose()


class World:
    def __init__(self, owner):
        self.owner = owner

    def q(self, sql, **params):
        with self.owner.connect() as o:
            return o.execute(text(sql), {**CODES, **params}).all()

    def do(self, sql, **params):
        with self.owner.begin() as o:
            o.execute(text(sql), params)

    def ids(self, table):
        key = {"social_trip_likes": "ride_trip_id, user_id", "social_trip_saves": "ride_trip_id, user_id", "blog_bookmarks": "user_id, post_id",
               "operator_follows": "organization_id, user_id"}.get(table, "id")
        return set(self.q(f"SELECT {key} FROM {table} WHERE {IN_DEMO}"))

    def content(self, table):
        return set(self.q(f"SELECT {CONTENT[table]} FROM {table} WHERE {IN_DEMO}"))

    def others(self):
        return [self.q(f"SELECT count(*) FROM {t} WHERE NOT ({IN_DEMO})")[0][0] for t in (*HISTORY, "audit_logs", "bookings", "payments")]


def in_hours(hours):
    return BASE + timedelta(hours=hours)


def total(result, key):
    return sum(c.get(key, 0) for c in result["companies"].values())


def test_history_only_grows_and_overdue_trips_are_completed(world):
    before, texts, others = {t: world.ids(t) for t in HISTORY}, {t: world.content(t) for t in CONTENT}, world.others()
    old = dict(world.q(f"SELECT id, status FROM ride_trips WHERE {IN_DEMO}"))
    now = in_hours(12)
    result = act.run(now=now)
    assert len(result["companies"]) == 6 and result["blocked"] == []
    assert total(result, "completed") > 0 and total(result, "created") > 0
    for table in HISTORY:
        assert before[table] <= world.ids(table), table  # nothing disappeared
    for table, rows in texts.items():
        assert rows <= world.content(table), table  # nothing was overwritten
    for table in ("ride_trips", "social_trip_likes", "social_comments", "notifications", "reviews", "ride_bookings"):
        assert len(world.ids(table)) > len(before[table]), table
    assert world.others() == others

    new = dict(world.q(f"SELECT id, status FROM ride_trips WHERE {IN_DEMO}"))
    for trip_id, status in old.items():
        if status in ("COMPLETED", "CANCELLED"):
            assert new[trip_id] == status
        else:
            assert new[trip_id] != "CANCELLED"
    # completed means: started, every stop recorded in order, nobody left on board, and an audit row
    done = f"t.status = 'COMPLETED' AND t.{IN_DEMO}"
    assert world.q(f"SELECT t.id FROM ride_trips t WHERE {done} AND (actual_start IS NULL OR actual_end < actual_start OR actual_end > :now)", now=now) == []
    assert world.q(f"SELECT 1 FROM ride_trip_stops s JOIN ride_trips t ON t.id = s.ride_trip_id WHERE {done} AND s.arrived_at IS NULL") == []
    assert world.q(f"SELECT 1 FROM ride_trip_stops a JOIN ride_trip_stops b ON b.ride_trip_id = a.ride_trip_id AND b.stop_order = a.stop_order + 1 "
                   f"JOIN ride_trips t ON t.id = a.ride_trip_id WHERE {done} AND (a.departed_at < a.arrived_at OR b.arrived_at < a.departed_at)") == []
    assert world.q(f"SELECT 1 FROM ride_bookings b JOIN ride_trips t ON t.id = b.ride_trip_id WHERE {done} AND b.status IN ('BOOKED','BOARDED')") == []
    completed = [str(i) for i, s in new.items() if s == "COMPLETED" and old.get(i) != "COMPLETED"]
    logged = world.q("SELECT DISTINCT target_id FROM audit_logs WHERE action = 'ride_trip.complete' AND target_id = ANY(:ids)", ids=completed)
    assert len(completed) == total(result, "completed") == len(logged)
    # nothing is overdue, no position, no money, no seat sold twice, no vehicle or driver on two trips at once
    assert world.q(f"SELECT id FROM ride_trips WHERE status IN ('SCHEDULED','OPEN') AND departure_time < :t AND {IN_DEMO}", t=now - timedelta(minutes=5)) == []
    for table in ("ride_trip_locations", "payments", "refunds", "bookings"):
        assert world.q(f"SELECT count(*) FROM {table} WHERE {IN_DEMO}")[0][0] == 0
    for column in ("vehicle_id", "driver_id"):
        assert world.q(f"SELECT 1 FROM ride_trips a JOIN ride_trips b ON a.{column} = b.{column} AND a.id < b.id AND a.departure_time < b.arrival_time "
                       f"AND b.departure_time < a.arrival_time WHERE a.status <> 'CANCELLED' AND b.status <> 'CANCELLED' AND a.{IN_DEMO}") == []


def test_second_run_adds_nothing_and_later_runs_keep_adding(world):
    now = in_hours(1)
    act.run(now=now)
    before = {t: world.ids(t) for t in HISTORY}
    again = act.run(now=now)
    assert again["blocked"] == [] and all(c == {} for c in again["companies"].values())
    assert {t: world.ids(t) for t in HISTORY} == before
    finished = world.q(f"SELECT count(*) FROM ride_trips WHERE status = 'COMPLETED' AND {IN_DEMO}")[0][0]
    for hours in (25, 49):  # two days later the completed trips are still there and new ones wait
        act.run(now=in_hours(hours))
        more = world.q(f"SELECT count(*) FROM ride_trips WHERE status = 'COMPLETED' AND {IN_DEMO}")[0][0]
        assert more > finished
        finished = more
        assert before["ride_trips"] <= world.ids("ride_trips")
        ahead = world.q(f"SELECT organization_id, count(*) FROM ride_trips WHERE status IN ('OPEN','SCHEDULED') AND departure_time > :t AND {IN_DEMO} GROUP BY 1", t=in_hours(hours))
        assert len(ahead) == 6 and all(n >= 4 for _, n in ahead)


def test_a_trip_that_does_not_qualify_is_left_and_reported(world):
    """A booking of somebody who is not a demo customer is not decided by a machine."""
    trip, org = world.q("SELECT b.ride_trip_id, b.organization_id FROM ride_bookings b JOIN ride_trips t ON t.id = b.ride_trip_id JOIN organizations o "
                        "ON o.id = t.organization_id WHERE o.code = :one AND t.status = 'OPEN' AND b.status = 'BOOKED' LIMIT 1", one=ONE.slug)[0]
    guest, booking = uuid.uuid4(), world.q("SELECT id FROM ride_bookings WHERE ride_trip_id = :t AND status = 'BOOKED' LIMIT 1", t=trip)[0][0]
    keep = world.q("SELECT customer_id FROM ride_bookings WHERE id = :b", b=booking)[0][0]
    world.do("INSERT INTO customers (id, organization_id, full_name, phone) VALUES (:g, :o, 'Khách tại quầy', '0000999001')", g=guest, o=org)
    world.do("UPDATE ride_bookings SET customer_id = :g WHERE id = :b", g=guest, b=booking)
    try:
        result = act.run(only=ONE.slug, now=in_hours(24))
        assert any(str(trip) in line and "Passengers are still" in line for line in result["blocked"])
        assert world.q("SELECT status FROM ride_trips WHERE id = :t", t=trip)[0][0] == "IN_PROGRESS"
        assert world.q("SELECT status FROM ride_bookings WHERE id = :b", b=booking)[0][0] == "BOOKED"
    finally:
        world.do("UPDATE ride_bookings SET customer_id = :k WHERE id = :b", k=keep, b=booking)
        world.do("DELETE FROM customers WHERE id = :g", g=guest)


def test_limits_dry_run_and_lock(world, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_ACTIVITY_MAX_NEW_TRIPS", 1)
    before = {t: world.ids(t) for t in HISTORY}
    plan = act.run(dry_run=True)
    assert {t: world.ids(t) for t in HISTORY} == before and all(c["to_create"] <= 1 for c in plan["companies"].values())
    with world.owner.connect() as other:
        other.execute(text("SELECT pg_advisory_lock(:k)"), {"k": act.LOCK_KEY})
        assert "skipped" in act.run()
        other.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": act.LOCK_KEY})
    assert {t: world.ids(t) for t in HISTORY} == before
    result = act.run()
    assert result["companies"] and all(c.get("created", 0) <= 1 for c in result["companies"].values())
    assert act.report(ONE.slug)[ONE.slug]["trips"]["COMPLETED"] >= 2


def test_seed_does_not_put_back_what_a_person_removed(world):
    trip, user = world.q(f"SELECT ride_trip_id, user_id FROM social_trip_likes WHERE {IN_DEMO} LIMIT 1")[0]
    world.do("DELETE FROM social_trip_likes WHERE ride_trip_id = :t AND user_id = :u", t=trip, u=user)
    assert cli.seed("another-password")["created"] == {}
    assert (trip, user) not in world.ids("social_trip_likes")


def test_guards(world, monkeypatch, capsys):
    db = world.q("SELECT current_database()")[0][0]
    ran = []
    monkeypatch.setattr(act, "run", lambda **k: ran.append(k) or {})
    monkeypatch.setattr(act.signal, "signal", lambda *a: None)

    class Stop(Exception):
        pass

    def sleep(_):
        raise Stop

    monkeypatch.setattr(act.clock, "sleep", sleep)
    assert settings.DEMO_ACTIVITY_ENABLED is False  # the default
    with pytest.raises(Stop):  # switched off: waits and writes nothing
        act.main(["loop", "--confirm-database", db])
    assert ran == []
    monkeypatch.setattr(settings, "DEMO_ACTIVITY_ENABLED", True)
    with pytest.raises(Stop):
        act.main(["loop", "--confirm-database", db])
    assert len(ran) == 1
    monkeypatch.setattr(settings, "DEPLOYMENT_ENVIRONMENT", "local")
    assert act.main(["loop", "--confirm-database", db]) == 2  # the schedule is for staging only
    for environment in ("production", ""):
        monkeypatch.setattr(settings, "DEPLOYMENT_ENVIRONMENT", environment)
        for command in ("run", "report", "loop"):
            assert act.main([command, "--confirm-database", db]) == 2
    monkeypatch.setattr(settings, "DEPLOYMENT_ENVIRONMENT", "staging")
    assert act.main(["run", "--confirm-database", "some_other_db"]) == 2
    assert len(ran) == 1
    before = len(world.ids("ride_trips"))
    assert cli.main(["reset", "--company", "partners", "--confirm-database", db]) == 2  # needs --delete-history
    assert "--delete-history" in capsys.readouterr().err and len(world.ids("ride_trips")) == before


def test_a_real_company_with_a_demo_code_is_refused(world):
    world.do("UPDATE organizations SET is_demo = false WHERE code = :one", one=ONE.slug)
    try:
        with pytest.raises(cli.SeedRefused):
            act.run(only=ONE.slug)
    finally:
        world.do("UPDATE organizations SET is_demo = true WHERE code = :one", one=ONE.slug)


def test_feed_shows_new_and_completed_trips_and_the_clock_is_real_again(world, monkeypatch):
    act.run()
    assert abs(common.now() - datetime.now(timezone.utc)) < timedelta(seconds=5)
    monkeypatch.setattr(settings, "PUBLIC_ORGANIZATION_CODE", ONE.slug)
    monkeypatch.setattr(settings, "DEMO_NETWORK_ORGANIZATION_CODES", ",".join(CODES["c"]))
    items = client.get("/api/v1/social/public/feed", params={"limit": 50}).json()["items"]
    assert {"OPEN", "COMPLETED"} <= {p["status"] for p in items} and all(p["gps_status"] is None for p in items)
