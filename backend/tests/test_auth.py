"""Demo session login, role gates, and rate limit tests."""

from __future__ import annotations

from app.config import get_settings
from app.rate_limit import limiter

from .conftest import pdf_bytes


def test_demo_login_users_and_me(client):
    users = client.get("/api/auth/users")
    assert users.status_code == 200
    accounts = users.json()["demo_accounts"]
    assert {account["key"] for account in accounts} == {"coordinator", "reviewer"}

    bad = client.post("/api/auth/login", json={"user_key": "nobody"})
    assert bad.status_code == 401

    login = client.post("/api/auth/login", json={"user_key": "reviewer"})
    assert login.status_code == 200
    body = login.json()
    assert body["user"]["name"] == "Dr. Maya Chen"
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['token']}"})
    assert me.status_code == 200
    assert me.json()["user"]["role"] == "reviewer"

    missing = client.get("/api/auth/me", headers={"Authorization": ""})
    assert missing.status_code == 401


def test_writes_need_login_and_the_right_role(client, reviewer_headers):
    no_auth = client.post(
        "/api/protocols/upload",
        files={"file": ("HT-402_v1.0.pdf", pdf_bytes("HT-402_v1.0.pdf"), "application/pdf")},
        headers={"Authorization": ""},
    )
    assert no_auth.status_code == 401

    coordinator_review = client.post(
        "/api/reviews/999999/resolve",
        json={"decision": "accept", "reviewer": "Dr. Maya Chen"},
    )
    assert coordinator_review.status_code == 403

    reviewer_review = client.post(
        "/api/reviews/999999/resolve",
        json={"decision": "accept", "reviewer": "Dr. Maya Chen"},
        headers=reviewer_headers,
    )
    assert reviewer_review.status_code == 404

    bad_token = client.post(
        "/api/protocols/upload",
        files={"file": ("HT-402_v1.0.pdf", pdf_bytes("HT-402_v1.0.pdf"), "application/pdf")},
        headers={"Authorization": "Bearer not-a-real-token"},
    )
    assert bad_token.status_code == 401


def test_rate_limit_returns_429_with_retry_after(client):
    settings = get_settings()
    previous = settings.rate_limit_per_minute
    limiter.clear()
    settings.rate_limit_per_minute = 2
    try:
        first = client.get("/api/auth/users")
        second = client.get("/api/auth/users")
        third = client.get("/api/auth/users")
        assert first.status_code == 200
        assert second.status_code == 200
        assert third.status_code == 429
        assert third.headers.get("Retry-After")
        assert third.headers.get("X-RateLimit-Remaining") == "0"
        assert "Too many requests" in third.json()["detail"]
    finally:
        settings.rate_limit_per_minute = previous
        limiter.clear()
