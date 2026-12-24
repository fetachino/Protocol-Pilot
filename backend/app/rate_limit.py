"""Small in-memory rate limiter for public API routes."""

from __future__ import annotations

import threading
import time
from collections import deque


class SlidingWindowLimiter:
    """Limit requests per client key inside a rolling time window."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_seconds: float = 60.0) -> tuple[bool, int, int]:
        """Return (allowed, remaining, retry_after_seconds)."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] > window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                retry_after = max(1, int(window_seconds - (now - hits[0])) + 1)
                return False, 0, retry_after
            hits.append(now)
            return True, max(0, limit - len(hits)), 0

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = SlidingWindowLimiter()


def client_key(headers, client_host: str | None) -> str:
    """Use the tunnel or proxy client IP when it is present."""
    for name in ("cf-connecting-ip", "x-forwarded-for", "x-real-ip"):
        value = headers.get(name)
        if value:
            return value.split(",")[0].strip()
    return client_host or "unknown"
