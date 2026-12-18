import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('farmer', 'owner', 'expert', 'admin')",
            name="ck_users_role",
        ),
        CheckConstraint(
            "account_status IN ('pending', 'active', 'suspended', 'closed')",
            name="ck_users_account_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone_number: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    email: Mapped[str | None] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="farmer")
    account_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    is_phone_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    farmer_profile: Mapped["FarmerProfile | None"] = relationship(back_populates="user", uselist=False)
    owner_profile: Mapped["OwnerProfile | None"] = relationship(back_populates="user", uselist=False, foreign_keys="OwnerProfile.user_id")
    expert_profile: Mapped["AgriculturalExpertProfile | None"] = relationship(back_populates="user", uselist=False, foreign_keys="AgriculturalExpertProfile.user_id")
    plots: Mapped[list["Plot"]] = relationship(back_populates="farmer", cascade="all, delete-orphan")


class FarmerProfile(Base):
    __tablename__ = "farmer_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    preferred_language: Mapped[str] = mapped_column(String(10), nullable=False, default="te")
    consent_to_terms_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user: Mapped[User] = relationship(back_populates="farmer_profile")


class OwnerProfile(Base):
    __tablename__ = "owner_profiles"
    __table_args__ = (
        CheckConstraint(
            "owner_type IN ('individual', 'business', 'cooperative')",
            name="ck_owner_profiles_owner_type",
        ),
        CheckConstraint(
            "verification_status IN ('pending', 'verified', 'rejected', 'expired', 'revoked')",
            name="ck_owner_profiles_verification_status",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    business_name: Mapped[str | None] = mapped_column(String(160))
    preferred_language: Mapped[str] = mapped_column(String(10), nullable=False, default="te")
    consent_to_terms_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    owner_type: Mapped[str] = mapped_column(String(20), nullable=False, default="individual")
    registration_reference: Mapped[str | None] = mapped_column(String(100))
    service_village: Mapped[str | None] = mapped_column(String(120))
    service_mandal: Mapped[str | None] = mapped_column(String(120))
    service_district: Mapped[str | None] = mapped_column(String(120))
    service_state: Mapped[str | None] = mapped_column(String(120))
    verification_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    verification_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verification_note: Mapped[str | None] = mapped_column(String(500))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    user: Mapped[User] = relationship(back_populates="owner_profile", foreign_keys=[user_id])


class AgriculturalExpertProfile(Base):
    __tablename__ = "expert_profiles"
    __table_args__ = (
        CheckConstraint(
            "verification_status IN ('pending', 'verified', 'rejected', 'expired', 'revoked')",
            name="ck_expert_profiles_verification_status",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    specialization: Mapped[str | None] = mapped_column(String(160))
    qualification: Mapped[str | None] = mapped_column(String(200))
    institution: Mapped[str | None] = mapped_column(String(160))
    professional_registration_number: Mapped[str | None] = mapped_column(String(100))
    service_district: Mapped[str | None] = mapped_column(String(120))
    service_state: Mapped[str | None] = mapped_column(String(120))
    preferred_language: Mapped[str] = mapped_column(String(10), nullable=False, default="te")
    consent_to_terms_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verification_note: Mapped[str | None] = mapped_column(String(500))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    verification_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    verification_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user: Mapped[User] = relationship(back_populates="expert_profile", foreign_keys=[user_id])
