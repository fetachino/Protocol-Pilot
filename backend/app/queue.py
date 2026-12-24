"""Redis event queue with an inline fallback for local demos and tests.

Audit and request events are pushed to a Redis list when REDIS_URL is set.
The worker module consumes the list and writes structured logs. Without
Redis, events stay inline and are already visible in stdout logs.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from .config import get_settings

logger = logging.getLogger("protocolpilot.queue")
QUEUE_NAME = "protocolpilot:events"


class EventQueue:
    """Small wrapper around a Redis list used as an event queue."""

    def __init__(self, redis_url: str | None) -> None:
        self.redis_url = redis_url
        self._client = None
        self._warned = False

    @property
    def mode(self) -> str:
        return "redis" if self.redis_url else "inline"

    def _get_client(self):
        if self._client is None and self.redis_url:
            import redis

            self._client = redis.from_url(
                self.redis_url,
                socket_connect_timeout=1,
                socket_timeout=1,
                decode_responses=True,
            )
        return self._client

    def publish(self, event: dict) -> str:
        """Push one event. Never raise: logging must not break a request."""
        payload = {"ts": datetime.now(timezone.utc).isoformat(), **event}
        if not self.redis_url:
            return "inline"
        try:
            self._get_client().lpush(QUEUE_NAME, json.dumps(payload, default=str))
            return "redis"
        except Exception as exc:
            if not self._warned:
                logger.warning("redis_queue_unavailable", extra={"error": str(exc)})
                self._warned = True
            return "inline"


_queue = EventQueue(get_settings().redis_url)


def get_event_queue() -> EventQueue:
    """Return the shared event queue."""
    return _queue
