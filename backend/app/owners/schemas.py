from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.auth.schemas import RegisterRequest


class OwnerRegisterRequest(RegisterRequest):
    phone_number: str = Field(min_length=8, max_length=16)
    business_name: str | None = Field(default=None, min_length=2, max_length=160)
    owner_type: Literal["individual", "business", "cooperative"] = "individual"
    registration_reference: str | None = Field(default=None, max_length=100)
    service_village: str = Field(min_length=2, max_length=120)
    service_mandal: str = Field(min_length=2, max_length=120)
    service_district: str = Field(min_length=2, max_length=120)
    service_state: str = Field(min_length=2, max_length=120)


class OwnerApplicationResponse(BaseModel):
    user_id: UUID
    account_status: Literal["pending", "active", "suspended"]
    verification_status: Literal["pending", "verified", "rejected", "expired", "revoked"]
    message: str


class OwnerApplicationStatusResponse(OwnerApplicationResponse):
    reviewed_at: datetime | None = None
    verification_expires_at: datetime | None = None
    verification_note: str | None = None
