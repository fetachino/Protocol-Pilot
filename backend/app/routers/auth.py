"""Demo session login endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ..auth import DEMO_USERS, create_token, list_demo_users, require_user
from ..schemas import LoginRequest

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/users")
def get_demo_users() -> dict:
    """List the seeded synthetic demo accounts."""
    return {"demo_accounts": list_demo_users(), "note": "Synthetic demo accounts. No real users or patient data."}


@router.post("/login")
def login(body: LoginRequest) -> dict:
    """Start a demo session for one of the seeded roles."""
    if body.user_key not in DEMO_USERS:
        raise HTTPException(status_code=401, detail="Unknown demo account. Choose coordinator or reviewer.")
    user = dict(DEMO_USERS[body.user_key])
    return {"token": create_token(user["key"]), "user": user}


@router.get("/me")
def get_me(user: dict = Depends(require_user)) -> dict:
    """Return the signed-in demo user."""
    return {"user": user}
