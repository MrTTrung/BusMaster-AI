"""Social Mobility DEMO data (docs/enterprise/SOCIAL_DEMO.md).

    python -m app.cli.seed_social_demo seed   --confirm-database NAME --credentials-file FILE [--dry-run] [--report]
    python -m app.cli.seed_social_demo report --confirm-database NAME
    python -m app.cli.seed_social_demo reset  --confirm-database NAME [--dry-run]

Run with the owner/migration role (it creates organizations). Safety:
- refuses unless DEPLOYMENT_ENVIRONMENT is set explicitly to local or staging
  and --confirm-database names the database actually connected to;
- writes and deletes only inside the organizations of demo_dataset.OPERATORS,
  each checked to be is_demo, in a session bound to that organization;
- idempotent: every row has a fixed id; an existing row is left unchanged;
- reset deletes the content of those organizations and keeps the organizations.

Rows are written with the ORM because the API rightly refuses what an
illustration needs (trips in the past; any booking in a demo organization,
409 DEMO_NOT_BOOKABLE). That refusal is not changed. No payment, invoice,
refund or GPS position is ever written.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import uuid
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Optional

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.core.tenancy import clear_organization, organization_id_for_code, set_organization
from app.db.base import Base
from app.db.session import SessionLocal
from app.models.blog import BlogBookmark, BlogCategory, BlogPost
from app.models.customer import Customer
from app.models.driver import Driver
from app.models.mobility import (
    RideBooking, RideSeatSegment, RideTrip, RideTripStop, Route, RouteFare, RouteStop, Stop,
)
from app.models.organization import Branch, Organization
from app.models.profile import DriverProfile, VehicleProfile
from app.models.review import Review
from app.models.social import Comment, CommentReport, Notification, OperatorFollow, TripLike, TripSave
from app.models.user import User
from app.models.vehicle import Vehicle
from app.services.social.demo_dataset import BASIS, OFFENSIVE, OPERATORS, Operator, email, people

NAMESPACE = uuid.UUID("6f0d1c1e-5b0e-4c57-9d6e-0d3a0de30001")
VN = timezone(timedelta(hours=7))
# (key, status, day offset, hour, minute). RUNNING starts shortly before now. Trip i uses driver i % 3 and
# vehicle i % n, so trips sharing a driver or vehicle are at least half a day apart.
TRIPS = (
    ("running", "IN_PROGRESS", 0, 0, 0), ("open1", "OPEN", 1, 6, 30), ("open2", "OPEN", 1, 14, 0),
    ("plan1", "SCHEDULED", 2, 7, 0), ("plan2", "SCHEDULED", 3, 15, 30), ("done1", "COMPLETED", -1, 8, 0),
    ("done2", "COMPLETED", -2, 13, 30), ("cancelled", "CANCELLED", 2, 17, 0),
)


class SeedRefused(RuntimeError):
    pass


def check_target(db: Session, confirm: str) -> None:
    if settings.DEPLOYMENT_ENVIRONMENT not in ("local", "staging"):
        raise SeedRefused("DEPLOYMENT_ENVIRONMENT phải được đặt rõ là 'local' hoặc 'staging'. Không chạy trên production.")
    if not settings.demo_allowed:
        raise SeedRefused("Môi trường này không cho phép tổ chức demo.")
    actual = db.execute(text("SELECT current_database()")).scalar()
    if confirm != actual:
        raise SeedRefused(f"--confirm-database là '{confirm}' nhưng đang nối tới '{actual}'.")


def _bind(db: Session, op: Operator) -> Optional[Organization]:
    """Bind the session to the operator's organization, refusing anything that is not a demo one."""
    clear_organization(db)
    organization_id = organization_id_for_code(db, op.slug)
    if organization_id is None:
        return None
    set_organization(db, organization_id)
    org = db.get(Organization, organization_id)
    if org is None or not org.is_demo or org.code != op.slug or not op.slug.startswith("demo-"):
        raise SeedRefused(f"Tổ chức {op.slug} không phải tổ chức demo. Dừng, không ghi gì.")
    return org


class Seeder:
    def __init__(self, db: Session, op: Operator, index: int, password_hash: str, now: datetime):
        self.db, self.op, self.k, self.hash, self.now = db, op, index, password_hash, now
        self.created: Counter = Counter()
        self.skipped: Counter = Counter()

    def id(self, *key) -> uuid.UUID:
        return uuid.uuid5(NAMESPACE, ":".join([self.op.slug, *map(str, key)]))

    def put(self, model, key, **values):
        """Insert the row unless it exists; `key` is the primary key (fixed id or tuple of ids)."""
        row = self.db.get(model, key)
        if row is not None:
            self.skipped[model.__tablename__] += 1
            return row
        if "id" in model.__table__.columns:
            values["id"] = key
        row = model(**values)
        self.db.add(row)
        self.db.flush()  # one at a time: parents exist before children, whatever the mapper order
        self.created[model.__tablename__] += 1
        return row

    def at(self, days: int, hour: int, minute: int = 0) -> datetime:
        day = self.now.astimezone(VN).date() + timedelta(days=days)
        return datetime.combine(day, time(hour, minute), VN) + timedelta(minutes=10 * self.k)

    # ---- company -------------------------------------------------------------------
    def run(self) -> None:
        self.accounts()
        self.fleet()
        self.network()
        self.trips()
        self.social()
        self.journal()
        self.notifications()

    def accounts(self) -> None:
        code, name = self.op.branch
        self.branch = self.put(Branch, self.id("branch"), code=code, name=name, address="Địa chỉ minh họa")
        self.users, self.customers, self.drivers = {}, [], []
        for n, (p, role) in enumerate(people(self.op)):
            joined = self.now - timedelta(days=40 + 23 * n + 7 * self.k)
            address = email(self.op, p)
            # 0000 + 7 digits is not a Vietnamese number; 90xxxxx keeps clear of seed_staging_demo.py.
            phone = f"000090{self.k:02d}{n:03d}"
            u = self.users[p.key] = self.put(
                User, self.id("user", p.key), full_name=p.name, email=address, phone=phone, password_hash=self.hash,
                role=role, is_active=p.active, branch_id=self.branch.id if role == "STAFF" else None, created_at=joined)
            if role == "CUSTOMER":
                c = self.put(Customer, self.id("customer", p.key), user_id=u.id, full_name=p.name, phone=phone,
                             email=address, notes="[DEMO] Khách minh họa, không phải người thật", created_at=joined)
                if p.active:
                    self.customers.append((u, c))
            if role == "DRIVER":
                i = len(self.drivers)
                d = self.put(Driver, self.id("driver", p.key), user_id=u.id, license_number=f"DEMO-GPLX-{self.k}{i}",
                             license_class="E", license_expiry=date(self.now.year + 3, 1, 1), status="ACTIVE")
                self.drivers.append(d)
                profile = {"display_name": p.name, "bio": f"[DEMO] {p.bio} Khu vực: {p.area}.",
                           "years_experience": 4 + (3 * i + 5 * self.k) % 15, "languages": ["Tiếng Việt"]}
                self.put(DriverProfile, self.id("driver-profile", p.key), driver_id=d.id, status="APPROVED",
                         published=profile, published_at=joined, reviewed_by=self.users["admin"].id, reviewed_at=joined,
                         **profile)
        self.admin, self.staff = self.users["admin"], self.users["nhanvien"]

    def fleet(self) -> None:
        self.vehicles = []
        for i, (kind, seats, headline, amenities) in enumerate(self.op.vehicles, 1):
            v = self.put(Vehicle, self.id("vehicle", i), license_plate=f"DEMO-{self.op.branch[0][5:]}-{seats:02d}-{i}",
                         vehicle_type=kind, seat_capacity=seats, manufacture_year=2019 + (i + self.k) % 6, status="AVAILABLE")
            self.vehicles.append(v)
            profile = {"headline": headline, "amenities": amenities,
                       "description": f"[DEMO] {kind} của {self.op.name}. Mô tả và hình vẽ chỉ để minh họa."}
            self.put(VehicleProfile, self.id("vehicle-profile", i), vehicle_id=v.id, status="APPROVED", published=profile,
                     published_at=self.now, reviewed_by=self.admin.id, reviewed_at=self.now, **profile)

    def network(self) -> None:
        self.stop_names, self.routes = {}, []
        for r in self.op.routes:
            for code, name, address, _ in r.stops:
                self.put(Stop, self.id("stop", code), branch_id=self.branch.id, code=code, name=name, address=address,
                         status="APPROVED", approved_by=self.admin.id, approved_at=self.now, **BASIS)
                self.stop_names[code] = name
            route = self.put(Route, self.id("route", r.code), branch_id=self.branch.id, code=r.code, name=r.name)
            last = len(r.stops) - 1
            for i, (code, _, _, minutes) in enumerate(r.stops):
                self.put(RouteStop, self.id("route-stop", r.code, i), route_id=route.id, stop_id=self.id("stop", code),
                         stop_order=i, minutes_from_start=minutes, allow_pickup=i < last, allow_dropoff=i > 0)
            for i, a in enumerate(r.stops):
                for b in r.stops[i + 1:]:  # illustrative amounts, not a pricing policy (D-06 stays open)
                    self.put(RouteFare, self.id("fare", r.code, a[0], b[0]), route_id=route.id,
                             from_stop_id=self.id("stop", a[0]), to_stop_id=self.id("stop", b[0]),
                             amount_per_seat=self.fare(a, b))
            self.routes.append((r, route))

    @staticmethod
    def fare(a, b) -> Decimal:
        return Decimal(max(20, round((b[3] - a[3]) / 5) * 5) * 1000)

    # ---- trips and bookings -------------------------------------------------------------
    def trips(self) -> None:
        self.trip_rows = {}
        for i, (key, status, days, hour, minute) in enumerate(TRIPS):
            r, route = self.routes[i % 2 if key != "running" else 0]
            vehicle, driver = self.vehicles[i % len(self.vehicles)], self.drivers[i % len(self.drivers)]
            leg = r.stops[1][3]
            # running: between the second and the third stop right now
            departure = (self.now - timedelta(minutes=leg + 8 + self.k)).replace(second=0, microsecond=0) \
                if key == "running" else self.at(days, hour, minute)
            tid = self.id("trip", key)
            exists = self.db.get(RideTrip, tid) is not None
            finished = status == "COMPLETED"
            late = timedelta(minutes=(self.k + i) % 5)
            arrival = departure + timedelta(minutes=r.stops[-1][3])
            trip = self.put(
                RideTrip, tid, branch_id=self.branch.id, route_id=route.id, vehicle_id=vehicle.id, driver_id=driver.id,
                departure_time=departure, arrival_time=arrival, seat_capacity=vehicle.seat_capacity, status=status,
                actual_start=departure + late if status in ("IN_PROGRESS", "COMPLETED") else None,
                actual_end=arrival + late if finished else None,
                cancel_reason="[DEMO] Hủy để minh họa trạng thái" if status == "CANCELLED" else None,
                created_at=min(departure, self.now) - timedelta(days=3))
            self.trip_rows[key] = (trip, r)
            for n, (code, _, _, minutes) in enumerate(r.stops):
                planned = departure + timedelta(minutes=minutes)
                passed = finished or (status == "IN_PROGRESS" and n <= 1)
                left = passed and n < len(r.stops) - 1
                self.put(RideTripStop, self.id("trip-stop", key, n), ride_trip_id=tid, stop_id=self.id("stop", code),
                         stop_order=n, planned_time=planned, allow_pickup=n < len(r.stops) - 1, allow_dropoff=n > 0,
                         arrived_at=planned + late if passed else None,
                         departed_at=planned + late + timedelta(minutes=1) if left else None)
            if not exists:
                self.bookings(key, status, trip, r)

    def bookings(self, key: str, status: str, trip: RideTrip, r) -> None:
        plan = {"SCHEDULED": (), "OPEN": ("BOOKED", "BOOKED", "CANCELLED"), "IN_PROGRESS": ("BOARDED", "BOARDED", "BOOKED"),
                "COMPLETED": ("COMPLETED", "COMPLETED", "COMPLETED", "NO_SHOW"), "CANCELLED": ("CANCELLED",)}[status]
        last, seat = len(r.stops) - 1, 1
        for n, state in enumerate(plan):
            _, customer = self.customers[(n + self.k + len(key)) % len(self.customers)]
            waiting = status == "IN_PROGRESS" and state == "BOOKED"
            up = min(2, last - 1) if waiting else 0
            seats = 2 if n == 0 and trip.seat_capacity > 9 else 1
            fare = self.fare(r.stops[up], r.stops[last])
            booked = trip.created_at + timedelta(hours=5 + 3 * n)
            bid = self.id("booking", key, n)
            self.put(RideBooking, bid, branch_id=trip.branch_id, ride_trip_id=trip.id, customer_id=customer.id,
                     pickup_order=up, dropoff_order=last, seats=seats, fare_per_seat=fare, total_amount=fare * seats,
                     status=state, booked_by=customer.user_id, created_at=booked,
                     cancel_reason="[DEMO] Minh họa vé đã hủy" if state == "CANCELLED" else None,
                     cancelled_by=self.staff.id if state == "CANCELLED" else None,
                     cancelled_at=booked + timedelta(hours=1) if state == "CANCELLED" else None,
                     boarded_at=trip.actual_start if state in ("BOARDED", "COMPLETED") else None,
                     alighted_at=trip.actual_end if state == "COMPLETED" else None)
            if state != "CANCELLED":  # same inventory as a real booking: one row per seat and segment
                for s in range(seat, seat + seats):
                    for segment in range(up, last):
                        self.put(RideSeatSegment, (trip.id, s, segment), ride_trip_id=trip.id, seat_no=s,
                                 segment_order=segment, booking_id=bid)
                seat += seats
            if state == "COMPLETED":
                self.reviews(key, n, bid, customer, trip)

    def reviews(self, key, n, booking_id, customer, trip) -> None:
        texts = ("[DEMO] Xe sạch, đi êm.", "[DEMO] Đúng giờ, sẽ đi tiếp.", None)
        for subject, field in (("VEHICLE", "vehicle_id"), ("DRIVER", "driver_id")):
            rating = 5 - (n + self.k + (subject == "DRIVER")) % 3 // 2 - (1 if (n, self.k % 3) == (2, 1) else 0)
            self.put(Review, self.id("review", key, n, subject), subject_type=subject, ride_booking_id=booking_id,
                     customer_id=customer.id, rating=rating, comment=texts[(n + self.k) % 3], status="VISIBLE",
                     created_at=trip.actual_end + timedelta(hours=2 + n), **{field: getattr(trip, field)})

    # ---- social ---------------------------------------------------------------------
    def social(self) -> None:
        fans = [u for u, _ in self.customers]
        crowd = fans + [self.users[f"taixe{i}"] for i in (1, 2, 3)]
        org = self.branch.organization_id
        for i, u in enumerate(fans[:4 if self.k % 3 else 3]):
            self.put(OperatorFollow, (org, u.id), organization_id=org, user_id=u.id, created_at=self.now - timedelta(days=9 - i))
        keys = [k for k, status, *_ in TRIPS if status != "CANCELLED"]
        for i, key in enumerate(keys):
            trip, _ = self.trip_rows[key]
            for j in range(1 + (3 * i + self.k) % 5):
                u = crowd[(i + j) % len(crowd)]
                self.put(TripLike, (trip.id, u.id), ride_trip_id=trip.id, user_id=u.id,
                         created_at=self.now - timedelta(minutes=17 * (i + 1) + 11 * j))
        for i, key in enumerate(("running", "open1", "open2", "plan1")):
            trip, _ = self.trip_rows[key]
            u = fans[(i + self.k) % len(fans)]
            self.put(TripSave, (trip.id, u.id), ride_trip_id=trip.id, user_id=u.id, created_at=self.now - timedelta(hours=1 + i))

        def say(name, key, author, body, minutes_ago, parent=None, **extra):
            trip, r = self.trip_rows[key]
            stop = r.stops[min(1, len(r.stops) - 1)][1]
            return self.put(Comment, self.id("comment", name), ride_trip_id=trip.id, author_id=author.id, parent_id=parent,
                            body=body.format(stop=stop), created_at=self.now - timedelta(minutes=minutes_ago), **extra)

        for i, (question, answer) in enumerate(self.op.questions):
            key = ("open1", "running", "open2")[i]
            q = say(f"q{i}", key, fans[(i + self.k) % len(fans)], question, 190 - 45 * i - 3 * self.k)
            say(f"a{i}", key, self.staff, answer, 170 - 45 * i - 3 * self.k, parent=q.id)
        say("r0", "done1", fans[(1 + self.k) % len(fans)], self.op.remarks[0], 300 + 9 * self.k)
        say("r1", "running", fans[(3 + self.k) % len(fans)], self.op.remarks[1], 21 + self.k)
        if self.k % 2 == 0:
            say("driver", "running", self.users["taixe1"], "Xe đang chạy đúng lịch, bà con chờ ở điểm đón giúp mình nhé.", 12 + self.k)

        # moderation: one open report per company; every second company also has a hidden comment
        body, spam, note = OFFENSIVE
        bad = say("spam", "plan1", fans[-1], body, 80 + self.k)
        self.put(CommentReport, self.id("report", "open"), comment_id=bad.id, reporter_id=fans[0].id, reason=spam, note=note,
                 status="OPEN", created_at=self.now - timedelta(minutes=60))
        if self.k % 2:
            handled = self.now - timedelta(hours=5)
            gone = say("hidden", "done2", fans[-1], body, 420, status="HIDDEN", moderation_reason="[DEMO] Quảng cáo",
                       moderated_by=self.admin.id, moderated_at=handled)
            self.put(CommentReport, self.id("report", "done"), comment_id=gone.id, reporter_id=fans[1].id, reason=spam,
                     status="ACTIONED", handled_by=self.admin.id, handled_at=handled, created_at=self.now - timedelta(hours=6))

    def journal(self) -> None:
        cats = {}
        self.posts = []
        for i, (category, title, excerpt, body) in enumerate(self.op.posts):
            if category not in cats:
                cats[category] = self.put(BlogCategory, self.id("category", category), name=category)
            content = {"title": title, "excerpt": excerpt, "body": f"{body}\n\n[DEMO] Bài viết minh họa.",
                       "category_id": cats[category].id}
            published = self.now - timedelta(days=2 * i + 1, hours=3 * self.k)
            author = self.users["taixe1"] if category != "Kinh nghiệm đi xe" else self.staff
            p = self.put(BlogPost, self.id("post", i), author_id=author.id, status="PUBLISHED", published_at=published,
                         published={**content, "category_id": str(content["category_id"])}, reviewed_by=self.admin.id,
                         reviewed_at=published, submitted_at=published - timedelta(hours=4), **content)
            self.posts.append(p)
        u = self.customers[self.k % len(self.customers)][0]
        self.put(BlogBookmark, (u.id, self.posts[0].id), user_id=u.id, post_id=self.posts[0].id)

    def notifications(self) -> None:
        opened, r = self.trip_rows["open1"]
        running, rr = self.trip_rows["running"]
        post = self.posts[0]
        for i, (u, _) in enumerate(self.customers):
            rows = [("opened", "trip.opened", f"Chuyến mới: {r.name}", "Nhà xe vừa mở bán chuyến này.", f"/trips/{opened.id}", opened.id),
                    ("started", "trip.started", f"Chuyến {rr.name} đã bắt đầu", "Xe đã khởi hành (hành trình mô phỏng DEMO).",
                     f"/trips/{running.id}", running.id),
                    ("journal", "journal.published", f"Bài viết mới: {post.title}"[:200], None, f"/blog/{post.id}", None)]
            for n, (name, kind, title, body, link, trip_id) in enumerate(rows):
                made = self.now - timedelta(hours=2 + 7 * n)
                self.put(Notification, self.id("notification", name, u.id), user_id=u.id, kind=kind, title=title, body=body,
                         link=link, ride_trip_id=trip_id, created_at=made, read_at=made if n == 2 and i % 2 else None)


# ---- commands -----------------------------------------------------------------------
def seed(password: str, *, dry_run: bool = False, now: Optional[datetime] = None) -> dict:
    """All companies or none per company; a dry run does the same work and rolls it back."""
    now = now or datetime.now(timezone.utc)
    hashed = hash_password(password)
    created, skipped = Counter(), Counter()
    for k, op in enumerate(OPERATORS):
        with SessionLocal() as db:
            if _bind(db, op) is None:
                organization_id = uuid.uuid5(NAMESPACE, op.slug)
                set_organization(db, organization_id)
                db.add(Organization(id=organization_id, code=op.slug, name=f"[DEMO] {op.name}", is_active=True, is_demo=True))
                db.flush()
                created["organizations"] += 1
            else:
                skipped["organizations"] += 1
            s = Seeder(db, op, k, hashed, now)
            s.run()
            created += s.created
            skipped += s.skipped
            db.rollback() if dry_run else db.commit()
    return {"created": dict(created), "skipped": dict(skipped)}


def _tenant_tables():
    """Child tables first."""
    return [t for t in reversed(Base.metadata.sorted_tables) if "organization_id" in t.columns]


def report() -> dict:
    total: Counter = Counter()
    by_status: Counter = Counter()
    present = []
    for op in OPERATORS:
        with SessionLocal() as db:
            org = _bind(db, op)
            if org is None:
                continue
            present.append(org.name)
            for t in _tenant_tables():
                n = db.execute(select(func.count()).select_from(t).where(t.c.organization_id == org.id)).scalar()
                if n:
                    total[t.name] += n
            by_status.update(dict(db.query(RideTrip.status, func.count()).group_by(RideTrip.status).all()))
    return {"organizations": present, "rows": dict(sorted(total.items())), "trips_by_status": dict(by_status)}


def reset(*, dry_run: bool = False) -> dict:
    deleted: Counter = Counter()
    for op in OPERATORS:
        with SessionLocal() as db:
            org = _bind(db, op)
            if org is None:
                continue
            p = {"o": org.id}
            db.execute(text("UPDATE social_comments SET parent_id = NULL WHERE organization_id = :o"), p)
            for t in _tenant_tables():
                n = db.execute(t.delete().where(t.c.organization_id == org.id)).rowcount
                if n:
                    deleted[t.name] += n
            db.rollback() if dry_run else db.commit()
    return {"deleted": dict(deleted)}


def _password(args) -> str:
    if args.password_stdin:
        value = sys.stdin.readline().strip()
        if len(value) < 12:
            raise SeedRefused("Mật khẩu đọc từ stdin phải có ít nhất 12 ký tự.")
        return value
    if not args.credentials_file:
        raise SeedRefused("Cần --credentials-file hoặc --password-stdin.")
    path = Path(args.credentials_file)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["password"]
    value = "Demo-" + secrets.token_urlsafe(18)
    if not args.dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
            json.dump({"password": value, "accounts": [email(op, p) for op in OPERATORS for p, _ in people(op)]}, f, indent=1)
        print(f"Mật khẩu chung của tài khoản demo đã ghi vào {path} (không in ra màn hình).")
    return value


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Dữ liệu DEMO cho Social Mobility (chỉ local/staging)")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("seed", "report", "reset"):
        s = sub.add_parser(name)
        s.add_argument("--confirm-database", required=True, help="tên database đang nối tới")
        if name != "report":
            s.add_argument("--dry-run", action="store_true", help="làm thử rồi hoàn tác, không ghi gì")
        if name == "seed":
            s.add_argument("--credentials-file", help="tệp mật khẩu demo (tạo nếu chưa có), để ngoài Git")
            s.add_argument("--password-stdin", action="store_true")
            s.add_argument("--report", action="store_true", help="in báo cáo số bản ghi sau khi seed")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        with SessionLocal() as db:
            clear_organization(db)
            check_target(db, args.confirm_database)
        if args.command == "seed":
            result = seed(_password(args), dry_run=args.dry_run)
            if args.report:
                result["report"] = report()
        else:
            result = report() if args.command == "report" else reset(dry_run=args.dry_run)
    except SeedRefused as exc:
        print(f"TỪ CHỐI: {exc}", file=sys.stderr)
        return 2
    if getattr(args, "dry_run", False):
        print("DRY RUN: không có gì được ghi.")
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
