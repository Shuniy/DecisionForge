from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pytest

from app.usage import UsageLimitExceeded, UsageLimiter


def test_sliding_windows_and_atomic_reservations():
    limiter = UsageLimiter("limit", "Limit reached", (1, 60), (2, 86400))

    with patch("app.usage.monotonic", return_value=0):
        limiter.acquire()
        with pytest.raises(UsageLimitExceeded) as exc:
            limiter.acquire()
        assert exc.value.retry_after == 60

    with patch("app.usage.monotonic", return_value=60):
        limiter.acquire()

    with patch("app.usage.monotonic", return_value=120):
        with pytest.raises(UsageLimitExceeded) as exc:
            limiter.acquire()
        assert exc.value.retry_after == 86280

    with patch("app.usage.monotonic", return_value=86400):
        limiter.acquire()


def test_concurrent_requests_share_the_limit():
    limiter = UsageLimiter("limit", "Limit reached", (3, 60))

    def try_acquire():
        try:
            limiter.acquire()
            return True
        except UsageLimitExceeded:
            return False

    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(lambda _: try_acquire(), range(10)))

    assert sum(results) == 3
