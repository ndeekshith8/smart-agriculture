from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, model_validator

from app.auth.schemas import RegisterRequest


class ExpertRegisterRequest(RegisterRequest):
    specialization: str = Field(min_length=2, max_length=160)
    qualification: str = Field(min_length=2, max_length=200)
    institution: str | None = Field(default=None, max_length=160)
    professional_registration_number: str | None = Field(default=None, max_length=100)
    service_district: str | None = Field(default=None, max_length=120)
    service_state: str | None = Field(default=None, max_length=120)


class ExpertApplicationResponse(BaseModel):
    user_id: UUID
    account_status: Literal["pending"]
    verification_status: Literal["pending"]
    message: str


class ExpertApplicationStatusResponse(BaseModel):
    user_id: UUID
    account_status: str
    verification_status: Literal["pending", "verified", "rejected", "expired", "revoked"]
    reviewed_at: datetime | None
    verification_expires_at: datetime | None
    verification_note: str | None
    message: str


class ExpertApplicationAdminResponse(BaseModel):
    expert_id: UUID
    full_name: str
    phone_number: str | None
    email: EmailStr | None
    specialization: str | None
    qualification: str | None
    institution: str | None
    professional_registration_number: str | None
    service_district: str | None
    service_state: str | None
    verification_status: Literal["pending", "verified", "rejected", "expired", "revoked"]
    created_at: datetime


class ExpertApplicationDecision(BaseModel):
    decision: Literal["approve", "reject"]
    credentials_reviewed: bool = False
    expires_on: date | None = None
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_approval(self):
        if self.decision == "approve":
            if not self.credentials_reviewed:
                raise ValueError("Confirm that original expert credentials have been reviewed before approval.")
            if self.expires_on is None:
                raise ValueError("Set an expiry date when approving an expert.")
            if self.expires_on <= date.today():
                raise ValueError("Verification expiry must be a future date.")
        return self


class AssignExpertRequest(BaseModel):
    expert_id: UUID


class ExpertCaseReviewRequest(BaseModel):
    guidance: str = Field(min_length=20, max_length=2500)
    outcome: Literal["guidance_provided", "needs_follow_up"] = "guidance_provided"


class ExpertCaseResponse(BaseModel):
    report_id: UUID
    crop_cycle_id: UUID
    crop_name: str
    farmer_notes: str | None
    created_at: datetime
    report_status: Literal["submitted", "under_review", "resolved", "closed"]
    village: str
    district: str
    state: str
    image_available: bool
    expert_guidance: str | None = None
    expert_reviewed_at: datetime | None = None


class AdminDiseaseReportResponse(BaseModel):
    report_id: UUID
    farmer_name: str
    crop_name: str
    farmer_notes: str | None
    created_at: datetime
    consent_to_expert_review: bool
    report_status: Literal["submitted", "under_review", "resolved", "closed"]
    assigned_expert_name: str | None
