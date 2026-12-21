from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, model_validator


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
