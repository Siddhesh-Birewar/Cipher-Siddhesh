"""Simple sliding-window in-memory rate limiter per Telegram chat."""

import time
from collections import defaultdict, deque


class SlidingWindowRateLimiter:
    """Limits requests per key within a 60-second sliding window."""

    def __init__(self, max_per_minute: int = 30) -> None:
        self._max_per_minute = max(1, max_per_minute)
        self._events: dict[int, deque[float]] = defaultdict(deque)

    def allow(self, key: int) -> bool:
        now = time.monotonic()
        cutoff = now - 60.0
        bucket = self._events[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self._max_per_minute:
            return False
        bucket.append(now)
        return True
