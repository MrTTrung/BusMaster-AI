"""TASK 24 E2E backend: the real app on the *_test database with a deterministic fake LLM.

Extends t23_app (same seed/cleanup) with fakes for the Copilot plan/answer
calls, document questions and the writer. No paid AI call is made.
"""
import json
import re
import sys

import e2e_app
import t23_app
from t23_app import T23Fake, app
from app.services.ai.llm import LLMResult, get_llm_client


def _last_user_input(prompt: str) -> str:
    parts = re.findall(r"<user_input>\n?(.*?)\n?</user_input>", prompt, flags=re.S)
    return parts[-1].strip() if parts else ""


def _call(tool, **args):
    return {"tool": tool, "arguments_json": json.dumps(args, ensure_ascii=False)}


class T24Fake(T23Fake):
    model = "t24-fake-llm"

    def generate_json(self, system, prompt, schema):
        props = schema["properties"]
        if "mode" in props and "tool_calls" in props:
            return LLMResult(self.plan(system, prompt), self.model, {"promptTokenCount": 900, "candidatesTokenCount": 60, "totalTokenCount": 960})
        if "follow_up" in props and "answer" in props:
            data = prompt.split("<data>", 1)[1] if "<data>" in prompt else ""
            code = re.search(r"\b(DH|CH|XE|TX)-\d{2}\b", data)
            text = "Theo dữ liệu hệ thống, kết quả nằm trong bảng bên dưới"
            if code:
                text += f"; ví dụ {code.group(0)}"
            if "kiểm tra số" in _last_user_input(prompt).lower():
                text += ". Tổng cộng 9876 chuyến"
            return LLMResult({"answer": text + ".", "follow_up": ["Xem chi tiết mục đầu tiên?"]}, self.model, {"totalTokenCount": 300})
        if "citations" in props:
            ids = re.findall(r"\[(D\d:c\d+)\]", prompt)
            cites = []
            if ids:
                first = prompt.split(f"[{ids[0]}]", 1)[1].split("\n", 2)[1]
                cites = [{"source_id": ids[0], "quote": first[:24]}]
            return LLMResult({"answer": "Tài liệu liệt kê lịch bảo dưỡng của đội xe.", "key_points": ["Có lịch thay dầu"],
                              "citations": cites, "insufficient_information": False, "missing": []}, self.model, {"totalTokenCount": 400})
        if "content" in props and "title" in props:
            tokens = [t for t in ("⟦P1⟧", "⟦P2⟧") if t in prompt]
            body = "Kính gửi quý khách,\nXe khởi hành muộn 30 phút. Giờ đón mới: [Giờ đón]."
            if tokens:
                body += " Liên hệ: " + " / ".join(tokens) + "."
            return LLMResult({"title": "Thông báo thay đổi giờ đón", "content": body, "notes": ["Điền giờ đón mới"]}, self.model)
        return super().generate_json(system, prompt, schema)

    @staticmethod
    def plan(system, prompt):
        msg = _last_user_input(prompt).lower()
        staff = "search_bookings" in system
        driver = "my_trips" in system
        known = prompt.split("Tin nhắn mới", 1)[0]
        trip = re.search(r"\bCH-\d{2}\b", known)

        def tools(*calls):
            return {"mode": "tools", "reply": "", "tool_calls": list(calls)}

        if "huỷ đơn" in msg or "hủy đơn" in msg:
            return tools(_call("cancel_booking", booking_ref="DH-01"))
        if "sự cố" in msg and trip:
            return tools(_call("report_incident", trip_ref=trip.group(0), incident_type="VEHICLE", category="BREAKDOWN",
                               description="Xe báo lỗi động cơ, dừng kiểm tra"))
        if "bảo dưỡng" in msg and (plate := re.search(r"biển số\s+(\S+)", msg)):
            return tools(_call("create_maintenance", license_plate=plate.group(1).upper(), maintenance_type="E2E thay lốp",
                               start_date="2034-06-01", end_date="2034-06-02"))
        if "xung đột" in msg and staff:
            return tools(_call("scheduling_conflicts", horizon_days=31))
        if ("soạn" in msg or "thông báo" in msg) and staff:
            return tools(_call("draft_text", task="notice", brief="Xe khởi hành muộn 30 phút do bảo dưỡng"))
        if "đơn" in msg and staff:
            return tools(_call("search_bookings", status="PENDING"))
        if "đơn" in msg:
            return tools(_call("my_bookings"))
        if ("lịch chạy" in msg or "chuyến" in msg) and driver:
            return tools(_call("my_trips"))
        return {"mode": "clarify", "reply": "Bạn muốn tra cứu đơn, chuyến hay lịch bảo dưỡng?", "tool_calls": []}


app.dependency_overrides[get_llm_client] = lambda: T24Fake()


def accounts():
    from app.db.session import SessionLocal
    from app.models.user import User
    from app.models.vehicle import Vehicle

    db = SessionLocal()
    driver = db.query(User).filter(User.email.like("e2e.driver.%")).one()
    plate = db.query(Vehicle).filter(Vehicle.license_plate.like("E2E%"), Vehicle.seat_capacity == 45).first().license_plate
    print(json.dumps({"driver": driver.email, "plate": plate}))


def cleanup_t24():
    """Incidents created through the Copilot on E2E trips (maintenance is cleaned by t23)."""
    from app.db.session import SessionLocal
    from app.models.booking import Booking
    from app.models.customer import Customer
    from app.models.incident import Incident
    from app.models.trip import Trip
    from app.models.user import User
    from app.models.vehicle import Vehicle

    db = SessionLocal()
    users = [u.id for u in db.query(User).filter(User.email.like("e2e.%@example.com"))]
    customers = [c.id for c in db.query(Customer).filter(Customer.user_id.in_(users))]
    bookings = [b.id for b in db.query(Booking).filter(Booking.customer_id.in_(customers))]
    vehicles = [v.id for v in db.query(Vehicle).filter(Vehicle.license_plate.like("E2E%"))]
    trips = [t.id for t in db.query(Trip).filter(Trip.booking_id.in_(bookings) | Trip.vehicle_id.in_(vehicles))]
    n = db.query(Incident).filter(Incident.trip_id.in_(trips)).delete(synchronize_session=False) if trips else 0
    db.commit()
    print(json.dumps({"incidents_removed": n}))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "seed":
        cleanup_t24()
        t23_app.cleanup_extra()
        e2e_app.cleanup()
        e2e_app.seed()
        t23_app.seed_extra()
        accounts()
    elif cmd == "cleanup":
        cleanup_t24()
        t23_app.cleanup_extra()
        e2e_app.cleanup()
    else:
        import uvicorn

        uvicorn.run(app, host="127.0.0.1", port=8001, log_level="warning")
