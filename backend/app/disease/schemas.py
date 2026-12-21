from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DiseaseReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    crop_cycle_id: UUID
    crop_name: str
    farmer_notes: str | None
    consent_to_expert_review: bool
    expert_guidance: str | None
    expert_name: str | None
    expert_reviewed_at: datetime | None
    status: Literal["submitted", "under_review", "resolved", "closed"]
    ai_status: Literal["not_configured", "queued", "completed", "uncertain", "failed"]
    ai_prediction: str | None
    ai_confidence: Decimal | None
    image_available: bool
    created_at: datetime


class ExpertConsentUpdateRequest(BaseModel):
    consent_to_expert_review: bool
