"""TASK 26 ISSUE-04: the one-worker check (unit level; the real multi-worker
start is checked by hand, see TASK26_PRODUCTION_READINESS_REPORT.md)."""

import logging

import pytest

from app.core.workers import check_single_worker, detect_worker_count


@pytest.mark.parametrize("argv, env, expected", [
    (["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"], {}, 1),  # start.ps1
    (["uvicorn", "app.main:app", "--workers", "4"], {}, 4),
    (["uvicorn", "app.main:app", "--workers=3"], {}, 3),
    (["uvicorn", "app.main:app", "--workers", "1"], {}, 1),
    (["gunicorn", "-w", "2", "app.main:app"], {}, 2),
    (["gunicorn", "-w5", "app.main:app"], {}, 5),
    (["uvicorn", "app.main:app"], {"WEB_CONCURRENCY": "2"}, 2),
    (["uvicorn", "app.main:app"], {"UVICORN_WORKERS": "3"}, 3),
    (["gunicorn", "app.main:app"], {"GUNICORN_CMD_ARGS": "--bind 0.0.0.0:80 --workers 6"}, 6),
    (["uvicorn", "app.main:app"], {"WEB_CONCURRENCY": "abc"}, 1),
])
def test_worker_count_is_found_where_servers_read_it(argv, env, expected):
    assert detect_worker_count(argv, env) == expected


def test_warning_only_when_more_than_one_worker(caplog):
    with caplog.at_level(logging.WARNING, logger="app.workers"):
        assert check_single_worker(["uvicorn", "app.main:app"], {}) == 1
        assert caplog.records == []
        assert check_single_worker(["uvicorn", "app.main:app", "--workers", "2"], {}) == 2
    assert len(caplog.records) == 1 and "2 worker" in caplog.records[0].getMessage()
    assert "1 worker" in caplog.records[0].getMessage()
