"""Container health check (TASK 27): the API answers and reports the database as connected.

/api/v1/health returns 200 even when the database is unreachable (it reports
"database": "error: ..."), so the status code alone is not enough.
Standard library only; exits 0 when healthy, 1 otherwise.
"""

import json
import os
import sys
import urllib.request

URL = os.environ.get("HEALTHCHECK_URL", "http://127.0.0.1:8000/api/v1/health")


def main() -> int:
    try:
        with urllib.request.urlopen(URL, timeout=4) as response:  # noqa: S310 - fixed local URL
            if response.status != 200:
                return 1
            body = json.loads(response.read().decode("utf-8"))
    except Exception:
        return 1
    return 0 if body.get("status") == "ok" and body.get("database") == "connected" else 1


if __name__ == "__main__":
    sys.exit(main())
