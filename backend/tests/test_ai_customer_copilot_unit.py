"""TASK 23 Phase 1: customer booking copilot never fills a missing value.

MOCK NOTICE: the LLM is an in-test fake; no provider is called.
"""

from datetime import datetime, timedelta

from app.services.ai import assistant
from app.services.ai.availability import VN_TZ
from app.services.ai.llm import LLMResult


class Fake:
    model = "fake"

    def __init__(self, data):
        self.data = data
        self.prompts: list[str] = []

    def generate_json(self, system, prompt, schema):
        self.prompts.append(prompt)
        return LLMResult(data=dict(self.data), model=self.model)


def _raw(**kw):
    dep = datetime.now(VN_TZ) + timedelta(days=3)
    data = {
        "is_booking_request": True, "clarification_questions": [], "origin": "Thái Nguyên", "destination": "Hà Nội",
        "departure_date": dep.date().isoformat(), "departure_time": "07:00", "return_date": None, "return_time": None,
        "passenger_count": 25, "vehicle_capacity": 29, "vehicle_class": None, "customer_name": None,
        "customer_phone": None, "notes": None,
    }
    data.update(kw)
    return data


def test_customer_lone_return_clock_is_kept_and_the_date_is_asked():
    res = assistant.customer_booking_draft(Fake(_raw(return_time="18:00")), "Thuê xe đi Hà Nội, 18h về")
    assert res.extracted.return_time is None  # no date assumed
    assert res.extracted.return_clock == "18:00"
    assert assistant.RETURN_DATE_QUESTION in res.clarification_questions
    assert any("chưa có ngày về" in w for w in res.warnings)


def test_customer_return_date_in_a_follow_up_completes_the_return_time():
    first = assistant.customer_booking_draft(Fake(_raw(return_time="18:00")), "Thuê xe đi Hà Nội, 18h về")
    ret_day = first.extracted.departure_date + timedelta(days=1)
    previous = assistant.AIDraftContext(
        origin="Thái Nguyên", destination="Hà Nội", departure_date=first.extracted.departure_date,
        departure_clock="07:00", return_clock="18:00", passenger_count=25, vehicle_capacity=29,
    )
    follow = Fake({"is_booking_request": True, "clarification_questions": [], "return_date": ret_day.isoformat()})
    res = assistant.customer_booking_draft(follow, "về ngày hôm sau", previous)
    assert res.extracted.return_time == datetime.combine(ret_day, datetime.min.time().replace(hour=18), tzinfo=VN_TZ)
    assert res.extracted.return_clock is None
    assert assistant.RETURN_DATE_QUESTION not in res.clarification_questions


def test_operator_flow_no_longer_assumes_the_same_day():
    """Phase 2.7: replaces the TASK 17 reading; an inferred end would free the vehicle too early."""
    warnings: list[str] = []
    extracted = assistant._normalize_extraction(_raw(return_time="18:00"), warnings)
    assert extracted.return_time is None and extracted.return_clock == "18:00"
    assert any("chưa có ngày về" in w for w in warnings)


def test_customer_missing_fields_are_asked_never_filled():
    res = assistant.customer_booking_draft(
        Fake(_raw(origin=None, departure_time=None, passenger_count=None, vehicle_capacity=None)), "Thuê xe đi Hà Nội"
    )
    assert res.extracted.origin is None and res.extracted.departure_time is None
    assert res.extracted.passenger_count is None and res.extracted.requested_seat_capacity is None
    for label in ("Điểm đón", "Giờ khởi hành", "Số khách", "Số chỗ xe yêu cầu"):
        assert label in res.missing_fields
    assert res.requires_confirmation is True


def test_customer_draft_never_carries_customer_identity_or_prices():
    res = assistant.customer_booking_draft(
        Fake(_raw(customer_name="Người Khác", customer_phone="0900000000")), "Thuê xe cho Người Khác 0900000000"
    )
    assert res.extracted.customer_name is None and res.extracted.customer_phone is None
    fields = set(res.model_dump()) | set(res.extracted.model_dump())
    assert not any("price" in name or "fare" in name for name in fields)
