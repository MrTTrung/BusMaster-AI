"""Code newer than the database: a named 503 and a start-up check, not a bare 500
(/admin/social on a database without migration b2d4f6a8c0e2)."""

from __future__ import annotations

import os

import pytest
from sqlalchemy import create_engine, text

from app.core.startup import StartupError, check_schema, missing_schema
from app.db.session import engine
from tests.mobility.conftest import client


@pytest.fixture
def without_reports_table():
    owner = create_engine(os.environ["TEST_OWNER_DATABASE_URL"])
    with owner.begin() as o:
        o.execute(text("ALTER TABLE social_reports RENAME TO social_reports_away"))
    yield
    with owner.begin() as o:
        o.execute(text("ALTER TABLE social_reports_away RENAME TO social_reports"))
    owner.dispose()


def test_current_database_has_the_whole_schema():
    assert missing_schema(engine) == [] and check_schema(engine, "production") is True


def test_missing_migration_is_named(world, without_reports_table, caplog):
    url = "/api/v1/social/moderation/reports"
    r = client.get(url, headers=world.user("ADMIN").headers)
    assert r.status_code == 503 and r.json()["code"] == "DATABASE_NOT_MIGRATED"
    assert "migration" in r.json()["message"] and "social_reports" not in r.text
    assert "schema is behind" in caplog.text  # the traceback stays in the server log
    assert missing_schema(engine) == ["social_reports"]
    assert check_schema(engine, "development") is False
    with pytest.raises(StartupError, match="social_reports"):
        check_schema(engine, "production")
