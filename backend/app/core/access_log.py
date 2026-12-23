"""Access-log hygiene (TASK 27 Phase 9).

Uvicorn's access log ("uvicorn.access") records the request target *with* its
query string. Several endpoints take personal data in the query string, for
example ``GET /api/v1/customers?search=<phone or e-mail>``,
``/bookings?search=``, ``/driver-applications?search=`` and the Copilot document
search ``?q=``. Those values must not reach the logs.

This filter keeps every field operators need (client address, method, path,
HTTP version, status code) and removes only the query string, the same policy
as the Nginx ``main_noquery`` access-log format in ``deploy/nginx/nginx.conf``.

Uvicorn never logs headers (``Authorization``, cookies) or request bodies, so
the query string is the only request data that reaches the access log.

The filter is attached when ``app.main`` is imported, which happens after
Uvicorn has configured logging in every launch mode (Docker ``CMD``,
``uvicorn --reload`` in development, tests), so it is not undone by Uvicorn's
own ``dictConfig``.
"""

from __future__ import annotations

import logging

ACCESS_LOGGER_NAME = "uvicorn.access"


def _without_query(value: object) -> object:
    # The request target is the only argument that starts with "/" (the others
    # are the client address, the method, the HTTP version and the status code).
    if isinstance(value, str) and value.startswith("/") and "?" in value:
        return value.split("?", 1)[0]
    return value


class StripQueryStringFilter(logging.Filter):
    """Drop the query string from access-log records; never drops a record."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and args:
            record.args = tuple(_without_query(a) for a in args)
        elif isinstance(record.msg, str) and record.msg.startswith("/") and not args:
            record.msg = _without_query(record.msg)
        return True


def install_access_log_filter() -> None:
    """Attach the filter to Uvicorn's access logger once (idempotent)."""
    logger = logging.getLogger(ACCESS_LOGGER_NAME)
    if not any(isinstance(f, StripQueryStringFilter) for f in logger.filters):
        logger.addFilter(StripQueryStringFilter())
