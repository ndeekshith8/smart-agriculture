import uuid
from decimal import Decimal
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class DiseaseReport(Base):
    __tablename__ = "disease_reports"
    __table_args__ = (
        CheckConstraint(
            "status IN ('submitted', 'under_review', 'resolved', 'closed')",
            name="ck_disease_reports_status",
        ),
        CheckConstraint(
            "ai_status IN ('not_configured', 'queued', 'completed', 'uncertain', 'failed')",
            name="ck_disease_reports_ai_status",
        ),
        CheckConstraint(
            "ai_confidence IS NULL OR (ai_confidence >= 0 AND ai_confidence <= 1)",
            name="ck_disease_reports_ai_confidence",
        ),
        Index("ix_disease_reports_farmer_created", "farmer_id", "created_at"),
        Index("ix_disease_reports_cycle_created", "crop_cycle_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farmer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    crop_cycle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("crop_cycles.id", ondelete="CASCADE"), nullable=False
    )
    image_storage_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    image_mime_type: Mapped[str] = mapped_column(String(40), nullable=False, default="image/jpeg")
    farmer_notes: Mapped[str | None] = mapped_column(Text)
    consent_to_expert_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="submitted")
    ai_status: Mapped[str] = mapped_column(String(20), nullable=False, default="not_configured")
    ai_prediction: Mapped[str | None] = mapped_column(String(160))
    ai_confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    ai_model_version: Mapped[str | None] = mapped_column(String(80))
    expert_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    expert_notes: Mapped[str | None] = mapped_column(Text)
    expert_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
