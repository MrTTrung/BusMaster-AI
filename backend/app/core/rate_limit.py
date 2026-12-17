"""Failed-login throttling (TASK 19, security hardening).

Counts failed logins in a sliding window, per (client IP, e-mail) and per
client IP. When a limit is reached, further login attempts from that pair or
IP are refused with 429 until the oldest failure leaves the window. This
applies even if the password is correct, so the window cannot be used to keep
guessing. A successful login clears the counter of its (IP, e-mail) pair.

Limits come from settings (LOGIN_MAX_FAILURES, LOGIN_MAX_FAILURES_PER_IP,
LOGIN_FAILURE_WINDOW_SECONDS); a limit of 0 disables that check. These are
security settings, not business rules.

State is kept in process memory. That is correct for one backend process. With
several workers or hosts each process counts on its own, so a shared store
(for example Redis) is needed before scaling out; see docs/DEPLOYMENT.md.
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from typing import Callable, Deque, Dict, Optional

# Stale keys are pruned when the table grows past this size, so a flood of
# random e-mails cannot grow memory without bound.
_PRUNE_THRESHOLD = 10_000


class LoginAttemptLimiter:
    def __init__(
        self,
        max_failures: int,
        max_failures_per_ip: int,
        window_seconds: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_failures = max_failures
        self.max_failures_per_ip = max_failures_per_ip
        self.window_seconds = window_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._failures: Dict[str, Deque[float]] = {}

    @staticmethod
    def _pair_key(ip: str, email: str) -> str:
        return f"pair|{ip}|{email.strip().lower()}"

    @staticmethod
    def _ip_key(ip: str) -> str:
        return f"ip|{ip}"

    def _recent(self, key: str, now: float) -> Deque[float]:
        entries = self._failures.get(key)
        if entries is None:
            return deque()
        while entries and entries[0] <= now - self.window_seconds:
            entries.popleft()
        if not entries:
            self._failures.pop(key, None)
        return entries

    def _retry_after(self, entries: Deque[float], limit: int, now: float) -> Optional[int]:
        if limit <= 0 or len(entries) < limit:
            return None
        # Blocked until enough old failures leave the window.
        release_at = entries[len(entries) - limit] + self.window_seconds
        return max(1, math.ceil(release_at - now))

    def blocked_for(self, ip: str, email: str) -> Optional[int]:
        """Seconds to wait before another attempt is allowed, or None."""
        if self.window_seconds <= 0:
            return None
        with self._lock:
            now = self._clock()
            waits = [
                self._retry_after(
                    self._recent(self._pair_key(ip, email), now), self.max_failures, now
                ),
                self._retry_after(
                    self._recent(self._ip_key(ip), now), self.max_failures_per_ip, now
                ),
            ]
        waits = [w for w in waits if w is not None]
        return max(waits) if waits else None

    def record_failure(self, ip: str, email: str) -> None:
        if self.window_seconds <= 0:
            return
        with self._lock:
            now = self._clock()
            for key in (self._pair_key(ip, email), self._ip_key(ip)):
                self._recent(key, now)
                self._failures.setdefault(key, deque()).append(now)
            if len(self._failures) > _PRUNE_THRESHOLD:
                for key in list(self._failures):
                    self._recent(key, now)

    def reset(self, ip: str, email: str) -> None:
        """Clear the pair counter after a successful login (the IP counter stays)."""
        with self._lock:
            self._failures.pop(self._pair_key(ip, email), None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


def _build_limiter() -> LoginAttemptLimiter:
    from app.core.config import settings

    return LoginAttemptLimiter(
        max_failures=settings.LOGIN_MAX_FAILURES,
        max_failures_per_ip=settings.LOGIN_MAX_FAILURES_PER_IP,
        window_seconds=settings.LOGIN_FAILURE_WINDOW_SECONDS,
    )


login_limiter = _build_limiter()
