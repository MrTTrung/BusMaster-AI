from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from app.core.config import DEFAULT_DEV_CORS_ORIGINS, Settings
from app.main import app

VALID_SECRET = "a" * 32


def test_secret_key_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, APP_ENV="development")


@pytest.mark.parametrize(
    "secret_key",
    ["   ", "change-me-in-production", "too-short"],
)
def test_invalid_secret_keys_rejected(
    monkeypatch: pytest.MonkeyPatch, secret_key: str
) -> None:
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, APP_ENV="development", SECRET_KEY=secret_key)


def test_valid_secret_key_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SECRET_KEY", raising=False)
    settings = Settings(
        _env_file=None, APP_ENV="development", SECRET_KEY=VALID_SECRET
    )
    assert settings.SECRET_KEY == VALID_SECRET


def test_development_uses_approved_default_origins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("BACKEND_CORS_ORIGINS", raising=False)
    settings = Settings(
        _env_file=None, APP_ENV="development", SECRET_KEY=VALID_SECRET
    )
    assert settings.BACKEND_CORS_ORIGINS == DEFAULT_DEV_CORS_ORIGINS


def test_production_requires_explicit_origins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("BACKEND_CORS_ORIGINS", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, APP_ENV="production", SECRET_KEY=VALID_SECRET)


def test_production_rejects_wildcard_origin() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            APP_ENV="production",
            SECRET_KEY=VALID_SECRET,
            BACKEND_CORS_ORIGINS=["*"],
        )


def test_cors_preflight_for_approved_origin() -> None:
    client = TestClient(app)
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == (
        "http://localhost:3000"
    )
    assert "access-control-allow-credentials" not in response.headers
