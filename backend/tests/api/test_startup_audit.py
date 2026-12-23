"""Start-up: database readiness and audit trail initialisation (TASK 27).

Production must never serve requests with the audit trail (D-16) switched off:
an unreachable database or a failed audit initialisation stops start-up.
Development keeps starting with a warning, as before.
"""

import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

import app.main as main_module
from app.core.config import settings
from app.core.startup import StartupError, initialize_audit, wait_for_database
from app.db.session import engine as real_engine
from app.services import audit

SECRET_IN_DRIVER_MESSAGE = "password=hunter2-should-never-be-logged"


class _Conn:
    def __init__(self, table_exists=True):
        self.table_exists = table_exists

    def execute(self, statement, *args, **kwargs):
        sql = str(statement)
        value = (1 if self.table_exists else None) if "to_regclass" in sql else 1
        return type("R", (), {"scalar": staticmethod(lambda: value)})()


class _Ctx:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self.conn

    def __exit__(self, *exc):
        return False


class FlakyEngine:
    """Fails ``failures`` times with a driver error, then connects."""

    def __init__(self, failures, table_exists=True, error=None):
        self.failures = failures
        self.calls = 0
        self.table_exists = table_exists
        self.error = error

    def connect(self):
        self.calls += 1
        if self.calls <= self.failures:
            raise OperationalError("SELECT 1", {}, Exception(SECRET_IN_DRIVER_MESSAGE))
        if self.error is not None and self.calls > self.failures + 1:
            raise self.error
        return _Ctx(_Conn(self.table_exists))


@pytest.fixture(autouse=True)
def _restore_audit_state():
    yield
    audit.set_enabled(True)  # conftest enables the audit trail for the whole session


def _no_sleep_recorder():
    calls = []
    return calls, calls.append


def test_production_database_never_reachable_refuses_to_start(caplog):
    engine = FlakyEngine(failures=99)
    sleeps, sleep = _no_sleep_recorder()
    audit.set_enabled(False)
    with caplog.at_level(logging.WARNING, logger="app.startup"):
        with pytest.raises(StartupError, match="refusing to start without the audit trail"):
            initialize_audit(engine, "production", attempts=4, delay=2.5, sleep=sleep)
    assert engine.calls == 4
    assert sleeps == [2.5, 2.5, 2.5]
    assert not audit.is_enabled()
    assert "attempt 4/4" in caplog.text
    assert "hunter2" not in caplog.text and "password" not in caplog.text


def test_production_database_ready_after_retries_enables_audit():
    engine = FlakyEngine(failures=2)
    sleeps, sleep = _no_sleep_recorder()
    audit.set_enabled(False)
    assert initialize_audit(engine, "production", attempts=5, delay=1, sleep=sleep) is True
    assert engine.calls == 4  # 2 failures, 1 successful SELECT 1, 1 audit table check
    assert len(sleeps) == 2
    assert audit.is_enabled()


def test_production_missing_audit_table_refuses_to_start():
    audit.set_enabled(False)
    with pytest.raises(StartupError, match="audit trail could not be initialised") as info:
        initialize_audit(FlakyEngine(failures=0, table_exists=False), "production", attempts=3, delay=0)
    assert "alembic upgrade head" in str(info.value.__cause__)
    assert not audit.is_enabled()


def test_production_audit_initialisation_error_refuses_to_start(caplog):
    # Database answers SELECT 1, then drops before the audit table check.
    engine = FlakyEngine(failures=0, error=OperationalError("x", {}, Exception(SECRET_IN_DRIVER_MESSAGE)))
    audit.set_enabled(False)
    with caplog.at_level(logging.WARNING):
        with pytest.raises(StartupError, match=r"\(OperationalError\): refusing to start"):
            initialize_audit(engine, "production", attempts=3, delay=0)
    assert not audit.is_enabled()
    assert "hunter2" not in caplog.text


def test_development_database_unreachable_starts_with_warning_single_attempt(caplog):
    engine = FlakyEngine(failures=99)
    sleeps, sleep = _no_sleep_recorder()
    audit.set_enabled(True)
    with caplog.at_level(logging.WARNING, logger="app.startup"):
        assert initialize_audit(engine, "development", attempts=10, delay=3, sleep=sleep) is False
    assert engine.calls == 1 and sleeps == []
    assert not audit.is_enabled()
    assert "audit logging is disabled" in caplog.text
    assert "hunter2" not in caplog.text


def test_development_missing_table_starts_with_audit_off():
    audit.set_enabled(True)
    assert initialize_audit(FlakyEngine(failures=0, table_exists=False), "development", attempts=10, delay=0) is False
    assert not audit.is_enabled()


def test_real_test_database_initialises_audit():
    audit.set_enabled(False)
    assert wait_for_database(real_engine, attempts=1, delay=0) is True
    assert initialize_audit(real_engine, "production", attempts=1, delay=0) is True
    assert audit.is_enabled()


def test_app_startup_in_production_fails_when_database_unreachable(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "DB_STARTUP_MAX_ATTEMPTS", 2)
    monkeypatch.setattr(settings, "DB_STARTUP_RETRY_SECONDS", 0.0)
    monkeypatch.setattr(main_module, "engine", FlakyEngine(failures=99))
    with pytest.raises(StartupError):
        with TestClient(main_module.app):
            pass


def test_app_startup_in_production_succeeds_on_ready_database(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "DB_STARTUP_MAX_ATTEMPTS", 2)
    monkeypatch.setattr(settings, "DB_STARTUP_RETRY_SECONDS", 0.0)
    audit.set_enabled(False)
    with TestClient(main_module.app) as client:
        assert main_module.app.state.audit_enabled is True
        assert audit.is_enabled()
        assert client.get("/api/v1/health").json()["database"] == "connected"


def test_app_startup_in_development_keeps_starting_when_database_unreachable(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "development")
    monkeypatch.setattr(main_module, "engine", FlakyEngine(failures=99))
    with TestClient(main_module.app) as client:
        assert main_module.app.state.audit_enabled is False
        assert client.get("/health").status_code == 200
