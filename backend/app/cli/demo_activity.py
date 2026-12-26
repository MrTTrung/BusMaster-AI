"""Keep the DEMO companies alive without deleting anything (docs/enterprise/SOCIAL_DEMO.md).

    python -m app.cli.demo_activity run    --confirm-database NAME [--dry-run]
    python -m app.cli.demo_activity report --confirm-database NAME
    python -m app.cli.demo_activity loop   --confirm-database NAME     # staging only, DEMO_ACTIVITY_ENABLED=true

One run, per demo company, only ever adds rows or moves a trip forward:
1. advance  - a trip whose time has come goes through its normal life cycle: the
              assigned demo driver starts it, records each stop, boards or marks
              passengers, drops them off, and completes it. These are the same service
              functions as the API, so every rule applies: a trip is completed only from
              IN_PROGRESS, after every stop is recorded, with no passenger left. A refused
              step is reported and the trip stays as it is. A booking of anybody who is not a
              seeded demo customer is left to people, and so is the completion of that trip.
2. create   - days of the coming horizon that have fewer trips than configured get new
              ones (create_trip: approved stops, no vehicle or driver conflict).
3. open     - a trip leaving within 36 hours is opened; a newly opened one gets a few
              demo bookings, likes and a question.

No trip, post or interaction is deleted, no trip or booking is cancelled, and only a trip whose driver is a seeded
fictional account is touched. No GPS position, payment or invoice is written. The clock
of the steps is simulated (planned time plus a small delay); audit rows keep the real
time. Runs as the runtime role: row-level security applies.
"""

from __future__ import annotations

import argparse
import json
import logging
import signal
import sys
import time as clock
import uuid
import zlib
from collections import Counter
from datetime import datetime, time, timedelta, timezone
from typing import Iterator, Optional

from fastapi import HTTPException
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.cli.seed_social_demo import VN, SeedRefused, _bind, check_target
from app.core.config import settings
from app.core.tenancy import clear_organization, current_organization
from app.db.session import SessionLocal, engine
from app.models.customer import Customer
from app.models.driver import Driver
from app.models.mobility import RideBooking, RideSeatSegment, RideTrip, Route, RouteFare
from app.models.review import Review
from app.models.social import Comment, CommentReport, Notification, OperatorFollow, TripLike, TripSave
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.mobility import RideTripCreate
from app.services import audit
from app.services.mobility import bookings, live, trips
from app.services.mobility.common import simulated_clock
from app.services.social.demo_dataset import BUSMASTER, BY_SLUG, OPERATORS, Operator, is_fictional

logger = logging.getLogger("app.demo_activity")
LOCK_KEY = 7_206_512  # one run at a time, whoever starts it
OPEN_AHEAD = timedelta(hours=36)
MAX_ADVANCED = 200  # trips moved per company and run
COMPANIES = (BUSMASTER, *OPERATORS)


def _pick(*key) -> int:
    """A stable pseudo-random number: the same trip always behaves the same way."""
    return zlib.crc32(":".join(map(str, key)).encode())


class Company:
    def __init__(self, db: Session, op: Operator, now: datetime):
        self.db, self.op, self.now = db, op, now
        self.done: Counter = Counter()
        self.blocked: list[str] = []
        fictional = [u for u in db.query(User).order_by(User.created_at, User.id) if is_fictional(u.email)]
        people = [u for u in fictional if u.is_active]
        self.admin = next((u for u in people if u.role == "ADMIN"), None)
        self.staff = next((u for u in people if u.role == "STAFF"), None)
        by_id = {u.id: u for u in people}
        self.drivers = {d.id: by_id[d.user_id] for d in db.query(Driver).filter(Driver.status == "ACTIVE").order_by(Driver.license_number)
                        if d.user_id in by_id}
        customers, known = db.query(Customer).order_by(Customer.id).all(), {u.id for u in fictional}
        self.passenger_ids = {c.id for c in customers if c.user_id in known}
        self.customers = [(c.id, c.user_id) for c in customers if c.user_id in by_id and by_id[c.user_id].role == "CUSTOMER"]

    def _try(self, what: str, step) -> bool:
        try:
            step()
            return True
        except HTTPException as exc:  # a business rule said no: leave the trip as it is
            self.db.rollback()
            self.blocked.append(f"{self.op.slug} {what}: {exc.detail}")
            return False

    # ---- 1. life cycle ----------------------------------------------------------------
    def due(self) -> list[uuid.UUID]:
        rows = (self.db.query(RideTrip.id, RideTrip.driver_id)
                .filter(RideTrip.status.in_(("SCHEDULED", "OPEN", "IN_PROGRESS")), RideTrip.departure_time <= self.now)
                .order_by(RideTrip.departure_time).limit(MAX_ADVANCED).all())
        return [i for i, driver_id in rows if driver_id in self.drivers]

    def advance(self, trip_id: uuid.UUID) -> None:
        db, trip = self.db, trips.load_trip(self.db, trip_id)
        driver, late = self.drivers[trip.driver_id], timedelta(minutes=_pick(trip_id) % 5)
        at = max(trip.departure_time + late, trip.actual_start or trip.departure_time)
        if at > self.now:
            return
        if trip.status != "IN_PROGRESS":
            with simulated_clock(at):
                if not self._try(f"start {trip_id}", lambda: trips.start_trip(db, driver, trip_id)):
                    return
            self.done["started"] += 1
        plan = [(s.stop_order, s.planned_time, s.arrived_at, s.departed_at) for s in trips.load_trip(db, trip_id).stops]
        last = plan[-1][0]
        for order, planned, arrived, departed in plan:
            if arrived is None:
                at = max(at, planned + late)
                if at > self.now:
                    return
                with simulated_clock(at):
                    if not self._try(f"arrive {trip_id}", lambda: live.stop_event(db, driver, trip_id, order, "arrive")):
                        return
                self.done["stops"] += 1
            else:
                at = max(at, arrived)
            self.passengers(trip_id, driver, order, at, left=departed is not None)
            if departed is None and order < last:
                at += timedelta(minutes=1)
                if at > self.now:
                    return
                with simulated_clock(at):
                    if not self._try(f"depart {trip_id}", lambda: live.stop_event(db, driver, trip_id, order, "depart")):
                        return
            elif departed is not None:
                at = max(at, departed)
        # every stop is recorded and the planned arrival has passed; complete_trip still
        # refuses while a passenger is booked or on board
        with simulated_clock(at):
            if self._try(f"complete {trip_id}", lambda: trips.complete_trip(db, driver, trip_id)):
                self.done["completed"] += 1
                self.remember(trip_id, at)

    def passengers(self, trip_id: uuid.UUID, driver: User, order: int, at: datetime, left: bool) -> None:
        """At a stop: drop off who arrives here, then board who waits here (one in twelve does not show up)."""
        rows = (self.db.query(RideBooking.id, RideBooking.status, RideBooking.pickup_order, RideBooking.dropoff_order, RideBooking.customer_id)
                .filter(RideBooking.ride_trip_id == trip_id, RideBooking.status.in_(("BOOKED", "BOARDED"))).all())
        for booking_id, status, pickup, dropoff, customer_id in rows:
            if customer_id not in self.passenger_ids:
                continue
            if status == "BOARDED" and dropoff <= order:
                action = "alight"
            elif status == "BOOKED" and pickup <= order:
                # the vehicle had already left the pickup stop: this passenger was not taken
                action = "no_show" if left or pickup < order or _pick(booking_id) % 12 == 0 else "board"
            else:
                continue
            with simulated_clock(at):
                if self._try(f"{action} {booking_id}", lambda: bookings.driver_transition(self.db, driver, booking_id, action)):
                    self.done[action] += 1

    def remember(self, trip_id: uuid.UUID, at: datetime) -> None:
        """A review and a remark by one passenger who completed the trip."""
        row = (self.db.query(RideBooking).filter(RideBooking.ride_trip_id == trip_id, RideBooking.status == "COMPLETED")
               .order_by(RideBooking.id).first())
        user_id = next((u for c, u in self.customers if row is not None and c == row.customer_id), None)
        if user_id is None:
            return
        trip = trips.load_trip(self.db, trip_id)
        n, said = _pick(trip_id, "review"), min(at + timedelta(minutes=20), self.now)
        for subject, field in (("VEHICLE", "vehicle_id"), ("DRIVER", "driver_id")):
            self.db.add(Review(id=uuid.uuid4(), subject_type=subject, ride_booking_id=row.id, customer_id=row.customer_id, rating=5 - n % 2,
                               comment=("[DEMO] Chuyến đi ổn, đúng lịch.", "[DEMO] Xe sạch, tài xế cẩn thận.", None)[n % 3],
                               status="VISIBLE", created_at=said, **{field: getattr(trip, field)}))
        self._say(trip, user_id, self.op.remarks[n % len(self.op.remarks)], said)
        self.db.commit()
        self.done["reviews"] += 2

    # ---- 2. new trips ---------------------------------------------------------------------
    def missing(self) -> Iterator[tuple[int, int, datetime]]:
        """(day, slot, departure) still to fill. A day counts every trip it has, whatever its status and origin."""
        wanted = settings.DEMO_ACTIVITY_TRIPS_PER_DAY if self.op is BUSMASTER else settings.DEMO_ACTIVITY_PARTNER_TRIPS_PER_DAY
        today = self.now.astimezone(VN).date()
        for d in range(settings.DEMO_ACTIVITY_HORIZON_DAYS + 1):
            midnight = datetime.combine(today + timedelta(days=d), time(0, 0), VN)
            taken = {t for t, in self.db.query(RideTrip.departure_time).filter(
                RideTrip.departure_time >= midnight, RideTrip.departure_time < midnight + timedelta(days=1))}
            free = wanted - len(taken)
            for slot in range(wanted):
                day = midnight.toordinal()
                minutes = 330 + slot * 900 // wanted + 10 * (_pick(self.op.slug, day, slot) % 6)  # 05:30 to about 21:00
                departure = midnight + timedelta(minutes=minutes)
                if free > 0 and departure not in taken and departure > self.now + timedelta(hours=2):
                    free -= 1
                    yield day, slot, departure

    def create(self) -> None:
        routes = [r.id for r in self.db.query(Route).filter(Route.is_active.is_(True)).order_by(Route.code)
                  if len(r.stops) > 1 and all(s.stop.status == "APPROVED" for s in r.stops)]
        vehicles = [v.id for v in self.db.query(Vehicle).filter(Vehicle.is_active.is_(True), Vehicle.status == "AVAILABLE").order_by(Vehicle.license_plate)]
        drivers = list(self.drivers)
        if not (self.admin and routes and vehicles and drivers):
            self.blocked.append(f"{self.op.slug} create: needs a demo ADMIN, an approved route, a vehicle and a driver")
            return
        for day, slot, departure in list(self.missing())[:settings.DEMO_ACTIVITY_MAX_NEW_TRIPS]:
            n, refusal = 7 * day + slot, None
            for attempt in range(8):  # a pair that is busy at that time is refused (trip_guard): take the next one
                data = RideTripCreate(route_id=routes[n % len(routes)], vehicle_id=vehicles[(n + attempt) % len(vehicles)],
                                      driver_id=drivers[(n + attempt) % len(drivers)], departure_time=departure)
                try:
                    trips.create_trip(self.db, self.admin, data)
                    self.done["created"] += 1
                    refusal = None
                    break
                except HTTPException as exc:
                    self.db.rollback()
                    refusal = exc.detail
            if refusal is not None:
                self.blocked.append(f"{self.op.slug} create {departure.isoformat()}: {refusal}")

    # ---- 3. opening and interactions -----------------------------------------------------
    def to_open(self) -> list[uuid.UUID]:
        rows = (self.db.query(RideTrip.id, RideTrip.driver_id).filter(
            RideTrip.status == "SCHEDULED", RideTrip.departure_time > self.now, RideTrip.departure_time <= self.now + OPEN_AHEAD)
            .order_by(RideTrip.departure_time).all())
        return [i for i, driver_id in rows if driver_id in self.drivers]

    def open(self) -> None:
        for trip_id in self.to_open() if self.admin else []:
            if self._try(f"open {trip_id}", lambda: trips.open_trip(self.db, self.admin, trip_id)):
                self.done["opened"] += 1
                self.enliven(trip_id)

    def enliven(self, trip_id: uuid.UUID) -> None:
        """Written once, right after opening. Bookings are rows, as in the seed: the API refuses to book in a
        demo company (409 DEMO_NOT_BOOKABLE) and that stays so."""
        trip, n, size = trips.load_trip(self.db, trip_id), _pick(trip_id, "fans"), len(self.customers)
        if size < 4:
            return
        crowd = [self.customers[(n + i) % size] for i in range(min(size, 7))]
        liked = {u for u, in self.db.query(TripLike.user_id).filter(TripLike.ride_trip_id == trip_id)}
        saved = {u for u, in self.db.query(TripSave.user_id).filter(TripSave.ride_trip_id == trip_id)}
        self.db.add_all(TripLike(ride_trip_id=trip_id, user_id=u) for _, u in crowd[:2 + n % 5] if u not in liked)
        if crowd[-1][1] not in saved:
            self.db.add(TripSave(ride_trip_id=trip_id, user_id=crowd[-1][1]))
        if n % 2 and self.staff:
            question, answer = self.op.questions[n % len(self.op.questions)]
            asked = self._say(trip, crowd[1][1], question, self.now)
            self.db.flush()
            self._say(trip, self.staff.id, answer, self.now + timedelta(seconds=1), parent=asked.id)
        last = trip.stops[-1].stop_order
        fare = (self.db.query(RouteFare.amount_per_seat).filter(
            RouteFare.route_id == trip.route_id, RouteFare.is_active.is_(True),
            RouteFare.from_stop_id == trip.stops[0].stop_id, RouteFare.to_stop_id == trip.stops[-1].stop_id).scalar())
        sold = self.db.query(func.count(RideBooking.id)).filter(RideBooking.ride_trip_id == trip_id).scalar()
        if fare is not None and not sold:
            for seat, (customer_id, user_id) in enumerate(crowd[:min(2 + n % 3, trip.seat_capacity - 1)], 1):
                booking = RideBooking(id=uuid.uuid4(), branch_id=trip.branch_id, ride_trip_id=trip_id, customer_id=customer_id, pickup_order=0,
                                      dropoff_order=last, seats=1, fare_per_seat=fare, total_amount=fare, status="BOOKED", booked_by=user_id)
                self.db.add(booking)
                self.db.flush()
                self.db.add_all(RideSeatSegment(ride_trip_id=trip_id, seat_no=seat, segment_order=k, booking_id=booking.id) for k in range(last))
                self.done["bookings"] += 1
        self.db.commit()

    def _say(self, trip: RideTrip, author_id: uuid.UUID, body: str, at: datetime, parent: Optional[uuid.UUID] = None) -> Comment:
        row = Comment(id=uuid.uuid4(), ride_trip_id=trip.id, author_id=author_id, parent_id=parent,
                      body=body.format(stop=trip.stops[min(1, len(trip.stops) - 1)].stop.name), created_at=at)
        self.db.add(row)
        self.done["comments"] += 1
        return row


def _companies(only: Optional[str]) -> list[Operator]:
    return [BY_SLUG[only]] if only else list(COMPANIES)


def run(*, only: Optional[str] = None, dry_run: bool = False, now: Optional[datetime] = None) -> dict:
    now = now or datetime.now(timezone.utc)
    result: dict = {"companies": {}, "blocked": []}
    with SessionLocal() as guard:  # held for the whole run; released when this connection closes
        clear_organization(guard)
        if not guard.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": LOCK_KEY}).scalar():
            return {**result, "skipped": "another run is in progress"}
        try:
            for op in _companies(only):
                with SessionLocal() as db:
                    if _bind(db, op) is None:
                        continue
                    c = Company(db, op, now)
                    if dry_run:
                        result["companies"][op.slug] = {"to_advance": len(c.due()), "to_open": len(c.to_open()),
                                                        "to_create": min(len(list(c.missing())), settings.DEMO_ACTIVITY_MAX_NEW_TRIPS)}
                        continue
                    for trip_id in c.due():
                        c.advance(trip_id)
                    c.create()
                    c.open()
                    result["companies"][op.slug] = dict(c.done)
                    result["blocked"] += c.blocked
        finally:
            guard.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": LOCK_KEY})
            guard.rollback()
    return result


def report(only: Optional[str] = None) -> dict:
    """What has accumulated so far."""
    out = {}
    for op in _companies(only):
        with SessionLocal() as db:
            if _bind(db, op) is None:
                continue
            count = lambda model: db.query(func.count()).select_from(model).filter(  # noqa: E731
                model.organization_id == current_organization(db)).scalar()
            first, latest = db.query(func.min(RideTrip.departure_time), func.max(RideTrip.departure_time)).one()
            out[op.slug] = {
                "trips": dict(db.query(RideTrip.status, func.count()).group_by(RideTrip.status).all()),
                "first_trip": first and first.astimezone(VN).isoformat(timespec="minutes"),
                "last_trip": latest and latest.astimezone(VN).isoformat(timespec="minutes"),
                **{name: count(model) for name, model in (
                    ("users", User), ("bookings", RideBooking), ("reviews", Review), ("likes", TripLike), ("saves", TripSave),
                    ("comments", Comment), ("follows", OperatorFollow), ("reports", CommentReport), ("notifications", Notification))},
            }
    return out


def loop() -> None:
    if settings.DEPLOYMENT_ENVIRONMENT != "staging":
        raise SeedRefused("Lịch tự động chỉ chạy khi DEPLOYMENT_ENVIRONMENT=staging.")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    if not settings.DEMO_ACTIVITY_ENABLED:
        print("DEMO_ACTIVITY_ENABLED=false: lịch tự động đang tắt, không ghi gì.", flush=True)
    while True:
        try:
            if settings.DEMO_ACTIVITY_ENABLED:
                print(json.dumps(run(), ensure_ascii=False), flush=True)
        except SeedRefused:
            raise
        except Exception as exc:  # the database restarting must not end the schedule
            logger.exception("demo activity run failed: %s", type(exc).__name__)
        clock.sleep(settings.DEMO_ACTIVITY_INTERVAL_SECONDS)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Duy trì hoạt động của các nhà xe DEMO, không xóa lịch sử")
    parser.add_argument("command", choices=("run", "report", "loop"))
    parser.add_argument("--confirm-database", required=True)
    parser.add_argument("--company", choices=sorted(BY_SLUG))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        with SessionLocal() as db:
            clear_organization(db)
            check_target(db, args.confirm_database)
        audit.configure_audit(engine, settings.APP_ENV)  # every step leaves its usual audit row
        if args.command == "loop":
            loop()
        result = report(args.company) if args.command == "report" else run(only=args.company, dry_run=args.dry_run)
    except SeedRefused as exc:
        print(f"TỪ CHỐI: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
