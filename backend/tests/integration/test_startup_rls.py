"""Start-up refuses, in production, a database role that RLS does not hold."""

import pytest

from app.core.startup import StartupError, check_database_role, database_role_problems
from app.db.session import engine


def test_runtime_role_passes_the_check():
    assert database_role_problems(engine) == []
    assert check_database_role(engine, "production") is True


def test_owner_role_is_refused_in_production(owner_db):
    problems = database_role_problems(owner_db)
    assert "role is a superuser" in problems and "role owns application tables" in problems
    with pytest.raises(StartupError, match="refusing to start"):
        check_database_role(owner_db, "production")


def test_owner_role_only_warns_in_development(owner_db, caplog):
    assert check_database_role(owner_db, "development") is False
    assert "not restricted by row-level security" in caplog.text

