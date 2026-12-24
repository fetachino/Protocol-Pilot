"""AWS Lambda event logger for ProtocolPilot audit events.

This small handler works with an event payload such as an SQS batch or a
direct test event. Each record is logged as one JSON line so CloudWatch Logs
can keep an extra copy of audit events. It never stores or prints secrets.

Example test event:
    {"Records": [{"body": "{\"type\": \"audit_event\", \"action\": \"protocol_uploaded\"}"}]}
"""

from __future__ import annotations

import json
import logging

logger = logging.getLogger("protocolpilot.lambda")
logger.setLevel(logging.INFO)


def _parse_record(record: dict) -> dict:
    """Read one queue record. Returns a simple dict even for bad input."""
    body = record.get("body", record)
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError:
            return {"type": "unparsed_event", "raw": body[:500]}
    if not isinstance(body, dict):
        return {"type": "unexpected_event", "value": str(body)[:500]}
    return body


def handler(event: dict, context: object | None = None) -> dict:
    """Log every record in the event and return how many were handled."""
    records = event.get("Records") if isinstance(event, dict) else None
    if not isinstance(records, list):
        records = [event if isinstance(event, dict) else {"value": str(event)}]
    handled = 0
    for record in records:
        payload = _parse_record(record if isinstance(record, dict) else {"value": record})
        logger.info(json.dumps({"source": "protocolpilot_event_worker", "event": payload}, default=str))
        handled += 1
    return {"handled": handled}
