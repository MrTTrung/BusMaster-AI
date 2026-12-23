"""One-worker check (TASK 26, ISSUE-04).

The AI assistant keeps its state in process memory: conversations, uploaded
documents, pending write previews, the AI rate limits, duplicate-reply cache and
usage counters (see app/services/ai/guard.py and app/services/ai/copilot/).
With several workers each process has its own copy: a preview made on one
worker cannot be confirmed on another, a conversation "disappears" between
requests and every limit is multiplied by the worker count.

A shared store (Redis or the database) is not approved yet, so the backend
must run as ONE process. This module finds a worker count above one in the
usual places and logs a warning at startup; it does not refuse to start.
"""

from __future__ import annotations

import logging
import os
import re
import shlex
from typing import Mapping, Optional, Sequence

logger = logging.getLogger("app.workers")

WARNING = (
    "Backend đang chạy %d worker. Trợ lý AI giữ hội thoại, tài liệu, bản xem trước thao tác ghi và giới hạn tần suất "
    "trong bộ nhớ của từng process: hãy chạy đúng 1 worker (xem docs/ai/TASK26_PRODUCTION_READINESS_REPORT.md)."
)


def _int(value: Optional[str]) -> Optional[int]:
    try:
        return int(value) if value is not None and str(value).strip() else None
    except ValueError:
        return None


def _from_args(args: Sequence[str]) -> Optional[int]:
    found = None
    for i, arg in enumerate(args):
        if arg in ("--workers", "-w") and i + 1 < len(args):
            found = _int(args[i + 1])
        elif m := re.fullmatch(r"(?:--workers=|-w)(\d+)", arg):
            found = int(m.group(1))
    return found


def detect_worker_count(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """Largest worker count found in the command line or the usual variables (1 if none)."""
    counts = [
        _from_args(list(argv)),
        _int(env.get("WEB_CONCURRENCY")),  # read by uvicorn and gunicorn
        _int(env.get("UVICORN_WORKERS")),
    ]
    gunicorn_args = env.get("GUNICORN_CMD_ARGS")
    if gunicorn_args:
        try:
            counts.append(_from_args(shlex.split(gunicorn_args)))
        except ValueError:
            pass
    return max([c for c in counts if c is not None] or [1])


def check_single_worker(argv: Sequence[str], env: Mapping[str, str] = os.environ) -> int:
    count = detect_worker_count(argv, env)
    if count > 1:
        logger.warning(WARNING, count)
    return count
