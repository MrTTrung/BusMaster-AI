"""Social Mobility (docs/enterprise/SOCIAL_MOBILITY_SPEC.md): feed of real trips,
GPS privacy, likes/saves, comments, reports and moderation, operator follow,
notifications from real events. Runs as the RLS runtime role; company A is the
public company of the test database, company B must never leak."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.core.config import settings
from app.services.ai.guard import AIRequestLimiter
from app.services.social import interactions
from tests.mobility.conftest import client
from tests.mobility.test_shared_ride import API, Net

SOCIAL = "/api/v1/social"
FORBIDDEN_KEYS = {"lat", "lng", "latitude", "longitude", "accuracy_m", "license_plate", "phone", "email",
                  "full_name", "driver_id", "vehicle_id", "customer_id", "user_id", "author_id", "password_hash"}


def _keys(obj) -> set:
    if isinstance(obj, dict):
        return set(obj) | set().union(*(_keys(v) for v in obj.values())) if obj else set()
    if isinstance(obj, list):
        return set().union(*(_keys(v) for v in obj)) if obj else set()
    return set()


def _feed(net, headers=None, **params):
    url = f"{SOCIAL}/feed" if headers else f"{SOCIAL}/public/feed"
    r = client.get(url, headers=headers, params={"route_id": net.route, **params})
    assert r.status_code == 200, r.text
    return r.json()


def _post(feed, trip_id):
    return next((p for p in feed["items"] if p["id"] == trip_id), None)


def _start(net):
    r = client.post(f"{API}/driver/trips/{net.trip}/start", headers=net.driver_account.headers)
    assert r.status_code == 200, r.text


def _notes(account, **params):
    r = client.get(f"{SOCIAL}/notifications", headers=account.headers, params=params)
    assert r.status_code == 200, r.text
    return r.json()["items"]


# ---- feed ------------------------------------------------------------------------
def test_feed_shows_real_trips_through_a_public_allowlist(world):
    net = Net(world)                       # OPEN trip of company A (the public company)
    other = Net(world, org="b")             # company B: never in A's feed
    f = _feed(net)
    post = _post(f, net.trip)
    assert post and post["status"] == "OPEN" and f["total"] >= 1
    assert not FORBIDDEN_KEYS & _keys(f), FORBIDDEN_KEYS & _keys(f)
    assert post["route"]["name"] == "Tuyến thử" and len(post["stops"]) == 4
    assert post["seats_available"] == 3 and post["gps_status"] is None and post["viewer"] is None
    assert post["booking_hint"]["from_stop_id"] == net.stops[0] and post["booking_hint"]["to_stop_id"] == net.stops[3]
    assert post["driver"] is None and post["vehicle"]["profile_id"] is None  # nothing approved: nothing shown
    assert _post(_feed(net, route_id=other.route), other.trip) is None
    assert client.get(f"{SOCIAL}/public/trips/{other.trip}").status_code == 404

    customer, _ = world.customer()
    assert net.book(customer, 0, 2, seats=2).status_code == 201
    assert _post(_feed(net), net.trip)["seats_available"] == 1  # least free seats over every segment

    # status filter; a SCHEDULED trip is listed but not bookable; CANCELLED stays out of the feed
    scheduled = Net(world, open_trip=False)
    s = _post(_feed(scheduled, status=["SCHEDULED"]), scheduled.trip)
    assert s and s["booking_hint"] is None and s["seats_available"] is None
    assert _post(_feed(scheduled, status=["IN_PROGRESS"]), scheduled.trip) is None
    r = client.post(f"{API}/trips/{scheduled.trip}/cancel", headers=scheduled.staff.headers, json={"reason": "Thử hủy"})
    assert r.status_code == 200, r.text
    assert _post(_feed(scheduled), scheduled.trip) is None
    shared = client.get(f"{SOCIAL}/public/trips/{scheduled.trip}")  # a shared link still answers
    assert shared.status_code == 200 and shared.json()["status"] == "CANCELLED"
    assert client.get(f"{SOCIAL}/public/feed", params={"limit": 51}).status_code == 422
    flt = client.get(f"{SOCIAL}/public/filters").json()
    assert any(r["id"] == net.route for r in flt["routes"]) and all(r["id"] != other.route for r in flt["routes"])


def test_feed_shows_approved_profiles_only(world):
    net = Net(world)
    with world.owner.begin() as o:
        o.execute(text("INSERT INTO driver_profiles (id, organization_id, driver_id, display_name, status, published, "
                       "published_at) VALUES (:i, :o, :d, 'Anh Tài', 'APPROVED', CAST(:c AS jsonb), now())"),
                  {"i": uuid.uuid4(), "o": world.org_a, "d": net.driver,
                   "c": json.dumps({"display_name": "Anh Tài", "bio": None, "years_experience": 5, "languages": []})})
    post = _post(_feed(net), net.trip)
    assert post["driver"]["display_name"] == "Anh Tài" and set(post["driver"]) == {"profile_id", "display_name"}


def test_gps_state_is_shown_without_coordinates(world, monkeypatch):
    net = Net(world)
    _start(net)
    post = _post(_feed(net, status=["IN_PROGRESS"]), net.trip)
    assert post["gps_status"] == "NO_SIGNAL" and post["last_position_at"] is None
    r = client.post(f"{API}/driver/trips/{net.trip}/locations", headers=net.driver_account.headers,
                    json={"lat": "10.762622", "lng": "106.660172", "recorded_at": datetime.now(timezone.utc).isoformat()})
    assert r.status_code == 201, r.text
    raw = client.get(f"{SOCIAL}/public/trips/{net.trip}").text
    assert "10.762622" not in raw and "106.660172" not in raw  # coordinates stay behind the Live Trip API
    post = client.get(f"{SOCIAL}/public/trips/{net.trip}").json()
    assert post["gps_status"] == "LIVE" and post["last_position_at"]
    monkeypatch.setattr(settings, "LOCATION_STALE_SECONDS", -1)
    assert client.get(f"{SOCIAL}/public/trips/{net.trip}").json()["gps_status"] == "STALE"
    # progress by stop, ETA from the schedule plus the observed delay
    url = f"{API}/driver/trips/{net.trip}/stops"
    assert client.post(f"{url}/0/arrive", headers=net.driver_account.headers).status_code == 200
    assert client.post(f"{url}/0/depart", headers=net.driver_account.headers).status_code == 200
    post = client.get(f"{SOCIAL}/public/trips/{net.trip}").json()
    assert post["stops"][0]["departed_at"] and post["stops"][1]["eta"] and post["delay_minutes"] is not None
    assert post["booking_hint"]["from_stop_id"] == net.stops[1]  # a stop already left cannot be booked from


# ---- likes, saves, viewer state ----------------------------------------------------
def test_likes_and_saves_are_unique_and_company_scoped(world):
    net = Net(world)
    customer, _ = world.customer()
    other, _ = world.customer()
    url = f"{SOCIAL}/trips/{net.trip}"
    assert client.put(f"{url}/like").status_code == 401
    assert client.put(f"{url}/like", headers=customer.headers).json() == {"active": True, "count": 1}
    assert client.put(f"{url}/like", headers=customer.headers).json() == {"active": True, "count": 1}  # no duplicate
    assert client.put(f"{url}/save", headers=customer.headers).json()["count"] == 1
    assert client.put(f"{url}/like", headers=other.headers).json()["count"] == 2
    booking = net.book(customer, 0, 1).json()["id"]
    mine = _post(_feed(net, headers=customer.headers), net.trip)["viewer"]
    assert mine == {"liked": True, "saved": True, "my_booking_id": booking}
    theirs = _post(_feed(net, headers=other.headers), net.trip)["viewer"]
    assert theirs == {"liked": True, "saved": False, "my_booking_id": None}  # never someone else's booking
    assert [p["id"] for p in client.get(f"{SOCIAL}/me/saved", headers=customer.headers).json()] == [net.trip]
    assert client.delete(f"{url}/like", headers=customer.headers).json() == {"active": False, "count": 1}
    assert client.delete(f"{url}/save", headers=customer.headers).json()["count"] == 0
    stranger, _ = world.customer(org="b")
    assert client.put(f"{url}/like", headers=stranger.headers).status_code == 404
    assert client.get(f"{url}", headers=stranger.headers).status_code == 404
    with world.owner.connect() as o:
        assert o.execute(text("SELECT count(*) FROM social_trip_likes WHERE ride_trip_id = :t"), {"t": net.trip}).scalar() == 1


# ---- comments --------------------------------------------------------------------
def test_comments_replies_labels_edit_and_soft_delete(world):
    net = Net(world)
    customer, _ = world.customer()
    url = f"{SOCIAL}/trips/{net.trip}/comments"
    r = client.post(url, headers=customer.headers, json={"body": "  Xe có wifi không?  "})
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["body"] == "Xe có wifi không?" and c["is_mine"] and c["author"]["kind"] == "CUSTOMER"
    assert c["author"]["label"].startswith("Khách hàng #") and "Pytest" not in c["author"]["label"]
    reply = client.post(url, headers=net.staff.headers, json={"body": "Có ạ.", "parent_id": c["id"]}).json()
    assert reply["author"]["kind"] == "OPERATOR" and reply["author"]["label"].startswith("Nhà xe")
    d = client.post(url, headers=net.driver_account.headers, json={"body": "Tài xế xin chào", "parent_id": c["id"]}).json()
    assert d["author"] == {"label": "Tài xế", "kind": "DRIVER", "avatar": None}  # pictures: seeded demo accounts only
    assert client.post(url, headers=customer.headers, json={"body": "x", "parent_id": reply["id"]}).status_code == 422
    assert client.post(url, headers=customer.headers, json={"body": "   "}).status_code == 422
    assert client.post(url, headers=customer.headers, json={"body": "a" * 1001}).status_code == 422
    dup = client.post(url, headers=customer.headers, json={"body": "Xe có wifi không?"})
    assert dup.status_code == 409 and dup.json()["code"] == "DUPLICATE_COMMENT"
    assert client.post(url, json={"body": "ẩn danh"}).status_code == 401

    public = client.get(f"{SOCIAL}/public/trips/{net.trip}/comments").json()
    assert public["total"] == 1 and len(public["items"][0]["replies"]) == 2
    assert not FORBIDDEN_KEYS & _keys(public) and public["items"][0]["is_mine"] is False
    assert client.get(f"{SOCIAL}/public/trips/{net.trip}").json()["comment_count"] == 3

    other, _ = world.customer()
    assert client.patch(f"{SOCIAL}/comments/{c['id']}", headers=other.headers, json={"body": "hack"}).status_code == 404
    assert client.delete(f"{SOCIAL}/comments/{c['id']}", headers=other.headers).status_code == 404
    e = client.patch(f"{SOCIAL}/comments/{c['id']}", headers=customer.headers, json={"body": "Xe có ổ cắm sạc không?"})
    assert e.status_code == 200 and e.json()["edited_at"]
    assert client.delete(f"{SOCIAL}/comments/{c['id']}", headers=customer.headers).status_code == 204
    after = client.get(f"{SOCIAL}/public/trips/{net.trip}/comments").json()["items"]
    assert after[0]["status"] == "DELETED" and after[0]["body"] is None and len(after[0]["replies"]) == 2  # thread kept
    assert client.patch(f"{SOCIAL}/comments/{c['id']}", headers=customer.headers, json={"body": "x"}).status_code == 409
    with world.owner.connect() as o:  # soft delete: kept as evidence
        assert o.execute(text("SELECT status FROM social_comments WHERE id = :i"), {"i": c["id"]}).scalar() == "DELETED"
    stranger, _ = world.customer(org="b")
    assert client.post(url, headers=stranger.headers, json={"body": "xin chào"}).status_code == 404


def test_comment_rate_limit(world, monkeypatch):
    net = Net(world)
    customer, _ = world.customer()
    monkeypatch.setattr(interactions, "comment_limiter", AIRequestLimiter(2, 300))
    url = f"{SOCIAL}/trips/{net.trip}/comments"
    assert [client.post(url, headers=customer.headers, json={"body": f"Câu {n}"}).status_code for n in range(2)] == [201, 201]
    r = client.post(url, headers=customer.headers, json={"body": "Câu 3"})
    assert r.status_code == 429 and r.json()["code"] == "COMMENT_RATE_LIMITED" and r.headers.get("retry-after")


# ---- reports and moderation -----------------------------------------------------------
def test_reports_and_admin_moderation(world):
    net = Net(world)
    author, _ = world.customer()
    reporter, _ = world.customer()
    c = client.post(f"{SOCIAL}/trips/{net.trip}/comments", headers=author.headers, json={"body": "Nội dung vi phạm"}).json()
    rep = f"{SOCIAL}/comments/{c['id']}/report"
    assert client.post(rep, headers=author.headers, json={"reason": "SPAM"}).status_code == 422  # own comment
    assert client.post(rep, headers=reporter.headers, json={"reason": "BAD"}).status_code == 422
    assert client.post(rep, headers=reporter.headers, json={"reason": "ABUSE", "note": "xúc phạm"}).status_code == 201
    assert client.post(rep, headers=reporter.headers, json={"reason": "SPAM"}).status_code == 409

    queue = f"{SOCIAL}/moderation/reports"
    assert client.get(queue, headers=reporter.headers).status_code == 403
    elsewhere = world.user("STAFF", branch=world.branch("khác"))
    assert client.get(queue, headers=elsewhere.headers).json() == []           # other branch: nothing
    assert client.get(queue, headers=world.user("STAFF").headers).json() == []  # unassigned: nothing
    staff_view = client.get(queue, headers=net.staff.headers).json()
    assert [r["comment"]["id"] for r in staff_view] == [c["id"]]
    hide = f"{SOCIAL}/moderation/comments/{c['id']}/hide"
    assert client.post(hide, headers=net.staff.headers, json={"reason": "Vi phạm"}).status_code == 403  # STAFF reads only
    assert client.post(hide, headers=net.admin.headers, json={"reason": " "}).status_code == 422
    r = client.post(hide, headers=net.admin.headers, json={"reason": "Ngôn từ xúc phạm"})
    assert r.status_code == 200 and r.json()["status"] == "HIDDEN"
    assert client.post(hide, headers=net.admin.headers, json={"reason": "lại"}).status_code == 409
    assert client.get(f"{SOCIAL}/public/trips/{net.trip}/comments").json()["total"] == 0
    assert client.get(queue, headers=net.admin.headers, params={"status": "ACTIONED"}).json()[0]["status"] == "ACTIONED"
    mine = client.get(f"{SOCIAL}/me/comments", headers=author.headers).json()
    assert mine[0]["status"] == "HIDDEN" and mine[0]["moderation_reason"] == "Ngôn từ xúc phạm"
    assert client.post(f"{SOCIAL}/moderation/comments/{c['id']}/unhide", headers=net.admin.headers).status_code == 200
    assert client.get(f"{SOCIAL}/public/trips/{net.trip}/comments").json()["total"] == 1
    other = client.post(f"{SOCIAL}/trips/{net.trip}/comments", headers=author.headers, json={"body": "Câu khác"}).json()
    client.post(f"{SOCIAL}/comments/{other['id']}/report", headers=reporter.headers, json={"reason": "SPAM"})
    rid = next(r["id"] for r in client.get(queue, headers=net.admin.headers, params={"status": "OPEN"}).json())
    assert client.post(f"{SOCIAL}/moderation/reports/{rid}/dismiss", headers=net.admin.headers).json()["status"] == "DISMISSED"
    assert client.post(f"{SOCIAL}/moderation/reports/{rid}/dismiss", headers=net.admin.headers).status_code == 409
    with world.owner.connect() as o:
        actions = {r[0] for r in o.execute(text("SELECT action FROM audit_logs WHERE actor_user_id = :u"), {"u": net.admin.id})}
    assert {"social_comment.hide", "social_comment.unhide", "social_report.dismiss"} <= actions


# ---- operator and notifications ---------------------------------------------------------
def test_operator_profile_and_follow(world):
    public = client.get(f"{SOCIAL}/public/operator").json()
    assert public["is_following"] is None and {"name", "follower_count", "trips", "rating_count"} <= set(public)
    fan, _ = world.customer()
    before = client.get(f"{SOCIAL}/operator", headers=fan.headers).json()
    assert before["is_following"] is False
    assert client.put(f"{SOCIAL}/operator/follow", headers=fan.headers).json() == {"active": True, "count": before["follower_count"] + 1}
    assert client.put(f"{SOCIAL}/operator/follow", headers=fan.headers).json()["count"] == before["follower_count"] + 1
    assert client.get(f"{SOCIAL}/operator", headers=fan.headers).json()["is_following"] is True
    b_user, _ = world.customer(org="b")  # follows its own company only
    assert client.put(f"{SOCIAL}/operator/follow", headers=b_user.headers).json()["count"] == 1
    assert client.get(f"{SOCIAL}/public/operator").json()["follower_count"] == before["follower_count"] + 1
    assert client.delete(f"{SOCIAL}/operator/follow", headers=fan.headers).json()["active"] is False


def test_notifications_come_from_real_events_only(world):
    fan, _ = world.customer()
    client.put(f"{SOCIAL}/operator/follow", headers=fan.headers)
    net = Net(world, open_trip=False)
    assert _notes(fan) == []  # a SCHEDULED trip is not announced
    assert client.post(f"{API}/trips/{net.trip}/open", headers=net.staff.headers).status_code == 200
    opened = _notes(fan)
    assert [n["kind"] for n in opened] == ["trip.opened"] and opened[0]["link"] == f"/trips/{net.trip}"

    rider, _ = world.customer()
    near, _ = world.customer()
    saver, _ = world.customer()
    assert net.book(rider, 0, 3).status_code == 201
    assert net.book(near, 1, 3).status_code == 201
    client.put(f"{SOCIAL}/trips/{net.trip}/save", headers=saver.headers)
    _start(net)
    for who in (rider, near, saver):
        assert "trip.started" in [n["kind"] for n in _notes(who)]
    assert "trip.started" not in [n["kind"] for n in _notes(fan)]
    url = f"{API}/driver/trips/{net.trip}/stops"
    client.post(f"{url}/0/arrive", headers=net.driver_account.headers)
    client.post(f"{url}/0/depart", headers=net.driver_account.headers)
    assert "trip.approaching_pickup" in [n["kind"] for n in _notes(near)]
    assert "trip.approaching_pickup" not in [n["kind"] for n in _notes(rider)]  # picked up at stop 0

    c = client.post(f"{SOCIAL}/trips/{net.trip}/comments", headers=rider.headers, json={"body": "Còn chỗ để hành lý?"}).json()
    client.post(f"{SOCIAL}/trips/{net.trip}/comments", headers=rider.headers, json={"body": "Tự trả lời", "parent_id": c["id"]})
    assert "comment.reply" not in [n["kind"] for n in _notes(rider)]  # not for a self-reply
    client.post(f"{SOCIAL}/trips/{net.trip}/comments", headers=net.staff.headers, json={"body": "Có ạ", "parent_id": c["id"]})
    replies = [n for n in _notes(rider) if n["kind"] == "comment.reply"]
    assert len(replies) == 1 and replies[0]["link"].startswith(f"/trips/{net.trip}#comment-")

    count = client.get(f"{SOCIAL}/notifications/unread-count", headers=rider.headers).json()["unread"]
    assert count == len(_notes(rider))
    first = _notes(rider)[0]["id"]
    assert client.post(f"{SOCIAL}/notifications/{first}/read", headers=fan.headers).status_code == 404  # not hers
    assert client.post(f"{SOCIAL}/notifications/{first}/read", headers=rider.headers).json()["read_at"]
    assert client.get(f"{SOCIAL}/notifications/unread-count", headers=rider.headers).json()["unread"] == count - 1
    assert client.post(f"{SOCIAL}/notifications/read-all", headers=rider.headers).json()["updated"] == count - 1
    assert _notes(rider, unread_only=True) == []


def test_first_journal_publication_notifies_followers_once(world):
    fan, _ = world.customer()
    client.put(f"{SOCIAL}/operator/follow", headers=fan.headers)
    staff, admin = world.user("STAFF"), world.user("ADMIN")
    post = client.post("/api/v1/blog/posts", headers=staff.headers, json={"title": "Lịch chạy Tết", "body": "Nội dung"}).json()
    client.post(f"/api/v1/blog/posts/{post['id']}/submit", headers=staff.headers)
    assert client.post(f"/api/v1/blog/posts/{post['id']}/approve", headers=admin.headers).status_code == 200
    assert [n["kind"] for n in _notes(fan)] == ["journal.published"]
    client.put(f"/api/v1/blog/posts/{post['id']}", headers=staff.headers, json={"title": "Lịch chạy Tết (sửa)", "body": "Mới"})
    client.post(f"/api/v1/blog/posts/{post['id']}/submit", headers=staff.headers)
    assert client.post(f"/api/v1/blog/posts/{post['id']}/approve", headers=admin.headers).status_code == 200
    assert len(_notes(fan)) == 1  # an update of a published post is not "new"


# ---- RLS with the runtime role ------------------------------------------------------
def test_social_tables_are_isolated_by_rls_for_the_runtime_role(world):
    net = Net(world)
    customer, _ = world.customer()
    client.put(f"{SOCIAL}/trips/{net.trip}/like", headers=customer.headers)
    client.post(f"{SOCIAL}/trips/{net.trip}/comments", headers=customer.headers, json={"body": "Riêng công ty A"})
    from app.core.tenancy import clear_organization, set_organization
    from app.db.session import SessionLocal

    with SessionLocal() as db:
        assert db.execute(text("SELECT rolbypassrls OR rolsuper FROM pg_roles WHERE rolname = current_user")).scalar() is False
        clear_organization(db)
        set_organization(db, world.org_b)
        for table in ("social_trip_likes", "social_comments", "notifications", "operator_follows"):
            assert db.execute(text(f"SELECT count(*) FROM {table} WHERE organization_id = :a"), {"a": world.org_a}).scalar() == 0
        with pytest.raises(Exception) as exc:  # WITH CHECK refuses a row of another company
            db.execute(text("INSERT INTO operator_follows (organization_id, user_id) VALUES (:a, :u)"),
                       {"a": world.org_a, "u": customer.id})
        assert "row-level security" in str(exc.value).lower() or "violates" in str(exc.value).lower()
        db.rollback()
        try:
            db.execute(text("TRUNCATE social_comments"))
            raise AssertionError("runtime role could TRUNCATE")
        except Exception as e:  # noqa: BLE001
            assert "permission denied" in str(e).lower()
            db.rollback()
