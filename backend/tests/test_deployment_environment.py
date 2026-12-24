"""SM-K-Q3: the deployment, not APP_ENV, decides whether demo organizations may exist."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

SECRET = "a" * 32
PRODUCTION = {"APP_ENV": "production", "BACKEND_CORS_ORIGINS": ["https://busmaster.example"],
              "POSTGRES_PASSWORD": "a-strong-db-password"}


def _settings(monkeypatch, **values):
    monkeypatch.delenv("DEPLOYMENT_ENVIRONMENT", raising=False)
    return Settings(_env_file=None, SECRET_KEY=SECRET, **values)


def test_unset_follows_app_env_and_production_never_allows_demo(monkeypatch):
    prod = _settings(monkeypatch, **PRODUCTION)
    assert prod.deployment_environment == "production" and prod.demo_allowed is False  # forgetting it is safe
    dev = _settings(monkeypatch, APP_ENV="development")
    assert dev.deployment_environment == "local" and dev.demo_allowed is True
    assert _settings(monkeypatch, **PRODUCTION, DEPLOYMENT_ENVIRONMENT="production").demo_allowed is False


def test_staging_may_run_app_env_production_and_allow_demo(monkeypatch):
    staging = _settings(monkeypatch, **PRODUCTION, DEPLOYMENT_ENVIRONMENT=" Staging ")
    assert staging.deployment_environment == "staging" and staging.demo_allowed is True
    assert _settings(monkeypatch, APP_ENV="test", DEPLOYMENT_ENVIRONMENT="staging").demo_allowed is True
    assert _settings(monkeypatch, APP_ENV="development", DEPLOYMENT_ENVIRONMENT="").deployment_environment == "local"


@pytest.mark.parametrize("values", [
    {"APP_ENV": "development", "DEPLOYMENT_ENVIRONMENT": "production"},  # a real-business deployment must be APP_ENV=production
    {**PRODUCTION, "DEPLOYMENT_ENVIRONMENT": "local"},  # production settings cannot pretend to be local
    {"APP_ENV": "development", "DEPLOYMENT_ENVIRONMENT": "prod"},  # unknown value
])
def test_contradictions_stop_the_start(monkeypatch, values):
    with pytest.raises(ValidationError):
        _settings(monkeypatch, **values)
