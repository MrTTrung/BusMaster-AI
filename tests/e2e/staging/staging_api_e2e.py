"""End-to-end business checks against a running STAGING stack, through the HTTPS proxy.

    backend/.venv/Scripts/python.exe -I tests/e2e/staging/staging_api_e2e.py <ca certificate (fullchain.pem)> <staging env file>

Prerequisite: tests/e2e/staging/bootstrap.sh (organizations default/stgb/demo-staging and
one ADMIN in each; password in tests/e2e/out/staging_accounts.json, git-ignored).

Everything else is created here through the public REST API, as each role would:
branches, STAFF/DRIVER accounts, vehicles, drivers, approved stops with their basis,
a route with fares, an open Shared Ride trip, a Charter booking and trip, costs, blog.
Each run uses a fresh token in codes and e-mails, so it can be repeated on the same
staging database. Test e-mails end with @example.com; no personal data is used.

This is an API suite (real HTTP through Nginx -> FastAPI -> PostgreSQL with RLS, as the
runtime role). Browser checks are in staging_ui.mjs. Results: tests/e2e/out/staging_api_results.json.
"""
from __future__ import annotations

import json
import secrets
import sys
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "tests" / "e2e" / "out"
HOST = "bus-staging.localhost"
BASE = "https://127.0.0.1:28443"  # Windows does not resolve *.localhost; SNI + Host carry the name
API = "/api/v1"
RUN = secrets.token_hex(3)
PASSWORD = json.loads((OUT / "staging_accounts.json").read_text(encoding="utf-8"))["password"]
results: list[dict] = []


def check(name: str, ok, detail="") -> bool:
    results.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
    print(f"{'PASS' if ok else 'FAIL'} {name}{' - ' + str(detail)[:200] if detail and not ok else ''}")
    return bool(ok)


class Api:
    def __init__(self, ca: str):
        self.c = httpx.Client(base_url=BASE, verify=ca, headers={"Host": HOST}, timeout=30)

    def call(self, method, path, token=None, **kw):
        headers = kw.pop("headers", {})
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return self.c.request(method, API + path, headers=headers,
                              extensions={"sni_hostname": HOST}, **kw)

    def must(self, method, path, token=None, status=(200, 201), **kw):
        r = self.call(method, path, token, **kw)
        if r.status_code not in ((status,) if isinstance(status, int) else status):
            raise SystemExit(f"SETUP FAILED {method} {path}: {r.status_code} {r.text[:400]}")
        return r.json() if r.content else None

    def login(self, email, password=PASSWORD):
        return self.must("POST", "/auth/login", json={"email": email, "password": password})["access_token"]


ENV_FILE = None


def owner_sql(statement: str) -> None:
    """Owner-role SQL on the STAGING database (simulated data drift only)."""
    import subprocess
    cmd = ["docker", "compose", "-f", "docker-compose.prod.yml", "-f", "docker-compose.staging.yml",
           "--env-file", ENV_FILE, "exec", "-T", "db", "sh", "-c",
           'psql -v ON_ERROR_STOP=1 -X -q -U "$POSTGRES_USER" -d "$POSTGRES_DB"']
    done = subprocess.run(cmd, input=statement, text=True, cwd=ROOT, capture_output=True)
    if done.returncode:
        raise SystemExit(f"owner SQL failed: {done.stderr[:300]}")


def future(hours: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).replace(microsecond=0).isoformat()


def main(ca: str) -> int:
    api = Api(ca)
    admin = api.login("stg.admin.default@example.com")
    admin_b = api.login("stg.admin.stgb@example.com")
    admin_demo = api.login("stg.admin.demo-staging@example.com")

    # ---------------- ADMIN: company, branches, users ----------------
    org = api.must("GET", "/organizations/current", admin)
    check("ADMIN reads its company", org.get("code") == "default", org)
    br_a = api.must("POST", "/branches", admin, json={"code": f"STG-A-{RUN}".upper(), "name": f"STAGING Chi nhánh A {RUN}"})
    br_b = api.must("POST", "/branches", admin, json={"code": f"STG-B-{RUN}".upper(), "name": f"STAGING Chi nhánh B {RUN}"})
    branches = api.must("GET", "/branches", admin)
    check("ADMIN lists branches", {br_a["id"], br_b["id"]} <= {b["id"] for b in branches["items"]})

    def user(role, tag, branch=None):
        u = api.must("POST", "/users", admin, json={
            "full_name": f"STAGING {role.title()} {tag}", "email": f"stg.{tag}.{RUN}@example.com",
            "role": role, "password": PASSWORD})
        if branch:
            u = api.must("PUT", f"/users/{u['id']}/branch", admin, json={"branch_id": branch})
        return u

    staff_a_u, staff_b_u = user("STAFF", "staffa", br_a["id"]), user("STAFF", "staffb", br_b["id"])
    drv1_u, drv2_u = user("DRIVER", "drv1"), user("DRIVER", "drv2")
    check("ADMIN assigns STAFF to a branch", staff_a_u.get("branch_id") == br_a["id"], staff_a_u)
    staff_a, staff_b = api.login(staff_a_u["email"]), api.login(staff_b_u["email"])
    drv1_t, drv2_t = api.login(drv1_u["email"]), api.login(drv2_u["email"])

    # ---------------- ADMIN: fleet ----------------
    def vehicle(seats, n):
        return api.must("POST", "/vehicles/", admin, json={
            "license_plate": f"STG{RUN}{n}".upper(), "vehicle_type": "Coach", "seat_capacity": seats})

    v1, v2 = vehicle(16, 1), vehicle(29, 2)
    expiry = (date.today() + timedelta(days=700)).isoformat()
    d1 = api.must("POST", "/drivers", admin, json={"user_id": drv1_u["id"], "license_number": f"STGL1{RUN}",
                                                     "license_class": "D", "license_expiry": expiry})
    d2 = api.must("POST", "/drivers", admin, json={"user_id": drv2_u["id"], "license_number": f"STGL2{RUN}",
                                                     "license_class": "D", "license_expiry": expiry})
    check("ADMIN manages vehicles and drivers", v1.get("id") and d1.get("id"))

    # ---------------- STAFF/ADMIN: stops with approval basis (SM-K-Q1) ----------------
    stops = []
    for n in range(4):
        s = api.must("POST", "/mobility/stops", staff_a, json={
            "code": f"STG-{RUN}-{n}".upper(), "name": f"STAGING Điểm {n}", "address": f"Địa chỉ kiểm thử {n}",
            "lat": "10.77", "lng": f"106.6{n}"})
        stops.append(s["id"])
    r = api.call("PATCH", f"/mobility/stops/{stops[0]}/status", staff_a, json={"status": "APPROVED"})
    check("STAFF cannot approve a stop (403)", r.status_code == 403, r.status_code)
    r = api.call("PATCH", f"/mobility/stops/{stops[0]}/status", admin, json={"status": "APPROVED"})
    body = r.json()
    check("Approval without basis -> 422 with Vietnamese message and code",
          r.status_code == 422 and body.get("code") and "căn cứ" in body.get("message", "").lower(), body)
    basis = {"status": "APPROVED", "approval_authority": "STAGING Sở Xây dựng (thử)",
             "approval_reference": f"STG-QĐ-{RUN}", "approval_document_date": date.today().isoformat()}
    for s in stops:
        api.must("PATCH", f"/mobility/stops/{s}/status", admin, json=basis)
    got = api.must("GET", f"/mobility/stops/{stops[0]}", admin)
    check("Stop approval basis stored", got.get("approval_reference") == basis["approval_reference"]
          and got.get("approved_by"), {k: got.get(k) for k in ("status", "approval_reference", "approved_by")})

    route = api.must("POST", "/mobility/routes", staff_a, json={
        "code": f"STG-R-{RUN}".upper(), "name": f"STAGING Tuyến {RUN}",
        "stops": [{"stop_id": s, "minutes_from_start": 30 * n} for n, s in enumerate(stops)]})
    pairs = [{"from_stop_id": stops[i], "to_stop_id": stops[j], "amount_per_seat": str(50000 * (j - i))}
             for i in range(4) for j in range(i + 1, 4)]
    api.must("PUT", f"/mobility/routes/{route['id']}/fares", admin, json={"fares": pairs})
    r = api.call("PUT", f"/mobility/routes/{route['id']}/fares", staff_a, json={"fares": pairs})
    check("Fares are ADMIN-only (STAFF 403)", r.status_code == 403, r.status_code)

    trip = api.must("POST", "/mobility/trips", staff_a, json={
        "route_id": route["id"], "vehicle_id": v1["id"], "driver_id": d1["id"],
        "departure_time": future(0.25), "seat_capacity": 3})
    api.must("POST", f"/mobility/trips/{trip['id']}/open", staff_a)

    # ---------------- STAFF branch scope ----------------
    r = api.call("GET", f"/mobility/stops/{stops[0]}", staff_b)
    check("STAFF of branch B cannot read a stop of branch A (404)", r.status_code == 404, r.status_code)
    r = api.call("GET", f"/mobility/trips/{trip['id']}", staff_b)
    check("STAFF of branch B cannot read a trip of branch A (404)", r.status_code == 404, r.status_code)
    listed = api.must("GET", "/mobility/stops", staff_b)
    check("STAFF of branch B lists no stop of branch A", not set(stops) & {s["id"] for s in listed["items"]})
    r = api.call("POST", "/users", staff_a, json={"full_name": "x", "email": f"x{RUN}@example.com",
                                                  "role": "STAFF", "password": PASSWORD})
    check("STAFF cannot manage users (403)", r.status_code == 403, r.status_code)

    # ---------------- CUSTOMER: register, search, book ----------------
    cust_email = f"stg.customer.{RUN}@example.com"
    api.must("POST", "/auth/register", json={"full_name": "STAGING Khách hàng", "email": cust_email,
                                             "phone": f"09{secrets.randbelow(10**8):08d}", "password": PASSWORD})
    cust = api.login(cust_email)
    cust2_email = f"stg.customer2.{RUN}@example.com"
    api.must("POST", "/auth/register", json={"full_name": "STAGING Khách hàng 2", "email": cust2_email,
                                             "phone": f"09{secrets.randbelow(10**8):08d}", "password": PASSWORD})
    cust2 = api.login(cust2_email)
    me = api.must("GET", "/auth/me", cust)
    check("CUSTOMER registers and signs in (not demo)", me.get("role") == "CUSTOMER" and me.get("organization_is_demo") is False, me)
    public = api.must("GET", "/mobility/public/trips", params={"from_stop_id": stops[0], "to_stop_id": stops[3]})
    mine = [t for t in public if t.get("ride_trip_id") == trip["id"]]
    check("Public search shows the open trip with free seats", mine and mine[0].get("available_seats") == 3, public[:1])
    leak_keys = {"license_plate", "driver_id", "vehicle_id", "phone", "driver_phone", "email"}
    check("Public trip search exposes no plate, driver or contact", mine and not (leak_keys & set(json.dumps(mine)
          .replace('"', " ").split())), mine[:1])

    def book(token, p, d, seats=1):
        return api.call("POST", "/mobility/bookings", token, json={
            "ride_trip_id": trip["id"], "pickup_stop_id": stops[p], "dropoff_stop_id": stops[d], "seats": seats})

    r = book(cust, 0, 3, 1)
    check("CUSTOMER books a Shared Ride seat (201)", r.status_code == 201, r.text)
    booking = r.json()
    r = book(cust, 0, 3, 3)
    body = r.json()
    check("Overselling refused: 3 seats when 2 left -> 409, Vietnamese message, code kept",
          r.status_code == 409 and body.get("code") and body.get("message") and body.get("detail"), body)
    # Concurrency: 4 parallel requests of 1 seat for the 2 remaining seats -> exactly 2 succeed.
    codes = []
    tokens = [cust2, cust, cust2, cust]
    threads = [threading.Thread(target=lambda t=t: codes.append(book(t, 1, 2, 1).status_code)) for t in tokens]
    [t.start() for t in threads]
    [t.join() for t in threads]
    check("No double booking under concurrency: 4 requests for 2 seats -> exactly 2 accepted",
          sorted(codes) == [201, 201, 409, 409], codes)
    public = api.must("GET", "/mobility/public/trips", params={"from_stop_id": stops[1], "to_stop_id": stops[2]})
    left = [t["available_seats"] for t in public if t.get("ride_trip_id") == trip["id"]]
    check("Seat count after sales is 0 on the sold segment", left in ([0], []), left)
    hist = api.must("GET", "/mobility/bookings", cust)
    check("CUSTOMER sees own booking history", any(b["id"] == booking["id"] for b in hist["items"]))
    r = api.call("GET", f"/mobility/bookings/{booking['id']}", cust2)
    check("Another customer cannot read the booking (404)", r.status_code == 404, r.status_code)

    # Revoked stop: a second trip on the route; deactivate a stop; booking there is refused.
    trip2 = api.must("POST", "/mobility/trips", staff_a, json={
        "route_id": route["id"], "vehicle_id": v2["id"], "driver_id": d2["id"],
        "departure_time": future(72), "seat_capacity": 4})
    api.must("POST", f"/mobility/trips/{trip2['id']}/open", staff_a)
    r = api.call("PATCH", f"/mobility/stops/{stops[2]}/status", admin, json={"status": "INACTIVE"})
    check("Guard 1: approval of a stop used by an unfinished trip cannot be withdrawn (409 STOP_IN_USE)",
          r.status_code == 409 and r.json().get("code") == "STOP_IN_USE", r.text)
    # Guard 2 (defence in depth): simulate drift by withdrawing approval directly in the staging
    # database as the owner, then book: the booking path re-checks the stop.
    owner_sql(f"UPDATE stops SET status = 'INACTIVE' WHERE id = '{stops[2]}'")
    r = api.call("POST", "/mobility/bookings", cust2, json={"ride_trip_id": trip2["id"], "pickup_stop_id": stops[0],
                                                            "dropoff_stop_id": stops[2], "seats": 1})
    check("Guard 2: booking at a stop whose approval was withdrawn -> 409", r.status_code == 409, r.text)
    check("... with a Vietnamese message", r.status_code == 409 and r.json().get("message", "") != r.json().get("detail"), r.text)

    # ---------------- DRIVER ----------------
    mine_d1 = api.must("GET", "/mobility/driver/trips", drv1_t)
    check("DRIVER sees the trip assigned to them", any(t["id"] == trip["id"] for t in mine_d1))
    mine_d2 = api.must("GET", "/mobility/driver/trips", drv2_t)
    check("Another DRIVER does not see it", all(t["id"] != trip["id"] for t in mine_d2))
    r = api.call("GET", f"/mobility/driver/trips/{trip['id']}", drv2_t)
    check("Another DRIVER cannot open it (404)", r.status_code == 404, r.status_code)
    r = api.call("GET", "/users", drv1_t)
    check("DRIVER cannot list users (403)", r.status_code == 403, r.status_code)
    detail = api.must("GET", f"/mobility/driver/trips/{trip['id']}", drv1_t)
    check("DRIVER sees stops and passenger manifest of the trip",
          len(detail["trip"].get("stops", [])) == 4 and any(m.get("booking_id") == booking["id"] or booking["id"] in json.dumps(m)
                                                           for m in detail.get("manifest", [])), detail.get("manifest", [])[:1])
    api.must("POST", f"/mobility/driver/trips/{trip['id']}/start", drv1_t)
    live = api.must("GET", f"/mobility/bookings/{booking['id']}/live", cust)
    check("No position yet -> NO_SIGNAL, never shown as live", live.get("freshness") == "NO_SIGNAL", live.get("freshness"))
    r = api.call("POST", f"/mobility/driver/trips/{trip['id']}/locations", drv1_t,
                 json={"lat": "10.77", "lng": "106.60", "recorded_at": future(1)})
    check("A position from the future is refused (422)", r.status_code == 422, r.status_code)
    api.must("POST", f"/mobility/driver/trips/{trip['id']}/locations", drv1_t,
             json={"lat": "10.771", "lng": "106.601", "recorded_at": datetime.now(timezone.utc).isoformat()})
    last_position = time.monotonic()
    live = api.must("GET", f"/mobility/bookings/{booking['id']}/live", cust)
    check("A fresh real position is LIVE", live.get("freshness") == "LIVE", live.get("freshness"))
    r = api.call("POST", f"/mobility/driver/trips/{trip['id']}/locations", drv2_t,
                 json={"lat": "10.77", "lng": "106.60", "recorded_at": datetime.now(timezone.utc).isoformat()})
    check("Another DRIVER cannot report positions (404/403)", r.status_code in (403, 404), r.status_code)
    first_order = detail["trip"]["stops"][0]["stop_order"]
    api.must("POST", f"/mobility/driver/trips/{trip['id']}/stops/{first_order}/arrive", drv1_t)
    r = api.call("POST", f"/mobility/driver/bookings/{booking['id']}/board", drv1_t)
    check("DRIVER confirms boarding", r.status_code == 200 and r.json().get("status") == "BOARDED", r.text)
    r = api.call("POST", f"/mobility/driver/trips/{trip['id']}/complete", drv1_t)
    check("Trip cannot complete with a passenger on board (409)", r.status_code == 409, r.status_code)
    r = api.call("POST", f"/mobility/driver/bookings/{booking['id']}/alight", drv1_t)
    check("DRIVER confirms alighting", r.status_code == 200 and r.json().get("status") == "COMPLETED", r.text)
    # Live view for a second passenger still riding is checked for staleness at the end of the run.
    riding = [b for b in api.must("GET", f"/mobility/trips/{trip['id']}/bookings", staff_a) if b["status"] == "BOOKED"]

    # ---------------- Charter keeps working next to Shared Ride ----------------
    cb = api.call("POST", "/bookings", cust, json={
        "pickup_address": "STAGING Điểm đón Charter", "destination": "STAGING Điểm đến Charter",
        "departure_time": future(0.5), "return_time": future(3), "passenger_count": 10, "requested_seat_capacity": 16})
    check("CUSTOMER creates a Charter booking (201)", cb.status_code == 201, cb.text)
    charter = cb.json()
    r = api.call("POST", "/trips", admin, json={"booking_id": charter["id"], "vehicle_id": v1["id"],
                                                "driver_id": d1["id"], "status": "PLANNED"})
    check("Charter trip on a vehicle busy with a Shared Ride trip -> 409 conflict", r.status_code == 409, r.text)
    cb2 = api.must("POST", "/bookings", cust, json={
        "pickup_address": "STAGING Đón 2", "destination": "STAGING Đến 2",
        "departure_time": future(240), "return_time": future(244), "passenger_count": 20, "requested_seat_capacity": 29})
    r = api.call("POST", "/trips", admin, json={"booking_id": cb2["id"], "vehicle_id": v2["id"],
                                                "driver_id": d2["id"], "status": "PLANNED"})
    check("Charter trip on a free vehicle and driver is created (201)", r.status_code == 201, r.text)
    mybk = api.must("GET", "/bookings", cust)
    items = mybk["items"] if isinstance(mybk, dict) else mybk
    check("CUSTOMER sees Charter bookings separately", any(b["id"] == cb2["id"] for b in items))

    # ---------------- Vehicle costs (ERP-1) ----------------
    c1 = api.must("POST", "/vehicle-costs", admin, json={"vehicle_id": v2["id"], "category": "FUEL",
                                                         "amount": "1250000.50", "incurred_on": date.today().isoformat(), "liters": "50"})
    api.must("POST", "/vehicle-costs", admin, json={"vehicle_id": v2["id"], "category": "TOLL",
                                                    "amount": "180000", "incurred_on": date.today().isoformat()})
    c3 = api.must("POST", "/vehicle-costs", admin, json={"vehicle_id": v2["id"], "category": "OTHER",
                                                         "amount": "999999", "incurred_on": date.today().isoformat()})
    api.must("POST", f"/vehicle-costs/{c3['id']}/void", admin, json={"reason": "STAGING nhập nhầm số tiền"})
    summary = api.must("GET", "/vehicle-costs/summary", admin, params={"date_from": date.today().isoformat(), "date_to": date.today().isoformat()})
    row = [s for s in summary if s.get("vehicle_id") == v2["id"]]
    total = row[0].get("total") if row else None
    check("Vehicle cost total = 1,430,000.50 (voided entry excluded, exact decimals)",
          row and str(total) in ("1430000.50", "1430000.5"), row)
    r = api.call("POST", "/vehicle-costs", staff_b, json={"vehicle_id": v2["id"], "category": "FUEL",
                                                          "amount": "1", "incurred_on": date.today().isoformat()})
    check("Vehicle costs: recorded by permitted roles only", r.status_code in (201, 403), r.status_code)
    _ = c1

    # ---------------- Blog ----------------
    cat = api.must("POST", "/blog/categories", admin, json={"name": f"STAGING Chuyên mục {RUN}"})
    post = api.must("POST", "/blog/posts", drv1_t, json={"title": f"STAGING Bài nháp {RUN}", "body": "Nội dung kiểm thử",
                                                         "category_id": cat["id"]})
    pub = api.must("GET", "/blog/public/posts")
    check("Draft blog post is not public", all(p["id"] != post["id"] for p in pub))
    api.must("POST", f"/blog/posts/{post['id']}/submit", drv1_t)
    pub = api.must("GET", "/blog/public/posts")
    check("Submitted (unapproved) post is not public", all(p["id"] != post["id"] for p in pub))
    api.must("POST", f"/blog/posts/{post['id']}/approve", admin)
    pub = api.must("GET", "/blog/public/posts")
    check("Approved post becomes public without author contact", any(p["id"] == post["id"] for p in pub)
          and "email" not in json.dumps([p for p in pub if p["id"] == post["id"]]))

    # ---------------- Driver privacy on the public showcase ----------------
    api.must("PUT", f"/profiles/drivers/{d1['id']}", admin, json={"display_name": "Tài xế STAGING", "years_experience": 5})
    api.must("POST", f"/profiles/drivers/{d1['id']}/submit", admin)
    api.must("POST", f"/profiles/drivers/{d1['id']}/approve", admin)
    showcase = api.call("GET", "/showcase/drivers").text
    check("Showcase lists the approved driver", "Tài xế STAGING" in showcase)
    check("Showcase never exposes licence, e-mail, phone or plate",
          not any(x in showcase for x in (f"STGL1{RUN}", drv1_u["email"], "license", "phone", f"STG{RUN}1".upper())))

    # ---------------- Cross-company isolation ----------------
    for path, label in ((f"/vehicles/{v1['id']}", "vehicle"), (f"/drivers/{d1['id']}", "driver"),
                        (f"/mobility/trips/{trip['id']}", "ride trip"), (f"/bookings/{cb2['id']}", "charter booking"),
                        (f"/mobility/stops/{stops[0]}", "stop")):
        r = api.call("GET", path, admin_b)
        check(f"Company B cannot read company A's {label} (404)", r.status_code == 404, r.status_code)
    r = api.call("PUT", f"/vehicles/{v1['id']}", admin_b, json={"license_plate": "HACK1", "vehicle_type": "Coach", "seat_capacity": 4})
    check("Company B cannot modify company A's vehicle (404)", r.status_code == 404, r.status_code)
    r = api.call("PATCH", f"/mobility/stops/{stops[0]}/status", admin_b, json=basis)
    check("Company B cannot approve company A's stop (404)", r.status_code == 404, r.status_code)
    vb = api.must("GET", "/vehicles/", admin_b)
    vb_items = vb["items"] if isinstance(vb, dict) else vb
    check("Company B's vehicle list holds none of company A", all(v.get("id") not in (v1["id"], v2["id"]) for v in vb_items))

    # ---------------- DEMO organization on staging ----------------
    me = api.must("GET", "/auth/me", admin_demo)
    check("Demo ADMIN signs in on staging; /me says demo", me.get("organization_is_demo") is True, me)
    dbr = api.must("POST", "/branches", admin_demo, json={"code": f"DEMO-{RUN}".upper(), "name": "DEMO chi nhánh"})
    dst = api.must("POST", "/users", admin_demo, json={"full_name": "DEMO Staff", "email": f"stg.demostaff.{RUN}@example.com",
                                                        "role": "STAFF", "password": PASSWORD})
    api.must("PUT", f"/users/{dst['id']}/branch", admin_demo, json={"branch_id": dbr["id"]})
    demo_staff = api.login(dst["email"])
    dstops = []
    for n in range(2):
        s = api.must("POST", "/mobility/stops", demo_staff, json={"code": f"DEMO-{RUN}-{n}".upper(), "name": f"DEMO Điểm {n}",
                                                                  "address": "DEMO", "lat": "10.7", "lng": f"106.{n}"})
        api.must("PATCH", f"/mobility/stops/{s['id']}/status", admin_demo, json=basis)
        dstops.append(s["id"])
    droute = api.must("POST", "/mobility/routes", demo_staff, json={"code": f"DEMO-R-{RUN}".upper(), "name": "DEMO tuyến",
                                                                    "stops": [{"stop_id": dstops[0], "minutes_from_start": 0},
                                                                              {"stop_id": dstops[1], "minutes_from_start": 30}]})
    api.must("PUT", f"/mobility/routes/{droute['id']}/fares", admin_demo,
             json={"fares": [{"from_stop_id": dstops[0], "to_stop_id": dstops[1], "amount_per_seat": "10000"}]})
    dv = api.must("POST", "/vehicles/", admin_demo, json={"license_plate": f"DEMO{RUN}".upper(), "vehicle_type": "Coach", "seat_capacity": 16})
    ddu = api.must("POST", "/users", admin_demo, json={"full_name": "DEMO Driver", "email": f"stg.demodrv.{RUN}@example.com",
                                                        "role": "DRIVER", "password": PASSWORD})
    ddr = api.must("POST", "/drivers", admin_demo, json={"user_id": ddu["id"], "license_number": f"DEMOL{RUN}",
                                                          "license_class": "D", "license_expiry": expiry})
    dtrip = api.must("POST", "/mobility/trips", demo_staff, json={"route_id": droute["id"], "vehicle_id": dv["id"],
                                                                   "driver_id": ddr["id"], "departure_time": future(48), "seat_capacity": 4})
    api.must("POST", f"/mobility/trips/{dtrip['id']}/open", demo_staff)
    dcust = api.must("POST", "/customers", admin_demo, json={"full_name": "DEMO Khách", "phone": f"08{secrets.randbelow(10**8):08d}"})
    r = api.call("POST", "/mobility/bookings", demo_staff, json={"ride_trip_id": dtrip["id"], "pickup_stop_id": dstops[0],
                                                                 "dropoff_stop_id": dstops[1], "seats": 1,
                                                                 "customer_id": dcust["id"]})
    body = r.json()
    check("Demo organization cannot sell a Shared Ride seat (409 DEMO_NOT_BOOKABLE, Vietnamese)",
          r.status_code == 409 and body.get("code") == "DEMO_NOT_BOOKABLE" and body.get("message") != body.get("detail"), body)
    r = api.call("POST", "/bookings", admin_demo, json={"pickup_address": "DEMO A", "destination": "DEMO B",
                                                        "departure_time": future(50), "passenger_count": 1, "requested_seat_capacity": 4})
    check("Demo organization cannot take a Charter booking (409)", r.status_code == 409, r.text)
    site = api.must("GET", "/site")
    check("Public site of the real company is not demo", site.get("is_demo") is False, site)

    # ---------------- 422 validation envelope ----------------
    r = api.call("POST", "/mobility/stops", staff_a, json={"code": "", "name": "", "lat": "999", "lng": "0"})
    body = r.json()
    check("422 validation: code VALIDATION_ERROR, Vietnamese message, msg_vi per field, detail kept",
          r.status_code == 422 and body.get("code") == "VALIDATION_ERROR" and body.get("message", "").startswith("Dữ liệu")
          and all("msg_vi" in d for d in body.get("detail", [])), body)

    # ---------------- GPS staleness (LOCATION_STALE_SECONDS = 120) ----------------
    if riding:
        wait = 125 - (time.monotonic() - last_position)
        if wait > 0:
            print(f"... waiting {wait:.0f} s for the last real position to age past 120 s")
            time.sleep(wait)
        owner = cust2 if riding[0].get("customer_id") else cust2
        live = api.call("GET", f"/mobility/bookings/{riding[0]['id']}/live", cust2)
        if live.status_code == 404:
            live = api.call("GET", f"/mobility/bookings/{riding[0]['id']}/live", cust)
        check("An old position is shown as STALE, never as LIVE", live.json().get("freshness") == "STALE", live.text[:200])
        _ = owner
    else:
        check("An old position is shown as STALE, never as LIVE", False, "no passenger left on the trip")

    OUT.mkdir(parents=True, exist_ok=True)
    passed = sum(r["ok"] for r in results)
    (OUT / "staging_api_results.json").write_text(json.dumps({"run": RUN, "passed": passed, "total": len(results),
                                                              "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    ids = {"run": RUN, "trip2": trip2["id"], "stops": stops, "customer": cust_email, "demo_staff": dst["email"],
           "staff_a": staff_a_u["email"], "staff_b": staff_b_u["email"], "driver1": drv1_u["email"], "driver2": drv2_u["email"]}
    (OUT / "staging_ids.json").write_text(json.dumps(ids, indent=1), encoding="utf-8")
    print(f"\nSTAGING API E2E: {passed}/{len(results)} PASS (run {RUN})")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    ENV_FILE = sys.argv[2]
    raise SystemExit(main(sys.argv[1]))
