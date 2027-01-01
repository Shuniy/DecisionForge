from collections import deque
from math import ceil
from threading import Lock
from time import monotonic


class UsageLimitExceeded(Exception):

    def __init__(self, code: str, detail: str, retry_after: int):
        self.code = code
        self.retry_after = retry_after
        super().__init__(detail)


class UsageLimiter:
    """Thread-safe sliding-window limits for one backend process."""

    def __init__(
        self,
        code: str,
        detail: str,
        *limits: tuple[int, int]
    ):
        if any(count <= 0 or seconds <= 0 for count, seconds in limits):
            raise ValueError("Usage limits must be positive")

        self.code = code
        self.detail = detail
        self.windows = [
            (count, seconds, deque()) for count, seconds in limits
        ]
        self.lock = Lock()

    def acquire(self) -> None:
        with self.lock:
            now = monotonic()
            retry_after = 0

            for count, seconds, timestamps in self.windows:
                while timestamps and timestamps[0] <= now - seconds:
                    timestamps.popleft()

                if len(timestamps) >= count:
                    retry_after = max(
                        retry_after, ceil(timestamps[0] + seconds - now)
                    )

            if retry_after:
                raise UsageLimitExceeded(
                    self.code, self.detail, retry_after
                )

            for _, _, timestamps in self.windows:
                timestamps.append(now)
