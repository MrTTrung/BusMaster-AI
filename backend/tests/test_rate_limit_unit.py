"""Unit tests for the failed-login limiter (TASK 19)."""

from app.core.rate_limit import LoginAttemptLimiter


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _limiter(clock, per_pair=3, per_ip=5, window=60):
    return LoginAttemptLimiter(per_pair, per_ip, window, clock=clock)


def test_pair_is_blocked_after_the_limit_and_released_by_the_window():
    clock = FakeClock()
    limiter = _limiter(clock)
    for _ in range(2):
        limiter.record_failure("1.2.3.4", "a@example.com")
        clock.now += 1
    assert limiter.blocked_for("1.2.3.4", "a@example.com") is None
    limiter.record_failure("1.2.3.4", "A@Example.com ")  # same e-mail, normalised
    wait = limiter.blocked_for("1.2.3.4", "a@example.com")
    assert wait is not None and 1 <= wait <= 60
    # Another e-mail from the same IP is still allowed (below the IP limit).
    assert limiter.blocked_for("1.2.3.4", "b@example.com") is None
    # The same e-mail from another IP is not blocked by this pair.
    assert limiter.blocked_for("5.6.7.8", "a@example.com") is None
    clock.now += 61
    assert limiter.blocked_for("1.2.3.4", "a@example.com") is None


def test_ip_limit_applies_across_emails():
    clock = FakeClock()
    limiter = _limiter(clock, per_pair=100, per_ip=5)
    for i in range(5):
        limiter.record_failure("9.9.9.9", f"user{i}@example.com")
    assert limiter.blocked_for("9.9.9.9", "new@example.com") is not None
    assert limiter.blocked_for("8.8.8.8", "new@example.com") is None


def test_reset_clears_only_the_pair():
    clock = FakeClock()
    limiter = _limiter(clock, per_pair=2, per_ip=3)
    limiter.record_failure("1.1.1.1", "a@example.com")
    limiter.record_failure("1.1.1.1", "a@example.com")
    assert limiter.blocked_for("1.1.1.1", "a@example.com") is not None
    limiter.reset("1.1.1.1", "a@example.com")
    assert limiter.blocked_for("1.1.1.1", "a@example.com") is None
    limiter.record_failure("1.1.1.1", "b@example.com")
    # IP counter kept the two earlier failures: 3 >= per-IP limit.
    assert limiter.blocked_for("1.1.1.1", "c@example.com") is not None


def test_zero_disables_limits():
    clock = FakeClock()
    limiter = LoginAttemptLimiter(0, 0, 60, clock=clock)
    for _ in range(100):
        limiter.record_failure("1.1.1.1", "a@example.com")
    assert limiter.blocked_for("1.1.1.1", "a@example.com") is None
    disabled = LoginAttemptLimiter(3, 3, 0, clock=clock)
    for _ in range(10):
        disabled.record_failure("1.1.1.1", "a@example.com")
    assert disabled.blocked_for("1.1.1.1", "a@example.com") is None
