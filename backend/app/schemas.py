"""Request body models used by the API routers."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    user_key: str = Field(min_length=2, max_length=60)


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    top_k: int = Field(default=4, ge=1, le=8)


class ScreenRequest(BaseModel):
    patient_ids: list[int] | None = None
    actor: str = Field(default="Study Coordinator", min_length=2, max_length=120)


class ResolveReviewRequest(BaseModel):
    decision: Literal["accept", "reject"]
    reviewer: str = Field(min_length=2, max_length=120)
    note: str = Field(default="", max_length=1000)


class ChecklistUpdateRequest(BaseModel):
    status: Literal["open", "done"]
    actor: str = Field(default="Site Coordinator", min_length=2, max_length=120)
