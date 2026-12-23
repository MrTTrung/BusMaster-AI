"""TASK 27 Phase 9: Uvicorn's access log must not record query strings.

Search endpoints take personal data in the query string (``/customers?search=``
with a phone number or an e-mail, ``/bookings?search=``, Copilot ``?q=``).
The unit tests check the filter; the runtime test starts a real Uvicorn process
with the same flags as the Docker image and reads what it actually logs.
"""

from __future__ import annotations

import logging
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from sqlalchemy.engine import make_url

from app.core.access_log import ACCESS_LOGGER_NAME, StripQueryStringFilter, install_access_log_filter

BACKEND_DIR = Path(__file__).resolve().parents[1]

# Uvicorn 0.32 (h11_impl / httptools_impl) logs exactly this format and these arguments.
UVICORN_ACCESS_FORMAT = '%s - "%s %s HTTP/%s" %d'

# Recognisable fake values; none of them may appear in any log line.
SECRET_PHONE = "0909123456"
SECRET_EMAIL = "leak-probe.customer@example.test"
SECRET_SEARCH = "Nguyen-Van-Leakprobe"
SECRET_TOKEN = "leakprobe-bearer-token-7f3a9c"
SECRET_PASSWORD = "leakprobe-password-91b2"
SECRET_QUERY_TOKEN = "leakprobe-query-token-55d1"
ALL_SECRETS = (SECRET_PHONE, SECRET_EMAIL, SECRET_SEARCH, SECRET_TOKEN, SECRET_PASSWORD, SECRET_QUERY_TOKEN)


def _uvicorn_record(path: str, status: int = 200) -> logging.LogRecord:
    return logging.LogRecord(
        ACCESS_LOGGER_NAME, logging.INFO, __file__, 1, UVICORN_ACCESS_FORMAT,
        ("203.0.113.7:51234", "GET", path, "1.1", status), None,
    )


# --- unit -------------------------------------------------------------------------------------

def test_filter_removes_query_string_and_keeps_monitoring_fields():
    record = _uvicorn_record(f"/api/v1/customers?search={SECRET_PHONE}&skip=0", 401)
    assert StripQueryStringFilter().filter(record) is True  # never drops a record
    line = record.getMessage()
    assert line == '203.0.113.7:51234 - "GET /api/v1/customers HTTP/1.1" 401'
    assert SECRET_PHONE not in line and "?" not in line


def test_filter_leaves_requests_without_query_unchanged():
    record = _uvicorn_record("/api/v1/health")
    StripQueryStringFilter().filter(record)
    assert record.getMessage() == '203.0.113.7:51234 - "GET /api/v1/health HTTP/1.1" 200'


def test_filter_handles_records_without_tuple_args():
    record = logging.LogRecord(ACCESS_LOGGER_NAME, logging.INFO, __file__, 1, "plain message", None, None)
    assert StripQueryStringFilter().filter(record) is True
    assert record.getMessage() == "plain message"
    record = logging.LogRecord(ACCESS_LOGGER_NAME, logging.INFO, __file__, 1, f"/x?email={SECRET_EMAIL}", None, None)
    StripQueryStringFilter().filter(record)
    assert record.getMessage() == "/x"


def test_app_installs_filter_once():
    import app.main  # noqa: F401 - importing the app installs the filter

    install_access_log_filter()
    install_access_log_filter()
    filters = [f for f in logging.getLogger(ACCESS_LOGGER_NAME).filters if isinstance(f, StripQueryStringFilter)]
    assert len(filters) == 1


def test_access_logger_output_has_no_query_values(caplog):
    import app.main  # noqa: F401

    logger = logging.getLogger(ACCESS_LOGGER_NAME)
    with caplog.at_level(logging.INFO, logger=ACCESS_LOGGER_NAME):
        logger.info(UVICORN_ACCESS_FORMAT, "203.0.113.7:51234", "GET",
                    f"/api/v1/customers?search={SECRET_EMAIL}", "1.1", 200)
        logger.info(UVICORN_ACCESS_FORMAT, "203.0.113.7:51234", "GET",
                    f"/api/v1/ai/copilot/documents/search?q={SECRET_SEARCH}", "1.1", 200)
    assert "/api/v1/customers" in caplog.text and "/documents/search" in caplog.text
    assert SECRET_EMAIL not in caplog.text and SECRET_SEARCH not in caplog.text


# --- runtime: real Uvicorn process ---------------------------------------------------------------

def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _request(url: str, *, headers: dict | None = None, data: bytes | None = None) -> int:
    req = urllib.request.Request(url, headers=headers or {}, data=data)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code


def test_real_uvicorn_access_log_has_no_query_headers_or_body(tmp_path):
    # Same database guard as conftest: the child process inherits the test database only.
    db_name = make_url(os.environ["DATABASE_URL"]).database
    assert db_name and db_name.endswith("_test") and db_name != "ai_smart_bus", db_name

    port = _free_port()
    env = dict(os.environ, AI_PROVIDER="disabled", AI_API_KEY="", PYTHONUNBUFFERED="1")
    log_path = tmp_path / "uvicorn.log"
    # Flags of backend/Dockerfile CMD, except the bind address and port.
    cmd = [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port),
           "--workers", "1", "--proxy-headers", "--no-server-header", "--log-level", "info"]
    with open(log_path, "wb") as log_file:
        proc = subprocess.Popen(cmd, cwd=BACKEND_DIR, env=env, stdout=log_file, stderr=subprocess.STDOUT)
        try:
            base = f"http://127.0.0.1:{port}"
            deadline = time.monotonic() + 60
            while True:
                try:
                    if _request(f"{base}/health") == 200:
                        break
                except OSError:
                    pass
                if proc.poll() is not None or time.monotonic() > deadline:
                    pytest.fail("uvicorn did not start:\n" + log_path.read_text(encoding="utf-8", errors="replace"))
                time.sleep(0.3)

            assert _request(f"{base}/api/v1/health?email={SECRET_EMAIL}&phone={SECRET_PHONE}") == 200
            assert _request(f"{base}/api/v1/customers?search={SECRET_SEARCH}",
                            headers={"Authorization": f"Bearer {SECRET_TOKEN}"}) == 401
            assert _request(f"{base}/api/v1/no-such-route?token={SECRET_QUERY_TOKEN}") == 404
            # A body with credentials, sent to a route that writes nothing (no audit row in the test DB).
            body = f'{{"email":"{SECRET_EMAIL}","password":"{SECRET_PASSWORD}"}}'.encode()
            assert _request(f"{base}/api/v1/no-such-route", data=body,
                            headers={"Content-Type": "application/json",
                                     "Cookie": f"session={SECRET_TOKEN}"}) == 404
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=15)

    output = log_path.read_text(encoding="utf-8", errors="replace")
    # Nothing from the query string, the Authorization/Cookie headers or the body.
    leaked = [secret for secret in ALL_SECRETS if secret in output]
    assert not leaked, f"leaked into the access log: {leaked}"
    assert "?" not in "".join(line for line in output.splitlines() if '"GET ' in line or '"POST ' in line)
    # Observability is kept: client, method, path and status are still logged.
    assert '"GET /api/v1/health HTTP/1.1" 200' in output, output
    assert '"GET /api/v1/customers HTTP/1.1" 401' in output, output
    assert '"GET /api/v1/no-such-route HTTP/1.1" 404' in output, output
    assert '"POST /api/v1/no-such-route HTTP/1.1" 404' in output, output
    assert "127.0.0.1:" in output, output
