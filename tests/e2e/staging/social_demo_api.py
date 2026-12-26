"""Social Mobility on staging, per role, inside demo-busmaster only (docs/enterprise/SOCIAL_DEMO.md).

    python -I tests/e2e/staging/social_demo_api.py <fullchain.pem>

Uses the accounts of scripts/seed_social_demo.py. It writes likes, comments and one
moderation decision in demo-busmaster and leaves them there as history: one hidden
comment and its report per run. Nothing needs to be reset afterwards.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from seed_staging_demo import Api, items  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
api = Api(sys.argv[1])
password = (ROOT / "tests/e2e/out/social-demo.password").read_text(encoding="utf-8").strip()
failed = 0


def check(name, ok, detail=""):
    global failed
    failed += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}{'' if ok else f' - {str(detail)[:300]}'}")


def login(key):
    token = api.login(f"{key}.busmaster@demo.example.com", password)
    check(f"{key} signs in", bool(token))
    return token


admin, staff, driver, a, b = (login(k) for k in ("admin", "nhanvien", "taixe1", "khach1", "khach2"))
S = "/social"
org = api.ok("GET", "/organizations/current", admin)
check("accounts belong to demo-busmaster", org["code"] == "demo-busmaster", org)

feed = api.ok("GET", f"{S}/feed", a, params={"limit": 50, "operator": "demo-busmaster"})
check("feed has at least 36 trips", feed["total"] >= 36, feed["total"])
check("counters equal the stored comments", all(
    p["comment_count"] == sum(1 + len(t["replies"]) for t in api.ok("GET", f"{S}/trips/{p['id']}/comments", a, params={"limit": 50})["items"] if t["status"] == "VISIBLE")
    for p in feed["items"][:12]))
check("no GPS state on a demo trip", all(p["gps_status"] is None for p in feed["items"]))
trip = next(p for p in feed["items"] if p["status"] == "OPEN" and p["booking_hint"])
url = f"{S}/trips/{trip['id']}"

for action in ("like", "save"):
    first = api.ok("GET", url, a)["viewer"]["liked" if action == "like" else "saved"]
    on = api.ok("PUT", f"{url}/{action}", a)
    off = api.ok("DELETE", f"{url}/{action}", a)
    check(f"{action}: on and off through the API", on["active"] and not off["active"] and (action == "save" or off["count"] == on["count"] - 1), (on, off))
    if first:
        api.ok("PUT", f"{url}/{action}", a)
off = api.ok("DELETE", f"{S}/operator/follow", a)
on = api.ok("PUT", f"{S}/operator/follow", a)
check("follow counts real rows", on["count"] == off["count"] + 1, (off, on))
r = api.call("POST", "/mobility/bookings", a, json={"ride_trip_id": trip["id"], "pickup_stop_id": trip["stops"][0]["stop_id"],
                                                    "dropoff_stop_id": trip["stops"][-1]["stop_id"], "seats": 1})
check("demo booking stays refused", r.status_code == 409 and r.json()["code"] == "DEMO_NOT_BOOKABLE", r.text)

# comment -> report -> moderation
c = api.ok("POST", f"{url}/comments", a, json={"body": "Bình luận kiểm thử E2E, sẽ bị ẩn"})
api.ok("POST", f"{S}/comments/{c['id']}/report", b, json={"reason": "SPAM"})
queue = api.ok("GET", f"{S}/moderation/reports", admin, params={"status": "OPEN"})
mine = next((x for x in queue if x["comment"]["id"] == c["id"]), None)
check("ADMIN sees the new report", mine is not None and len(queue) >= 5, len(queue))
for status in ("OPEN", "ACTIONED", "DISMISSED"):
    rows = api.ok("GET", f"{S}/moderation/reports", admin, params={"status": status})
    check(f"ADMIN filters {status}", rows and all(x["status"] == status for x in rows), len(rows))
branch = api.ok("GET", "/auth/me", staff).get("branch_id")
rows = api.ok("GET", f"{S}/moderation/reports", staff)
check("STAFF sees its branch only", rows and all(x["trip"]["branch_id"] == branch for x in rows), rows[:1])
hide = f"{S}/moderation/comments/{c['id']}/hide"
check("STAFF cannot hide", api.call("POST", hide, staff, json={"reason": "thử nghiệm"}).status_code == 403)
check("hiding needs a reason", api.call("POST", hide, admin, json={"reason": ""}).status_code == 422)
api.ok("POST", hide, admin, json={"reason": "Kiểm thử E2E"})
seen = next(t for t in api.ok("GET", f"{url}/comments", b, params={"limit": 50})["items"] if t["id"] == c["id"]) \
    if any(t["id"] == c["id"] for t in api.ok("GET", f"{url}/comments", b, params={"limit": 50})["items"]) else None
check("hidden text is gone for readers", seen is None or not seen["body"], seen)
for name, token in (("CUSTOMER", a), ("DRIVER", driver)):
    check(f"{name} cannot open the moderation queue", api.call("GET", f"{S}/moderation/reports", token).status_code == 403)
check("visitor cannot open the moderation queue", api.call("GET", f"{S}/moderation/reports").status_code == 401)

# driver scope
own = items(api.ok("GET", "/mobility/driver/trips", driver))
admin_trips = {t["id"]: t for t in items(api.ok("GET", "/mobility/trips", admin, params={"limit": 200}))}
check("DRIVER has assigned trips, all its own", own and len({t["driver_id"] for t in own}) == 1, len(own))
foreign = next(t for t in admin_trips.values() if t["driver_id"] != own[0]["driver_id"])
check("DRIVER cannot open another driver's trip", api.call("GET", f"/mobility/driver/trips/{foreign['id']}", driver).status_code == 404)

# notifications, isolation, older modules
check("CUSTOMER has notifications", api.ok("GET", f"{S}/notifications", a)["total"] >= 3)
other = next(p for p in api.ok("GET", f"{S}/feed", a, params={"limit": 50, "operator": "demo-sen-do"})["items"])
check("cannot like in another company", api.call("PUT", f"{S}/trips/{other['id']}/like", a).status_code == 404)
people = items(api.ok("GET", "/users", admin, params={"limit": 200}))
check("ADMIN sees demo accounts only", people and all(u["email"].endswith("example.com") for u in people), len(people))
for path in ("/bookings", "/trips", "/schedules", "/vehicles/", "/drivers", "/customers", "/branches", "/incidents", "/vehicle-costs",
             "/vehicle-documents", "/blog/posts", "/mobility/stops", "/mobility/routes", "/mobility/bookings", "/price-rules", "/audit-logs", "/reviews"):
    code = api.call("GET", path, admin).status_code
    check(f"module answers: {path}", code == 200, code)
print("failed:", failed)
sys.exit(1 if failed else 0)
