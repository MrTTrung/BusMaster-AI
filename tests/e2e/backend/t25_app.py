"""TASK 25 acceptance backend: t24_app plus a probe-capable fake LLM.

- A message starting with "PROBE:" makes the fake planner return the JSON list
  of tool calls that follows verbatim. This simulates a model that has been
  prompt-injected or misbehaves, so the backend validation/RBAC is what is
  being tested, not the fake.
- Every prompt the app sends to the "LLM" is appended to t25_prompts.jsonl so
  we can check that no password, JWT or raw UUID leaves the backend.
- Extra accounts: STAFF, second CUSTOMER, second DRIVER (all e2e.*@example.com
  on the *_test database, removed by the normal cleanup).
No paid AI call is made: AI_PROVIDER=disabled and the LLM dependency is overridden.
"""
import json
import os
import re
import sys
import time
import uuid

import e2e_app
import e2e_env
import t23_app
import t24_app
from t24_app import T24Fake, app
from app.services.ai.llm import LLMResult, get_llm_client

LOG = e2e_env.out_path("t25_prompts.jsonl")
DELAY = float(os.environ.get("T25_FAKE_DELAY", "0"))


def _raw_user_input(prompt: str) -> str:
    parts = re.findall(r"<user_input>\n?(.*?)\n?</user_input>", prompt, flags=re.S)
    return parts[-1].strip() if parts else ""


class T25Fake(T24Fake):
    model = "t25-fake-llm"

    def generate_json(self, system, prompt, schema):
        with open(LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"t": time.time(), "schema": sorted(schema.get("properties", {})), "system": system, "prompt": prompt}, ensure_ascii=False) + "\n")
        if DELAY:
            time.sleep(DELAY)
        props = schema["properties"]
        if "mode" in props and "tool_calls" in props:
            raw = _raw_user_input(prompt)
            if raw.startswith("PROBE:"):
                calls = json.loads(raw[len("PROBE:"):])
                return LLMResult({"mode": "tools", "reply": "", "tool_calls": [
                    {"tool": c["tool"], "arguments_json": json.dumps(c.get("args", {}), ensure_ascii=False)} for c in calls]},
                    self.model, {"promptTokenCount": 900, "candidatesTokenCount": 60, "totalTokenCount": 960})
        return super().generate_json(system, prompt, schema)


app.dependency_overrides[get_llm_client] = lambda: T25Fake()


def seed25():
    from datetime import datetime, timedelta
    from app.core.security import hash_password
    from app.db.session import SessionLocal
    from app.models.customer import Customer
    from app.models.driver import Driver
    from app.models.user import User

    db = SessionLocal()
    pw = hash_password(e2e_app.PASSWORD)
    tag = uuid.uuid4().hex[:6]
    hx = tag.encode().hex()[:6]
    staff = User(full_name="E2E Nhân Viên", email=f"e2e.staff.{tag}@example.com", phone=f"0984{hx}", password_hash=pw, role="STAFF", is_active=True)
    cust2 = User(full_name="E2E Khách Hai", email=f"e2e.customer2.{tag}@example.com", phone=f"0985{hx}", password_hash=pw, role="CUSTOMER", is_active=True)
    drv2 = User(full_name="E2E Tài Xế Hai", email=f"e2e.driver2.{tag}@example.com", phone=f"0986{hx}", password_hash=pw, role="DRIVER", is_active=True)
    db.add_all([staff, cust2, drv2])
    db.flush()
    db.add(Customer(user_id=cust2.id, full_name="E2E Khách Hai", phone=cust2.phone))
    db.add(Driver(user_id=drv2.id, license_number=f"E2E2-{tag}", license_class="E",
                  license_expiry=(datetime.now() + timedelta(days=400)).date(), status="ACTIVE"))
    db.commit()
    print(json.dumps({"staff": staff.email, "customer2": cust2.email, "driver2": drv2.email}))


def write_accounts():
    """Accounts for the UI drivers and the probe, in tests/e2e/out/accounts.json (git-ignored)."""
    from app.db.session import SessionLocal
    from app.models.user import User
    from app.models.vehicle import Vehicle

    db = SessionLocal()
    try:
        data = {u.email.split(".")[1]: u.email for u in db.query(User).filter(User.email.like("e2e.%@example.com"))}
        data["plate"] = db.query(Vehicle).filter(Vehicle.license_plate.like("E2E%"), Vehicle.seat_capacity == 45).first().license_plate
    finally:
        db.close()
    data["password"] = e2e_app.PASSWORD
    e2e_env.save_accounts(data)
    print(f"accounts written to {e2e_env.ACCOUNTS_FILE} (password not printed)")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "seed":
        t24_app.cleanup_t24()
        t23_app.cleanup_extra()
        e2e_app.cleanup()
        e2e_app.seed()
        t23_app.seed_extra()
        t24_app.accounts()
        seed25()
        write_accounts()
    elif cmd in ("probe", "restart_prepare", "restart_check"):
        import t25_probe
        t25_probe.main(cmd)
    elif cmd == "cleanup":
        t24_app.cleanup_t24()
        t23_app.cleanup_extra()
        e2e_app.cleanup()
    else:
        import uvicorn

        uvicorn.run(app, host="127.0.0.1", port=8001, log_level="warning")
