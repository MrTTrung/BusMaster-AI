"""Populate a DEMO organization on STAGING with illustrative data, through the REST API.

    python -I scripts/seed_staging_demo.py bootstrap --env-file <staging env>
    python -I scripts/seed_staging_demo.py seed   --ca <fullchain.pem> [--dry-run]
    python -I scripts/seed_staging_demo.py report --ca <fullchain.pem>

What it is
  * Every record is created through the public REST API with the account of the
    right role (ADMIN, STAFF of the branch, DRIVER of the trip). RBAC, RLS, validation
    and the demo guards apply exactly as for a person using the site. No SQL.
  * It only writes into a DEMO organization: it stops unless /auth/me says
    organization_is_demo and /organizations/current has the expected code. A
    production deployment refuses demo organizations outright (SM-K-Q3).
  * Idempotent: each record is looked up first (code, e-mail, plate, phone, title);
    an existing record is counted as "skipped" and never modified. Trips are
    created only for a route that has none yet; fares only for a route without fares.
  * --dry-run reads only and prints what would be created.

What it does NOT do (refused by the system or waiting for a decision; reported)
  * Bookings, Charter orders, payments, revenue, reviews: a demo organization cannot
    book (DEMO_NOT_BOOKABLE) and reviews need a completed booking. Not bypassed.
  * Charter prices, cancellation/refund or payment rules (D-06, D-11): not set.
  * GPS positions: none are invented; a running trip shows "no signal".
  * Avatars: the system has no avatar field.
  * Driver branch: only STAFF accounts carry a branch (SM-A2); drivers belong to a
    branch through the trips of its routes.

Transparency
  * Organization "[DEMO] ...", codes DEMO-*, e-mails demo.*@example.com, phone
    numbers 0000xxxxxxx (cannot exist in Viet Nam), document numbers DEMO-*.
  * Stops are approved with an explicit placeholder basis stating it is NOT a legal
    approval (SM-K-Q1 requires a basis; none is invented). Vehicle documents stay
    unverified. Fares are illustrative values, not a pricing policy.
  * The shared password of the demo accounts is written to
    tests/e2e/out/demo_seed_accounts.json (git-ignored), never printed.
"""
from __future__ import annotations

import argparse
import json
import secrets
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACCOUNTS = ROOT / "tests" / "e2e" / "out" / "demo_seed_accounts.json"
ORG_CODE = "demo-busmaster"
ORG_NAME = "Nhà xe BusMaster (minh hoạ)"
HOST = "bus-staging.localhost"
BASE = "https://127.0.0.1:28443"  # Windows does not resolve *.localhost: SNI + Host carry the name
VN = timezone(timedelta(hours=7))  # Viet Nam has no daylight saving time
BASIS = {
    "approval_authority": "[DEMO] Không phải căn cứ pháp lý",
    "approval_reference": "DEMO-MINH-HOA",
    "approval_note": "Dữ liệu minh hoạ trên staging. Điểm dừng này chưa được cơ quan nào phê duyệt.",
}

ADMIN = ("admin", "Trần Thu Hà")
BRANCHES = [("DEMO-HN", "Chi nhánh Hà Nội (DEMO)"), ("DEMO-HCM", "Chi nhánh TP. Hồ Chí Minh (DEMO)"),
            ("DEMO-DN", "Chi nhánh Đà Nẵng (DEMO)")]
STAFF = [("staff.hn", "Lê Hoàng Nam", "DEMO-HN"), ("staff.hcm", "Phạm Ngọc Anh", "DEMO-HCM")]
DRIVERS = [("driver.hung", "Nguyễn Văn Hùng"), ("driver.bao", "Đỗ Quốc Bảo"), ("driver.khang", "Vũ Đình Khang"),
           ("driver.tung", "Bùi Thanh Tùng"), ("driver.duc", "Hoàng Minh Đức")]
CUSTOMER_ACCOUNTS = [("lan", "Ngô Thị Lan"), ("huy", "Đặng Gia Huy"), ("linh", "Phan Thuỳ Linh"),
                     ("ngoc", "Trịnh Bảo Ngọc"), ("khoi", "Lý Minh Khôi"), ("thao", "Mai Phương Thảo"),
                     ("vinh", "Hồ Quang Vinh"), ("trang", "Tạ Thu Trang")]
CUSTOMER_PROFILES = ["Nguyễn Thị Hồng", "Trần Văn Long", "Lê Thị Mai", "Phạm Đức Thịnh", "Võ Thị Hạnh",
                     "Đinh Công Sơn", "Dương Mỹ Duyên", "Lâm Quốc Toàn", "Châu Ngọc Hân", "Kiều Văn Phúc"]
# plate, type, seats, brand, model, year, status, headline, amenities
VEHICLES = [
    ("DEMO-09L01", "Limousine 9 chỗ", 9, "Ford", "Transit Limousine", 2023, "AVAILABLE", "Limousine 9 chỗ êm ái", ["Ghế da", "Wi-Fi", "Nước uống"]),
    ("DEMO-16A01", "Xe 16 chỗ", 16, "Ford", "Transit", 2022, "AVAILABLE", "Xe 16 chỗ cho nhóm nhỏ", ["Điều hoà", "Cổng sạc USB"]),
    ("DEMO-16A02", "Xe 16 chỗ", 16, "Hyundai", "Solati", 2021, "AVAILABLE", "Xe 16 chỗ rộng rãi", ["Điều hoà"]),
    ("DEMO-29B01", "Xe 29 chỗ", 29, "Hyundai", "County", 2022, "AVAILABLE", "Xe 29 chỗ cho đoàn vừa", ["Điều hoà", "Tivi"]),
    ("DEMO-35B01", "Xe 35 chỗ", 35, "Thaco", "Garden", 2020, "AVAILABLE", "Xe 35 chỗ đường dài", ["Điều hoà", "Khoang hành lý lớn"]),
    ("DEMO-45C01", "Xe 45 chỗ", 45, "Thaco", "Universe", 2019, "MAINTENANCE", "Xe 45 chỗ cho đoàn lớn", ["Điều hoà", "Ghế ngả"]),
]
# route code, name, branch, staff key ("" = ADMIN), [(stop code, name, address, lat, lng, minutes)]
ROUTES = [
    ("DEMO-R-HNHP", "Hà Nội – Hải Phòng (DEMO)", "DEMO-HN", "staff.hn", [
        ("DEMO-HN-MD", "Mỹ Đình", "Khu vực Mỹ Đình, Hà Nội (minh hoạ)", "21.0285", "105.7790", 0),
        ("DEMO-HN-LB", "Long Biên", "Khu vực Long Biên, Hà Nội (minh hoạ)", "21.0440", "105.8890", 30),
        ("DEMO-HD-TT", "Hải Dương", "Trung tâm Hải Dương (minh hoạ)", "20.9373", "106.3146", 75),
        ("DEMO-HP-LT", "Lạch Tray (Hải Phòng)", "Khu vực Lạch Tray, Hải Phòng (minh hoạ)", "20.8460", "106.6950", 130)]),
    ("DEMO-R-HNNB", "Hà Nội – Ninh Bình (DEMO)", "DEMO-HN", "staff.hn", [
        ("DEMO-HN-GB", "Giáp Bát", "Khu vực Giáp Bát, Hà Nội (minh hoạ)", "20.9800", "105.8410", 0),
        ("DEMO-HNA-PL", "Phủ Lý", "Trung tâm Phủ Lý, Hà Nam (minh hoạ)", "20.5411", "105.9139", 60),
        ("DEMO-NB-TT", "Ninh Bình", "Trung tâm Ninh Bình (minh hoạ)", "20.2506", "105.9745", 110)]),
    ("DEMO-R-HCMVT", "TP. Hồ Chí Minh – Vũng Tàu (DEMO)", "DEMO-HCM", "staff.hcm", [
        ("DEMO-HCM-Q1", "Quận 1", "Khu vực Quận 1, TP. Hồ Chí Minh (minh hoạ)", "10.7769", "106.7009", 0),
        ("DEMO-HCM-TD", "Thủ Đức", "Khu vực Thủ Đức, TP. Hồ Chí Minh (minh hoạ)", "10.8494", "106.7537", 35),
        ("DEMO-BR-TT", "Bà Rịa", "Trung tâm Bà Rịa (minh hoạ)", "10.4963", "107.1688", 110),
        ("DEMO-VT-BT", "Bãi Trước (Vũng Tàu)", "Khu vực Bãi Trước, Vũng Tàu (minh hoạ)", "10.3460", "107.0730", 140)]),
    ("DEMO-R-DNHA", "Đà Nẵng – Hội An (DEMO)", "DEMO-DN", "", [
        ("DEMO-DN-TT", "Trung tâm Đà Nẵng", "Trung tâm Đà Nẵng (minh hoạ)", "16.0544", "108.2022", 0),
        ("DEMO-DN-NHS", "Ngũ Hành Sơn", "Khu vực Ngũ Hành Sơn, Đà Nẵng (minh hoạ)", "16.0030", "108.2640", 25),
        ("DEMO-QN-HA", "Hội An", "Khu vực Hội An, Quảng Nam (minh hoạ)", "15.8801", "108.3380", 50)]),
]
# route, vehicle plate, driver key, kind ("days" ahead at hh:mm | "now" = a minute from now), end state
TRIPS = [
    ("DEMO-R-HNHP", "DEMO-29B01", "driver.hung", ("days", 1, "07:00"), "OPEN"),
    ("DEMO-R-HNHP", "DEMO-29B01", "driver.hung", ("days", 2, "14:00"), "OPEN"),
    ("DEMO-R-HNHP", "DEMO-29B01", "driver.hung", ("days", 5, "07:00"), "SCHEDULED"),
    ("DEMO-R-HNNB", "DEMO-16A01", "driver.bao", ("days", 1, "08:00"), "OPEN"),
    ("DEMO-R-HNNB", "DEMO-16A01", "driver.bao", ("days", 4, "08:00"), "SCHEDULED"),
    ("DEMO-R-HNNB", "DEMO-16A01", "driver.bao", ("now",), "COMPLETED"),
    ("DEMO-R-HCMVT", "DEMO-35B01", "driver.khang", ("days", 1, "06:30"), "OPEN"),
    ("DEMO-R-HCMVT", "DEMO-35B01", "driver.khang", ("days", 3, "06:30"), "OPEN"),
    ("DEMO-R-HCMVT", "DEMO-35B01", "driver.khang", ("now",), "COMPLETED"),
    ("DEMO-R-DNHA", "DEMO-09L01", "driver.tung", ("days", 2, "09:00"), "SCHEDULED"),
    ("DEMO-R-DNHA", "DEMO-16A02", "driver.duc", ("now",), "IN_PROGRESS"),
]
BLOG_CATEGORIES = ["Kinh nghiệm đi xe", "An toàn hành trình", "Tin vận hành"]
POSTS = [  # author key, category, title, excerpt, body
    ("staff.hn", "Kinh nghiệm đi xe", "[DEMO] Đi chung theo tuyến khác thuê nguyên xe thế nào?",
     "Bài minh hoạ: hai cách đi xe trên nền tảng và khi nào nên chọn cách nào.",
     "Đây là bài viết minh hoạ cho bản DEMO.\n\nThuê nguyên xe (Charter) phù hợp khi cả nhóm đi cùng giờ, cùng lộ trình; "
     "nhà xe xác nhận lịch và giá cho từng yêu cầu.\n\nĐi chung theo tuyến (Shared Ride) phù hợp khi bạn đi một mình hoặc "
     "nhóm nhỏ: chọn điểm đón, điểm trả đã được duyệt và đặt số ghế cần thiết.\n\nTrong bản DEMO, mọi chức năng đặt vé đều bị khoá."),
    ("staff.hcm", "Kinh nghiệm đi xe", "[DEMO] Chuẩn bị hành lý cho chuyến đi ngắn ngày",
     "Bài minh hoạ: danh sách gọn cho chuyến 1–2 ngày.",
     "Đây là bài viết minh hoạ cho bản DEMO.\n\nMang theo giấy tờ tuỳ thân, sạc điện thoại, áo khoác mỏng vì xe có điều hoà, "
     "và một túi nhỏ để đồ dùng cá nhân bên cạnh ghế.\n\nHành lý lớn nên để trong khoang hành lý và ghi tên để dễ nhận lại."),
    ("driver.hung", "An toàn hành trình", "[DEMO] Vì sao nên thắt dây an toàn cả khi đi quãng ngắn",
     "Bài minh hoạ do tài khoản tài xế demo viết.",
     "Đây là bài viết minh hoạ cho bản DEMO.\n\nDây an toàn chỉ phát huy tác dụng khi được thắt trước lúc xe chạy. "
     "Hãy thắt dây ngay khi ngồi vào ghế và giữ trẻ nhỏ ở ghế phù hợp.\n\nNếu cần đứng dậy, hãy chờ xe dừng hẳn."),
    ("driver.khang", "An toàn hành trình", "[DEMO] Lên và xuống xe an toàn tại điểm dừng",
     "Bài minh hoạ: vài thói quen nhỏ giúp mọi người an toàn hơn.",
     "Đây là bài viết minh hoạ cho bản DEMO.\n\nChờ xe ở vị trí điểm dừng, không chạy theo xe. Khi xuống xe, quan sát xe máy "
     "phía sau trước khi bước ra.\n\nTài xế chỉ đón và trả khách tại các điểm dừng đã được duyệt trên hệ thống."),
    ("staff.hn", "Tin vận hành", "[DEMO] Cách đọc trạng thái chuyến trên ứng dụng",
     "Bài minh hoạ: ý nghĩa các trạng thái chuyến và tín hiệu vị trí.",
     "Đây là bài viết minh hoạ cho bản DEMO.\n\nChuyến \"Đang mở bán\" nhận đặt ghế; \"Đang chạy\" là xe đã xuất bến. "
     "Vị trí xe chỉ hiện khi tài xế bật chia sẻ vị trí thật; nếu không có tín hiệu, ứng dụng ghi rõ \"mất tín hiệu\" "
     "thay vì đoán vị trí."),
    ("staff.hcm", "Tin vận hành", "[DEMO] Giới thiệu bản trình diễn BusMaster",
     "Bài minh hoạ: bản DEMO này là gì và không phải là gì.",
     "Đây là bài viết minh hoạ cho bản DEMO.\n\nToàn bộ công ty, xe, tài xế, tuyến và bài viết ở đây là dữ liệu giả lập để "
     "trình diễn giao diện. Không có chuyến xe thật, không nhận đặt vé và không có giao dịch nào được thực hiện."),
]
DOCUMENTS = [  # plate, type, days until expiry
    ("DEMO-29B01", "REGISTRATION", 180), ("DEMO-29B01", "INSURANCE", 12),
    ("DEMO-35B01", "INSPECTION", 25), ("DEMO-16A01", "INSURANCE", 6), ("DEMO-09L01", "REGISTRATION", 300),
]
COSTS = [  # plate, category, amount, days ago, liters
    ("DEMO-29B01", "FUEL", "1850000", 3, "75"), ("DEMO-29B01", "TOLL", "240000", 3, None),
    ("DEMO-35B01", "FUEL", "2100000", 2, "84"), ("DEMO-35B01", "TOLL", "320000", 2, None),
    ("DEMO-16A01", "FUEL", "950000", 1, "40"),
]

stats: dict[str, dict[str, int]] = {}


def tally(kind: str, outcome: str) -> None:
    stats.setdefault(kind, {"created": 0, "skipped": 0, "planned": 0, "refused": 0})[outcome] += 1


def phone(n: int) -> str:
    return f"0000{n:07d}"  # 11 digits starting 0000: valid format, cannot be a real VN number


class Api:
    def __init__(self, ca: str):
        import httpx
        self.c = httpx.Client(base_url=BASE + "/api/v1", verify=ca, headers={"Host": HOST}, timeout=30)

    def call(self, method, path, token=None, **kw):
        h = {"Authorization": f"Bearer {token}"} if token else {}
        return self.c.request(method, path, headers=h, extensions={"sni_hostname": HOST}, **kw)

    def ok(self, method, path, token=None, **kw):
        r = self.call(method, path, token, **kw)
        if r.status_code >= 400:
            raise SystemExit(f"STOP {method} {path}: {r.status_code} {r.text[:300]}")
        return r.json() if r.content else None

    def login(self, email, password):
        r = self.call("POST", "/auth/login", json={"email": email, "password": password})
        return r.json()["access_token"] if r.status_code == 200 else None


def items(page):
    return page["items"] if isinstance(page, dict) and "items" in page else page


def email(key: str) -> str:
    return f"demo.{key}@example.com"


def departure(kind) -> datetime:
    if kind[0] == "now":
        return (datetime.now(timezone.utc) + timedelta(seconds=75)).replace(microsecond=0)
    _, days, hhmm = kind
    day = (datetime.now(VN) + timedelta(days=days)).date()
    h, m = map(int, hhmm.split(":"))
    return datetime(day.year, day.month, day.day, h, m, tzinfo=VN)


def bootstrap(env_file: str) -> int:
    """Owner-only step: the demo organization and its ADMIN, through the existing CLIs."""
    def dcs(*args, stdin=None):
        cmd = ["docker", "compose", "-f", "docker-compose.prod.yml", "-f", "docker-compose.staging.yml",
               "--env-file", env_file, *args]
        return subprocess.run(cmd, cwd=ROOT, input=stdin, text=True, capture_output=True, encoding="utf-8")
    env = dcs("exec", "-T", "backend", "printenv", "DEPLOYMENT_ENVIRONMENT").stdout.strip()
    if env != "staging":
        print(f"STOP: backend DEPLOYMENT_ENVIRONMENT={env!r}, not staging")
        return 1
    ACCOUNTS.parent.mkdir(parents=True, exist_ok=True)
    if ACCOUNTS.exists():
        password = json.loads(ACCOUNTS.read_text(encoding="utf-8"))["password"]
    else:
        password = "Demo-" + secrets.token_urlsafe(18)
        ACCOUNTS.write_text(json.dumps({"organization": ORG_CODE, "password": password,
                                        "admin": email(ADMIN[0])}, indent=1), encoding="utf-8")
    r = dcs("run", "--rm", "-T", "migrate", "python", "-m", "app.cli.create_organization",
            "--code", ORG_CODE, "--name", ORG_NAME, "--demo")
    print("  " + (r.stdout.strip() or r.stderr.strip().splitlines()[-1]))
    r = dcs("run", "--rm", "-T", "backend", "python", "-m", "app.cli.create_user", "--organization", ORG_CODE,
            "--email", email(ADMIN[0]), "--full-name", ADMIN[1], "--role", "ADMIN", "--password-stdin",
            stdin=password + "\n")
    print("  " + (r.stdout.strip() or r.stderr.strip().splitlines()[-1]))
    return 0


def seed(api: Api, dry: bool) -> int:
    creds = json.loads(ACCOUNTS.read_text(encoding="utf-8"))
    pw = creds["password"]
    admin = api.login(email(ADMIN[0]), pw)
    if not admin:
        raise SystemExit("STOP: the demo ADMIN cannot sign in (run bootstrap first)")
    me = api.ok("GET", "/auth/me", admin)
    org = api.ok("GET", "/organizations/current", admin)
    if me.get("organization_is_demo") is not True or org.get("code") != ORG_CODE:
        raise SystemExit(f"STOP: target is not the demo organization {ORG_CODE} (code={org.get('code')}, "
                         f"demo={me.get('organization_is_demo')})")
    print(f"Target: {org['name']} ({org['code']}), demo organization confirmed{' - DRY RUN' if dry else ''}")

    def create(kind, exists, make, label):
        if exists is not None:
            tally(kind, "skipped")
            return exists
        if dry:
            tally(kind, "planned")
            print(f"  would create {kind}: {label}")
            return None
        tally(kind, "created")
        return make()

    # ---- branches
    have = {b["code"]: b for b in items(api.ok("GET", "/branches", admin))}
    branch = {code: create("branches", have.get(code), lambda c=code, n=name: api.ok(
        "POST", "/branches", admin, json={"code": c, "name": n, "address": "Địa chỉ minh hoạ"}), code)
        for code, name in BRANCHES}

    # ---- accounts (STAFF, DRIVER) created by the ADMIN; CUSTOMER by public registration
    def account(key, name, role, n):
        found = [u for u in items(api.ok("GET", "/users", admin, params={"search": email(key)}))
                 if u["email"] == email(key)]
        return create("accounts_" + role.lower(), found[0] if found else None, lambda: api.ok(
            "POST", "/users", admin, json={"full_name": name, "email": email(key), "phone": phone(n),
                                           "role": role, "password": pw}), email(key))

    staff = {}
    for i, (key, name, br) in enumerate(STAFF):
        u = account(key, name, "STAFF", 100 + i)
        if u and not u.get("branch_id") and branch.get(br):
            u = api.ok("PUT", f"/users/{u['id']}/branch", admin, json={"branch_id": branch[br]["id"]})
        staff[key] = u
    drivers_u = {key: account(key, name, "DRIVER", 200 + i) for i, (key, name) in enumerate(DRIVERS)}

    have_drivers = {d["user_id"]: d for d in items(api.ok("GET", "/drivers", admin, params={"limit": 1000}))}
    expiry = (date.today() + timedelta(days=900)).isoformat()
    driver = {}
    for i, (key, _) in enumerate(DRIVERS):
        u = drivers_u[key]
        driver[key] = create("drivers", have_drivers.get(u["id"]) if u else None, lambda u=u, i=i: api.ok(
            "POST", "/drivers", admin, json={"user_id": u["id"], "license_number": f"DEMO-GPLX-{i + 1:03d}",
                                             "license_class": "D", "license_expiry": expiry}), key)

    for i, (key, name) in enumerate(CUSTOMER_ACCOUNTS):
        found = [u for u in items(api.ok("GET", "/users", admin, params={"search": email("kh." + key), "role": "CUSTOMER"}))
                 if u["email"] == email("kh." + key)]

        def register(key=key, name=name, i=i):
            r = api.call("POST", "/auth/register", json={"full_name": name, "email": email("kh." + key),
                                                          "phone": phone(300 + i), "password": pw})
            if r.status_code == 429:
                stats["accounts_customer"]["created"] -= 1
                tally("accounts_customer", "refused")
                print("  registration rate limit reached (10 per IP per hour): run seed again later")
                return None
            if r.status_code != 201:
                raise SystemExit(f"STOP register: {r.status_code} {r.text[:200]}")
            return r.json()
        create("accounts_customer", found[0] if found else None, register, email("kh." + key))

    for i, name in enumerate(CUSTOMER_PROFILES):
        p = phone(400 + i)
        found = [c for c in items(api.ok("GET", "/customers", admin, params={"search": p})) if c.get("phone") == p]
        create("customer_profiles", found[0] if found else None, lambda name=name, p=p: api.ok(
            "POST", "/customers", admin, json={"full_name": name, "phone": p,
                                               "notes": "[DEMO] Khách minh hoạ, không phải người thật"}), name)

    # ---- fleet
    have_v = {v["license_plate"]: v for v in items(api.ok("GET", "/vehicles/", admin, params={"search": "DEMO-", "limit": 1000}))}
    vehicle = {}
    for plate, vtype, seats, brand, model, year, status, *_ in VEHICLES:
        vehicle[plate] = create("vehicles", have_v.get(plate), lambda p=plate, t=vtype, s=seats, b=brand, m=model, y=year, st=status: api.ok(
            "POST", "/vehicles/", admin, json={"license_plate": p, "vehicle_type": t, "seat_capacity": s, "brand": b,
                                               "model": m, "manufacture_year": y, "status": st}), plate)

    for plate, dtype, days in DOCUMENTS:
        v = vehicle.get(plate)
        docs = api.ok("GET", "/vehicle-documents", admin, params={"vehicle_id": v["id"]}) if v else []
        found = next((d for d in docs if d["doc_type"] == dtype), None)
        create("vehicle_documents", found, lambda v=v, t=dtype, d=days: api.ok("POST", "/vehicle-documents", admin, json={
            "vehicle_id": v["id"], "doc_type": t, "title": f"[DEMO] {t} minh hoạ",
            "document_number": f"DEMO-{t[:4]}-{v['license_plate'][-3:]}", "issuer": "[DEMO] Không phải cơ quan cấp",
            "issued_on": (date.today() - timedelta(days=365 - d)).isoformat(),
            "expires_on": (date.today() + timedelta(days=d)).isoformat(),
            "note": "Bản ghi minh hoạ, không có giấy tờ thật; chưa xác minh."}), f"{plate} {dtype}")

    def profile(kind, subject_id, body, actor):
        r = api.call("GET", f"/profiles/{kind}/{subject_id}", admin)
        if r.status_code == 200:
            tally("public_profiles", "skipped")
            return
        if dry:
            tally("public_profiles", "planned")
            print(f"  would create {kind} profile")
            return
        api.ok("PUT", f"/profiles/{kind}/{subject_id}", actor, json=body)
        api.ok("POST", f"/profiles/{kind}/{subject_id}/submit", actor)
        api.ok("POST", f"/profiles/{kind}/{subject_id}/approve", admin)
        tally("public_profiles", "created")

    for plate, vtype, seats, brand, model, year, status, headline, amenities in VEHICLES:
        if vehicle.get(plate) and status == "AVAILABLE":
            profile("vehicles", vehicle[plate]["id"], {"headline": headline, "amenities": amenities,
                    "description": f"[DEMO] {vtype} {brand} {model} đời {year}. Mô tả minh hoạ."}, admin)
    for i, (key, name) in enumerate(DRIVERS):
        if driver.get(key):
            profile("drivers", driver[key]["id"], {"display_name": f"Anh {name.split()[-1]}",
                    "years_experience": 5 + 2 * i, "languages": ["Tiếng Việt"],
                    "bio": "[DEMO] Hồ sơ minh hoạ của một tài xế giả lập."}, admin)

    # ---- stops (STAFF of the branch, or ADMIN for a branch without staff), approved with a placeholder basis
    have_s = {s["code"]: s for s in items(api.ok("GET", "/mobility/stops", admin, params={"limit": 200}))}
    stop = {}
    staff_tok = {k: api.login(email(k), pw) for k in staff if staff[k]} if not dry else {}
    for rcode, _, br, skey, stops_ in ROUTES:
        actor = staff_tok.get(skey) or admin
        for code, name, addr, lat, lng, _ in stops_:
            body = {"code": code, "name": name, "address": addr, "lat": lat, "lng": lng}
            if actor is admin and branch.get(br):
                body["branch_id"] = branch[br]["id"]
            s = create("stops", have_s.get(code), lambda b=body, a=actor: api.ok("POST", "/mobility/stops", a, json=b), code)
            if s and s["status"] == "PENDING_APPROVAL" and not dry:
                s = api.ok("PATCH", f"/mobility/stops/{s['id']}/status", admin, json={"status": "APPROVED", **BASIS})
                tally("stop_approvals", "created")
            stop[code] = s

    have_r = {r["code"]: r for r in items(api.ok("GET", "/mobility/routes", admin, params={"limit": 200}))}
    route = {}
    for rcode, rname, br, skey, stops_ in ROUTES:
        actor = staff_tok.get(skey) or admin
        body = {"code": rcode, "name": rname, "stops": [{"stop_id": stop[c]["id"], "minutes_from_start": m}
                                                         for c, *_rest, m in stops_ if stop.get(c)]}
        if actor is admin and branch.get(br):
            body["branch_id"] = branch[br]["id"]
        route[rcode] = r = create("routes", have_r.get(rcode), lambda b=body, a=actor: api.ok(
            "POST", "/mobility/routes", a, json=b), rcode)
        if r and not dry:
            if api.ok("GET", f"/mobility/routes/{r['id']}/fares", admin):
                tally("fares", "skipped")
            else:  # illustrative values only (no pricing formula exists, SM-Q1/D-06)
                ids = [(stop[c]["id"], m) for c, *_rest, m in stops_]
                pairs = [{"from_stop_id": a, "to_stop_id": b, "amount_per_seat": str(max(20, round((mb - ma) / 5) * 5) * 1000)}
                         for i, (a, ma) in enumerate(ids) for (b, mb) in ids[i + 1:]]
                api.ok("PUT", f"/mobility/routes/{r['id']}/fares", admin, json={"fares": pairs})
                tally("fares", "created")

    # ---- Shared Ride trips: only for a route that has none yet
    trips_done, to_start = [], []
    routes_with_trips = set()
    for rcode, r in route.items():
        if r and items(api.ok("GET", "/mobility/trips", admin, params={"route_id": r["id"], "limit": 1})):
            routes_with_trips.add(rcode)
    drv_tok = {}
    for rcode, plate, dkey, kind, state in TRIPS:
        if rcode in routes_with_trips:
            tally("ride_trips", "skipped")
            continue
        if dry or not route.get(rcode):
            tally("ride_trips", "planned")
            print(f"  would create trip {rcode} {plate} -> {state}")
            continue
        r, v = route[rcode], vehicle[plate]
        actor = staff_tok.get(next(s for rc, _, _, s, _ in ROUTES if rc == rcode)) or admin
        t = api.ok("POST", "/mobility/trips", actor, json={
            "route_id": r["id"], "vehicle_id": v["id"], "driver_id": driver[dkey]["id"],
            "departure_time": departure(kind).isoformat(), "seat_capacity": v["seat_capacity"]})
        tally("ride_trips", "created")
        if state in ("OPEN",):
            api.ok("POST", f"/mobility/trips/{t['id']}/open", actor)
        if state in ("IN_PROGRESS", "COMPLETED"):
            api.ok("POST", f"/mobility/trips/{t['id']}/open", actor)
            to_start.append((t, dkey, state, departure(kind)))
        trips_done.append(state)
    if to_start:  # a trip is started only once its departure time has passed
        wait = max(0, (max(d for *_, d in to_start) - datetime.now(timezone.utc)).total_seconds() + 5)
        print(f"  waiting {wait:.0f} s for {len(to_start)} departures before the drivers start them")
        time.sleep(wait)
        for t, dkey, state, _ in to_start:
            tok = drv_tok.setdefault(dkey, api.login(email(dkey), pw))
            api.ok("POST", f"/mobility/driver/trips/{t['id']}/start", tok)
            if state == "COMPLETED":
                api.ok("POST", f"/mobility/driver/trips/{t['id']}/complete", tok)

    # ---- maintenance record for the vehicle in MAINTENANCE, vehicle costs
    v45 = vehicle.get("DEMO-45C01")
    if v45:
        recs = items(api.ok("GET", f"/vehicles/{v45['id']}/maintenance", admin))
        create("maintenance", recs[0] if recs else None, lambda: api.ok("POST", f"/vehicles/{v45['id']}/maintenance", admin, json={
            "maintenance_type": "Bảo dưỡng định kỳ", "start_date": date.today().isoformat(),
            "end_date": (date.today() + timedelta(days=3)).isoformat(),
            "description": "[DEMO] Lịch bảo dưỡng minh hoạ."}), "DEMO-45C01")
    for plate, cat, amount, ago, liters in COSTS:
        v = vehicle.get(plate)
        existing = items(api.ok("GET", "/vehicle-costs", admin, params={"vehicle_id": v["id"], "category": cat})) if v else []
        body = {"vehicle_id": v["id"] if v else None, "category": cat, "amount": amount,
                "incurred_on": (date.today() - timedelta(days=ago)).isoformat(), "note": "[DEMO] Số liệu minh hoạ"}
        if liters:
            body["liters"] = liters
        create("vehicle_costs", existing[0] if existing else None, lambda b=body: api.ok("POST", "/vehicle-costs", admin, json=b),
               f"{plate} {cat}")

    # ---- BusMaster Journal: categories, posts written by STAFF/DRIVER, reviewed by the ADMIN
    have_c = {c["name"]: c for c in api.ok("GET", "/blog/categories", admin)}
    cat = {n: create("blog_categories", have_c.get(n), lambda n=n: api.ok("POST", "/blog/categories", admin, json={"name": n}), n)
           for n in BLOG_CATEGORIES}
    have_p = {p["content"]["title"]: p for p in items(api.ok("GET", "/blog/posts", admin))}
    for akey, cname, title, excerpt, body in POSTS:
        def write(akey=akey, cname=cname, title=title, excerpt=excerpt, body=body):
            tok = staff_tok.get(akey) or drv_tok.setdefault(akey, api.login(email(akey), pw))
            p = api.ok("POST", "/blog/posts", tok, json={"title": title, "excerpt": excerpt, "body": body,
                                                         "category_id": cat[cname]["id"] if cat.get(cname) else None})
            api.ok("POST", f"/blog/posts/{p['id']}/submit", tok)
            return api.ok("POST", f"/blog/posts/{p['id']}/approve", admin)
        create("blog_posts", have_p.get(title), write, title)

    # ---- the demo guard stays in place: prove it, do not bypass it
    open_trip = None
    if not dry and route.get("DEMO-R-HNHP"):
        open_trip = next((t for t in items(api.ok("GET", "/mobility/trips", admin, params={"status": "OPEN", "route_id": route["DEMO-R-HNHP"]["id"], "limit": 5}))), None)
    if open_trip and staff_tok.get("staff.hn"):
        prof = next(iter(items(api.ok("GET", "/customers", admin, params={"search": phone(400)}))), None)
        ts = open_trip["stops"]
        r = api.call("POST", "/mobility/bookings", staff_tok["staff.hn"], json={
            "ride_trip_id": open_trip["id"], "pickup_stop_id": ts[0]["stop_id"], "dropoff_stop_id": ts[-1]["stop_id"],
            "seats": 1, "customer_id": prof["id"] if prof else None})
        print(f"  booking attempt in the demo organization -> {r.status_code} {r.json().get('code')} (expected 409 DEMO_NOT_BOOKABLE)")
        tally("bookings", "refused")

    print("\nSummary (created / skipped / planned / refused):")
    for kind, s in stats.items():
        print(f"  {kind:20} {s['created']:3} / {s['skipped']:3} / {s['planned']:3} / {s['refused']:3}")
    return 0


def report(api: Api) -> int:
    pw = json.loads(ACCOUNTS.read_text(encoding="utf-8"))["password"]
    admin = api.login(email(ADMIN[0]), pw)
    me = api.ok("GET", "/auth/me", admin)
    org = api.ok("GET", "/organizations/current", admin)
    if me.get("organization_is_demo") is not True or org.get("code") != ORG_CODE:
        raise SystemExit("STOP: not the demo organization")
    count = lambda path, **p: api.ok("GET", path, admin, params={"limit": 1, **p}).get("total")  # noqa: E731
    trips = items(api.ok("GET", "/mobility/trips", admin, params={"limit": 200}))
    by_status = {}
    for t in trips:
        by_status[t["status"]] = by_status.get(t["status"], 0) + 1
    out = {
        "organization": f"{org['name']} ({org['code']})",
        "accounts": {r: count("/users", role=r) for r in ("ADMIN", "STAFF", "DRIVER", "CUSTOMER")},
        "branches": len(items(api.ok("GET", "/branches", admin))),
        "vehicles": count("/vehicles/"), "drivers": count("/drivers"), "customers": count("/customers"),
        "vehicle_documents": len(api.ok("GET", "/vehicle-documents", admin)),
        "stops": count("/mobility/stops"), "routes": count("/mobility/routes"),
        "ride_trips": by_status, "charter_bookings": count("/bookings"), "charter_trips": count("/trips"),
        "ride_bookings": count("/mobility/bookings"),
        "blog_posts_published": len(api.ok("GET", "/blog/public/posts")) if api.ok("GET", "/site").get("is_demo") else "public site is another company",
        "vehicle_costs": count("/vehicle-costs"),
    }
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


def main() -> int:
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Seed the staging DEMO organization through the REST API")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("bootstrap")
    b.add_argument("--env-file", required=True)
    for name in ("seed", "report"):
        s = sub.add_parser(name)
        s.add_argument("--ca", required=True, help="staging certificate (fullchain.pem)")
        if name == "seed":
            s.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    if a.cmd == "bootstrap":
        return bootstrap(a.env_file)
    api = Api(a.ca)
    return seed(api, a.dry_run) if a.cmd == "seed" else report(api)


if __name__ == "__main__":
    raise SystemExit(main())
