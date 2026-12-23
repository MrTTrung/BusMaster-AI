"""E2E backend: the real app on the *_test database, with a deterministic fake LLM.

No paid AI call is made. Run from backend/ with DATABASE_URL pointing at the
test database. Also provides seed/cleanup for E2E accounts (prefix "E2E").
"""
import json
import re
import sys
import uuid
from datetime import datetime, timedelta
from decimal import Decimal

import e2e_env

# TASK 27 Phase 9: stop before the app is imported unless DATABASE_URL is a verified *_test database.
e2e_env.require_test_database()

from app.main import app  # noqa: E402
from app.services.ai.availability import VN_TZ  # noqa: E402
from app.services.ai.llm import LLMResult, get_llm_client  # noqa: E402

e2e_env.verify_app_engine()

# Random for every seed (e2e_env.new_password); kept only in tests/e2e/out/accounts.json (git-ignored).
PASSWORD = e2e_env.load_accounts().get("password")


class FakeLLM:
    model = "e2e-fake-llm"

    def generate_json(self, system, prompt, schema):
        props = schema["properties"]
        if "cited_metric_keys" in props:
            data = json.loads(prompt.split("Dữ liệu (JSON):\n", 1)[1].split("\nCâu hỏi", 1)[0])
            m = data["metrics"]
            question = prompt.split("\nCâu hỏi", 1)[1].lower()
            if "doanh thu" in question:
                # Simulates a model that invents a figure: the backend must flag it.
                return LLMResult({
                    "answer": "Doanh thu kỳ này đạt 987654321 đồng, tăng 37% so với kỳ trước.",
                    "answerable": True,
                    "cited_metric_keys": ["revenue_total"],
                    "follow_up_questions": [],
                }, self.model, {"promptTokenCount": 800, "candidatesTokenCount": 40, "totalTokenCount": 840})
            return LLMResult({
                "answer": f"Kỳ {m['period']['value']} có {m['total_bookings']['value']} đơn; {m['pending_total']['value']} đơn đang chờ xử lý.",
                "answerable": True,
                "cited_metric_keys": ["total_bookings", "pending_total"],
                "follow_up_questions": ["Ngày nào có nhiều đơn nhất?", "Có bao nhiêu đơn bị hủy?"],
            }, self.model, {"promptTokenCount": 800, "candidatesTokenCount": 60, "totalTokenCount": 860})
        if "vehicle_id" in props:
            offered = json.loads(prompt)
            v, d = offered["xe_hop_le"][0], offered["tai_xe_hop_le"][0]
            return LLMResult({"vehicle_id": v["ma"], "driver_id": d["ma"], "reasoning": "Xe có điểm phù hợp cao nhất, tài xế còn trống."}, self.model)
        text = prompt.split("<user_input>", 1)[1].split("</user_input>", 1)[0].lower()
        now = datetime.now(VN_TZ)
        out = {k: None for k in props}
        out.update(is_booking_request=True, clarification_questions=[])
        if "thái nguyên" in text:
            out["origin"] = "Thái Nguyên"
        if "hà nội" in text:
            out["destination"] = "Hà Nội"
        if "ngày mai" in text:
            out["departure_date"] = (now + timedelta(days=1)).date().isoformat()
        if (m := re.search(r"(\d+)\s*người", text)):
            out["passenger_count"] = int(m.group(1))
        if (m := re.search(r"(\d+)\s*chỗ", text)):
            out["vehicle_capacity"] = int(m.group(1))
        if (m := re.search(r"(\d{1,2})\s*(?:h|giờ)\s*(\d{2})?", text)):
            out["departure_time"] = f"{int(m.group(1)):02d}:{m.group(2) or '00'}"
        if "thời tiết" in text:
            out["is_booking_request"] = False
            out["clarification"] = "Tôi chỉ hỗ trợ đặt xe."
        return LLMResult(out, self.model, {"promptTokenCount": 400, "candidatesTokenCount": 80, "totalTokenCount": 480})


app.dependency_overrides[get_llm_client] = lambda: FakeLLM()


def seed():
    from app.core.security import hash_password
    from app.db.session import SessionLocal
    from app.models.booking import Booking
    from app.models.customer import Customer
    from app.models.driver import Driver
    from app.models.user import User
    from app.models.vehicle import Vehicle

    global PASSWORD
    PASSWORD = e2e_env.new_password()
    db = SessionLocal()
    pw = hash_password(PASSWORD)
    tag = uuid.uuid4().hex[:6]
    admin = User(full_name="E2E Admin", email=f"e2e.admin.{tag}@example.com", phone=f"0981{tag[:6].encode().hex()[:6]}", password_hash=pw, role="ADMIN", is_active=True)
    cust_user = User(full_name="E2E Khách Hàng", email=f"e2e.customer.{tag}@example.com", phone=f"0982{tag[:6].encode().hex()[:6]}", password_hash=pw, role="CUSTOMER", is_active=True)
    drv_user = User(full_name="E2E Tài Xế", email=f"e2e.driver.{tag}@example.com", phone=f"0983{tag[:6].encode().hex()[:6]}", password_hash=pw, role="DRIVER", is_active=True)
    db.add_all([admin, cust_user, drv_user])
    db.flush()
    customer = Customer(user_id=cust_user.id, full_name="E2E Khách Hàng", phone=cust_user.phone)
    db.add(customer)
    db.add(Driver(user_id=drv_user.id, license_number=f"E2E-{tag}", license_class="E", license_expiry=(datetime.now() + timedelta(days=400)).date(), status="ACTIVE"))
    for seats, vtype in ((29, "Coach"), (45, "Coach"), (29, "Limousine")):
        db.add(Vehicle(license_plate=f"E2E{tag}{seats}{vtype[0]}", vehicle_type=vtype, seat_capacity=seats, brand="E2E", manufacture_year=2024,
                       fuel_consumption=Decimal("20"), status="AVAILABLE", current_odometer=Decimal("1"), is_active=True))
    db.flush()
    now = datetime.now(VN_TZ)
    for i, (status, pax, seats, price) in enumerate([("PENDING", 25, 29, None), ("PENDING", 40, 45, Decimal("4500000")),
                                                     ("CANCELLED", 20, 29, Decimal("2000000")), ("PENDING", 30, 29, None)]):
        db.add(Booking(customer_id=customer.id, pickup_address=f"E2E điểm đón {i}", destination="Hà Nội",
                       departure_time=now + timedelta(days=3 + i, hours=i), passenger_count=pax, requested_seat_capacity=seats,
                       confirmed_price=price, status=status))
    db.commit()
    print(json.dumps({"admin": admin.email, "customer": cust_user.email}))  # the password is never printed


def cleanup():
    from app.db.session import SessionLocal
    from app.models.booking import Booking
    from app.models.customer import Customer
    from app.models.driver import Driver
    from app.models.trip import Trip
    from app.models.user import User
    from app.models.vehicle import Vehicle

    db = SessionLocal()
    users = [u.id for u in db.query(User).filter(User.email.like("e2e.%@example.com"))]
    customers = [c.id for c in db.query(Customer).filter(Customer.user_id.in_(users))]
    bookings = [b.id for b in db.query(Booking).filter(Booking.customer_id.in_(customers))]
    vehicles = [v.id for v in db.query(Vehicle).filter(Vehicle.license_plate.like("E2E%"))]
    db.query(Trip).filter(Trip.booking_id.in_(bookings) | Trip.vehicle_id.in_(vehicles)).delete(synchronize_session=False)
    db.query(Booking).filter(Booking.id.in_(bookings)).delete(synchronize_session=False)
    db.query(Customer).filter(Customer.id.in_(customers)).delete(synchronize_session=False)
    db.query(Driver).filter(Driver.user_id.in_(users)).delete(synchronize_session=False)
    db.query(Vehicle).filter(Vehicle.id.in_(vehicles)).delete(synchronize_session=False)
    db.query(User).filter(User.id.in_(users)).delete(synchronize_session=False)
    db.commit()
    print(f"cleaned users={len(users)} bookings={len(bookings)} vehicles={len(vehicles)}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "seed":
        seed()
    elif cmd == "cleanup":
        cleanup()
    else:
        import uvicorn

        uvicorn.run(app, host="127.0.0.1", port=8001, log_level="warning")
