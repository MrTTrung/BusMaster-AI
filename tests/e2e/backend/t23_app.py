"""TASK 23 E2E backend: the real app on the *_test database with a deterministic fake LLM.

Extends e2e_app (same seed/cleanup, same FakeLLM for booking/analytics) with:
- an operations-copilot answer built from the <data> block it is actually sent;
- a return clock ("18h về") in the extraction fake;
- seed data for a trip conflict, a MAINTENANCE vehicle with a trip and an
  ongoing maintenance record.
No paid AI call is made. Run from backend/ with DATABASE_URL = test database.
"""
import json
import re
import sys
import uuid
from datetime import datetime, timedelta

import e2e_app
from e2e_app import FakeLLM, app
from app.services.ai.availability import VN_TZ
from app.services.ai.llm import LLMResult, get_llm_client


class T23Fake(FakeLLM):
    model = "t23-fake-llm"

    def generate_json(self, system, prompt, schema):
        props = schema["properties"]
        if "insights" in props:
            data = json.loads(prompt.split("<data>\n", 1)[1].split("\n</data>", 1)[0])
            tx = data["tai_xe_can_kiem_tra"][0]["ma"] if data["tai_xe_can_kiem_tra"] else None
            ch = data["xung_dot"][0]["chuyen_b"] if data["xung_dot"] else None
            m = data["metrics"]
            who = f"; {tx} cần kiểm tra" if tx else ""
            return LLMResult({
                "answer": f"Có {m['trip_conflicts']['value']} cặp chuyến trùng và {m['vehicles_with_issues']['value']} xe cần kiểm tra{who}.",
                "answerable": True,
                "cited_metric_keys": ["trip_conflicts", "vehicles_with_issues", "made_up_key"],
                "insights": [f"{ch or 'Một chuyến'} đang dùng chung xe với chuyến khác trong cùng khung giờ."],
                "suggestions": [
                    {"text": f"Mở {ch or 'chuyến trùng'} để xem xét đổi xe", "reason": "Hai chuyến dùng chung một xe trong cùng khung giờ."},
                    {"text": "Huỷ đơn ngay", "reason": ""},
                ],
                "insufficient_data": ["Không có dữ liệu quãng đường nên không đánh giá được thời gian di chuyển (ước 4242 km)."],
            }, self.model, {"promptTokenCount": 1500, "candidatesTokenCount": 120, "totalTokenCount": 1620})
        result = super().generate_json(system, prompt, schema)
        if "return_time" in props and "<user_input>" in prompt:
            text = prompt.split("<user_input>", 1)[1].split("</user_input>", 1)[0].lower()
            if (mm := re.search(r"(\d{1,2})\s*h\s*về", text)):
                result.data["return_time"] = f"{int(mm.group(1)):02d}:00"
                # The first "Nh" match belongs to departure; keep it only if it is not the return one.
                if result.data.get("departure_time") == result.data["return_time"]:
                    result.data["departure_time"] = None
        return result


app.dependency_overrides[get_llm_client] = lambda: T23Fake()


def seed_extra():
    from app.core.security import hash_password
    from app.db.session import SessionLocal
    from app.models.booking import Booking
    from app.models.customer import Customer
    from app.models.driver import Driver
    from app.models.maintenance import Maintenance
    from app.models.trip import Trip
    from app.models.user import User
    from app.models.vehicle import Vehicle

    db = SessionLocal()
    vehicles = {v.vehicle_type + str(v.seat_capacity): v for v in db.query(Vehicle).filter(Vehicle.license_plate.like("E2E%"))}
    coach29, coach45, limo = vehicles["Coach29"], vehicles["Coach45"], vehicles["Limousine29"]
    d1 = db.query(Driver).join(User, Driver.user_id == User.id).filter(User.email.like("e2e.driver.%")).one()
    customer = db.query(Customer).join(User, Customer.user_id == User.id).filter(User.email.like("e2e.customer.%")).one()
    tag = uuid.uuid4().hex[:6]
    u2 = User(full_name="E2E Tài Xế Hai", email=f"e2e.driver2.{tag}@example.com", phone=f"0984{tag.encode().hex()[:6]}",
              password_hash=hash_password(e2e_app.PASSWORD), role="DRIVER", is_active=True)
    db.add(u2)
    db.flush()
    d2 = Driver(user_id=u2.id, license_number=f"E2E2-{tag}", license_class="E",
                license_expiry=(datetime.now() + timedelta(days=400)).date(), status="ACTIVE")
    db.add(d2)
    bookings = db.query(Booking).filter(Booking.customer_id == customer.id).order_by(Booking.departure_time).all()
    b0, b3 = bookings[0], bookings[-1]
    bx = Booking(customer_id=customer.id, pickup_address="E2E điểm đón trùng", destination="Hà Nội",
                 departure_time=b0.departure_time - timedelta(hours=1), return_time=b0.departure_time + timedelta(hours=2),
                 passenger_count=20, requested_seat_capacity=29, status="PENDING")
    db.add(bx)
    db.flush()
    db.add_all([
        Trip(booking_id=b0.id, vehicle_id=coach29.id, driver_id=d1.id, status="PLANNED"),
        Trip(booking_id=bx.id, vehicle_id=coach29.id, driver_id=d1.id, status="PLANNED"),  # conflict
        Trip(booking_id=b3.id, vehicle_id=limo.id, driver_id=d2.id, status="PLANNED"),
    ])
    limo.status = "MAINTENANCE"
    today = datetime.now(VN_TZ).date()
    db.add(Maintenance(vehicle_id=coach45.id, maintenance_type="E2E thay dầu", start_date=today, end_date=today + timedelta(days=1)))
    db.commit()
    print(json.dumps({"extra": "ok"}))


def cleanup_extra():
    from app.db.session import SessionLocal
    from app.models.maintenance import Maintenance
    from app.models.vehicle import Vehicle

    db = SessionLocal()
    ids = [v.id for v in db.query(Vehicle).filter(Vehicle.license_plate.like("E2E%"))]
    if ids:
        db.query(Maintenance).filter(Maintenance.vehicle_id.in_(ids)).delete(synchronize_session=False)
    db.commit()


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "seed":
        cleanup_extra()
        e2e_app.cleanup()
        e2e_app.seed()
        seed_extra()
    elif cmd == "cleanup":
        cleanup_extra()
        e2e_app.cleanup()
    else:
        import uvicorn

        uvicorn.run(app, host="127.0.0.1", port=8001, log_level="warning")
