"""Redis event queue worker.

Start with: python -m app.worker
It reads audit and request events from the Redis list and writes structured
logs. If REDIS_URL is not set, events stay inline in the API process.
"""

from __future__ import annotations

import json
import logging
import os
import signal
import sys
import time

from .logging_setup import configure_logging
from .queue import QUEUE_NAME

logger = logging.getLogger("protocolpilot.worker")


def run_worker(redis_url: str | None = None, max_events: int | None = None) -> int:
    """Consume events from Redis. Returns the number of events handled."""
    import redis

    url = redis_url or os.getenv("REDIS_URL")
    if not url:
        logger.warning("worker_no_redis_url", extra={"detail": "REDIS_URL is not set. Worker will exit."})
        return 0
    client = redis.from_url(url, decode_responses=True)
    handled = 0
    stop = {"flag": False}

    def _stop(*_args):
        stop["flag"] = True

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _stop)
        except (ValueError, OSError):  # pragma: no cover - not in main thread
            pass

    logger.info("worker_started", extra={"queue": QUEUE_NAME})
    while not stop["flag"]:
        item = client.brpop(QUEUE_NAME, timeout=2)
        if not item:
            if max_events is not None and handled >= max_events:
                break
            continue
        _, payload = item
        try:
            event = json.loads(payload)
        except json.JSONDecodeError:
            logger.warning("worker_bad_payload", extra={"payload": payload[:200]})
            continue
        logger.info("queue_event", extra={"queue_event": event})
        handled += 1
        if max_events is not None and handled >= max_events:
            break
    logger.info("worker_stopped", extra={"handled": handled})
    return handled


def main() -> None:
    configure_logging()
    max_events = None
    if "--once" in sys.argv:
        max_events = 1
    try:
        run_worker(max_events=max_events)
    except Exception as exc:  # pragma: no cover - network path
        logger.error("worker_failed", extra={"error": str(exc)})
        time.sleep(1)
        raise


if __name__ == "__main__":
    main()
