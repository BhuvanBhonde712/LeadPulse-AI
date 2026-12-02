"""Pydantic request/response schemas and server-side input validation."""

from __future__ import annotations

import re
from typing import List, Optional

from pydantic import BaseModel, Field

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,20}$")
ALLOWED_STATUSES = {"new", "contacted", "qualified", "closed"}


class ChatHistoryItem(BaseModel):
    role: str = Field(..., min_length=1, max_length=20)
    content: str = Field(..., min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1500)
    session_id: str = Field(default="web-session", min_length=1, max_length=80)
    history: List[ChatHistoryItem] = Field(default_factory=list)


class LeadCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=160)
    phone: Optional[str] = Field(default="", max_length=25)
    company: Optional[str] = Field(default="", max_length=120)
    service_interest: str = Field(..., min_length=2, max_length=100)
    budget_range: Optional[str] = Field(default="Not specified", max_length=60)
    message: str = Field(..., min_length=0, max_length=2000)
    source: Optional[str] = Field(default="web_form", max_length=40)


class LeadStatusUpdateRequest(BaseModel):
    status: str = Field(..., min_length=2, max_length=20)


class AdminLoginRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=200)


def validate_lead_payload(payload: LeadCreateRequest) -> dict[str, str]:
    """Validate and normalize lead input cleanly across Pydantic v1 and v2."""
    errors: dict[str, str] = {}
    name = payload.full_name.strip()
    email = payload.email.strip().lower()
    phone = (payload.phone or "").strip()
    message = payload.message.strip()

    if len(name) < 2:
        errors["full_name"] = "Please enter your full name (at least 2 characters)."
    if not EMAIL_RE.match(email):
        errors["email"] = "Please provide a valid email address."
    if phone and not PHONE_RE.match(phone):
        errors["phone"] = "Phone number should contain 7–20 digits or standard separators (+, -, spaces)."
    if len(message) < 10:
        errors["message"] = "Please share a short description of your goal (at least 10 characters)."

    return errors
