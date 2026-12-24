"""Lightweight demo sessions and role checks.

Demo accounts are synthetic and have no passwords. A signed token carries the
user name and role. Production can replace the demo login with SSO and keep
the same role dependencies on the API routes.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from fastapi import HTTPException, Request

from .config import get_settings

DEMO_USERS: dict[str, dict] = {
    "coordinator": {
        "key": "coordinator",
        "name": "Alex Rivera",
        "role": "coordinator",
        "title": "Study Coordinator",
    },
    "reviewer": {
        "key": "reviewer",
        "name": "Dr. Maya Chen",
        "role": "reviewer",
        "title": "Principal Reviewer",
    },
}

# One random key per API process. Restarting the API signs everyone out.
_SIGNING_KEY = secrets.token_bytes(32)


def list_demo_users() -> list[dict]:
    """Return the seeded synthetic accounts for the login screen."""
    return [dict(user) for user in DEMO_USERS.values()]


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def create_token(user_key: str) -> str:
    """Create a signed session token for a demo user."""
    user = DEMO_USERS[user_key]
    expires = int(time.time()) + get_settings().auth_token_hours * 3600
    payload = _b64(
        json.dumps(
            {"key": user["key"], "name": user["name"], "role": user["role"], "exp": expires},
            separators=(",", ":"),
        ).encode("utf-8")
    )
    signature = _b64(hmac.new(_SIGNING_KEY, payload.encode("ascii"), hashlib.sha256).digest())
    return f"{payload}.{signature}"


def decode_token(token: str) -> dict | None:
    """Check the signature and expiry, then return the user info."""
    try:
        payload, signature = token.split(".", 1)
        expected = _b64(hmac.new(_SIGNING_KEY, payload.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            return None
        data = json.loads(_unb64(payload))
        if int(data.get("exp", 0)) < int(time.time()):
            return None
        if data.get("key") not in DEMO_USERS:
            return None
        user = DEMO_USERS[data["key"]]
        return dict(user)
    except (ValueError, TypeError, json.JSONDecodeError):
        return None


def current_user(request: Request) -> dict | None:
    """Read the bearer token from a request. Returns None when it is missing."""
    header = request.headers.get("Authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    return decode_token(header[7:].strip())


def require_user(request: Request) -> dict:
    """Any signed-in demo role can call the route."""
    user = current_user(request)
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in to make changes. Use one of the demo accounts.")
    return user


def require_role(*roles: str):
    """Require one of the given roles for a write route."""
    allowed = set(roles)

    def dependency(request: Request) -> dict:
        user = require_user(request)
        if user["role"] not in allowed:
            raise HTTPException(
                status_code=403,
                detail=f"This action needs a {' or '.join(sorted(allowed))} role. You are signed in as {user['role']}.",
            )
        return user

    return dependency
