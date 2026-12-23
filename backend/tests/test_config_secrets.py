"""Configuration secrets and validation (TASK 27 Phase 4).

- A rejected value is never echoed in the validation error (start-up logs).
- Secrets never appear in repr(settings).
- APP_ENV accepts only development / test / production.
- Production refuses a missing or well-known database password.
"""

import traceback

import pytest
from pydantic import ValidationError

from app.core.config import Settings

STRONG_SECRET = "s" * 40
ORIGIN = '["https://bus.example.vn"]'
FAKE_DB_PASSWORD = "Fake-Db-Passw0rd-T27"
FAKE_AI_KEY = "FAKE-AI-KEY-T27-0123456789"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    # conftest exports DATABASE_URL for the test database; each case sets its own.
    for name in ("DATABASE_URL", "POSTGRES_PASSWORD", "BACKEND_CORS_ORIGINS", "AI_API_KEY", "SECRET_KEY", "APP_ENV"):
        monkeypatch.delenv(name, raising=False)


def _settings(**values):
    return Settings(_env_file=None, **values)


@pytest.mark.parametrize(
    "field, value",
    [
        ("SECRET_KEY", "Short-But-Secret-T27"),
        ("DATABASE_URL", f"not a url with {FAKE_DB_PASSWORD}"),
        ("BACKEND_CORS_ORIGINS", f'["https://x", {FAKE_DB_PASSWORD}'),
    ],
)
def test_rejected_value_is_not_echoed_in_error(field, value):
    values = {"APP_ENV": "production", "SECRET_KEY": STRONG_SECRET, "BACKEND_CORS_ORIGINS": ORIGIN,
              "POSTGRES_PASSWORD": FAKE_DB_PASSWORD}
    values[field] = value
    with pytest.raises(ValidationError) as info:
        _settings(**values)
    # What reaches a start-up log: the message and the full traceback as printed.
    # (errors() keeps "input" by pydantic design for code that asks for it; nothing
    # in the application logs it.)
    text = str(info.value) + "".join(traceback.format_exception(info.value))
    text += repr(info.value.errors(include_input=False))
    assert value not in text
    assert FAKE_DB_PASSWORD not in text and "Short-But-Secret" not in text


def test_secrets_are_not_in_repr():
    s = _settings(APP_ENV="development", SECRET_KEY=STRONG_SECRET, POSTGRES_PASSWORD=FAKE_DB_PASSWORD,
                  AI_API_KEY=FAKE_AI_KEY)
    shown = repr(s) + str(s)
    for secret in (STRONG_SECRET, FAKE_DB_PASSWORD, FAKE_AI_KEY):
        assert secret not in shown
    # The values are still available to the application.
    assert s.SECRET_KEY == STRONG_SECRET and s.AI_API_KEY == FAKE_AI_KEY
    assert FAKE_DB_PASSWORD in s.DATABASE_URL


@pytest.mark.parametrize("value", ["prod", "staging", "dev", "", "productionn"])
def test_unknown_app_env_is_rejected(value):
    with pytest.raises(ValidationError, match="APP_ENV must be one of"):
        _settings(APP_ENV=value, SECRET_KEY=STRONG_SECRET)


@pytest.mark.parametrize("value, expected", [("development", "development"), ("TEST", "test"), (" Production ", "production")])
def test_known_app_env_is_normalised(value, expected):
    s = _settings(APP_ENV=value, SECRET_KEY=STRONG_SECRET, BACKEND_CORS_ORIGINS=ORIGIN, POSTGRES_PASSWORD=FAKE_DB_PASSWORD)
    assert s.APP_ENV == expected


def test_production_requires_an_explicit_database_password():
    with pytest.raises(ValidationError, match="POSTGRES_PASSWORD \\(or DATABASE_URL\\) must be explicitly configured"):
        _settings(APP_ENV="production", SECRET_KEY=STRONG_SECRET, BACKEND_CORS_ORIGINS=ORIGIN)


@pytest.mark.parametrize("password", ["postgres", "Postgres", "password", "", "changeme"])
def test_production_rejects_default_database_password(password):
    with pytest.raises(ValidationError, match="well-known default"):
        _settings(APP_ENV="production", SECRET_KEY=STRONG_SECRET, BACKEND_CORS_ORIGINS=ORIGIN, POSTGRES_PASSWORD=password)


def test_production_rejects_default_password_inside_database_url():
    with pytest.raises(ValidationError, match="well-known default"):
        _settings(APP_ENV="production", SECRET_KEY=STRONG_SECRET, BACKEND_CORS_ORIGINS=ORIGIN,
                  DATABASE_URL="postgresql+psycopg://postgres:postgres@db:5432/ai_smart_bus")


def test_production_accepts_strong_credentials_either_way():
    a = _settings(APP_ENV="production", SECRET_KEY=STRONG_SECRET, BACKEND_CORS_ORIGINS=ORIGIN,
                  POSTGRES_PASSWORD=FAKE_DB_PASSWORD, POSTGRES_SERVER="db")
    assert a.DATABASE_URL.endswith("@db:5432/ai_smart_bus")
    b = _settings(APP_ENV="production", SECRET_KEY=STRONG_SECRET, BACKEND_CORS_ORIGINS=ORIGIN,
                  DATABASE_URL=f"postgresql+psycopg://bus:{FAKE_DB_PASSWORD}@db:5432/ai_smart_bus")
    assert b.APP_ENV == "production"


def test_development_keeps_its_local_default_password():
    s = _settings(APP_ENV="development", SECRET_KEY=STRONG_SECRET)
    assert s.POSTGRES_PASSWORD == "postgres"
