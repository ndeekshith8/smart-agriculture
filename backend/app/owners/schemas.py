from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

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


class OwnerApplicationAdminResponse(BaseModel):
    owner_id: UUID
    full_name: str
    phone_number: str | None
    email: EmailStr | None
    business_name: str | None
    owner_type: Literal["individual", "business", "cooperative"]
    registration_reference: str | None
    service_village: str | None
    service_mandal: str | None
    service_district: str | None
    service_state: str | None
    verification_status: Literal["pending", "verified", "rejected", "expired", "revoked"]
    created_at: datetime


class OwnerApplicationDecision(BaseModel):
    decision: Literal["approve", "reject"]
    expires_on: date | None = None
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_approval(self):
        if self.decision == "approve":
            if self.expires_on is None:
                raise ValueError("Set an expiry date when approving an owner.")
            if self.expires_on <= date.today():
                raise ValueError("Verification expiry must be a future date.")
        return self
