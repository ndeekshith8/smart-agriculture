import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint, Date, DateTime, ForeignKey, Index, Numeric,
    String, Text, UniqueConstraint, Uuid, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class TransportListing(Base):
    __tablename__ = "transport_listings"
    __table_args__ = (
        CheckConstraint(
            "vehicle_type IN ('tractor_trolley', 'pickup', 'mini_truck', 'truck', 'other')",
            name="ck_transport_listings_vehicle_type",
        ),
        CheckConstraint(
            "price_unit IN ('trip', 'tonne')",
            name="ck_transport_listings_price_unit",
        ),
        CheckConstraint("price_amount > 0", name="ck_transport_listings_price_positive"),
        CheckConstraint("load_capacity_kg > 0", name="ck_transport_listings_capacity_positive"),
        CheckConstraint(
            "registration_status IN ('not_provided', 'submitted', 'verified', 'rejected')",
            name="ck_transport_listings_registration_status",
        ),
        CheckConstraint(
            "insurance_status IN ('not_provided', 'submitted', 'verified', 'rejected')",
            name="ck_transport_listings_insurance_status",
        ),
        CheckConstraint(
            "status IN ('active', 'paused', 'unavailable')",
            name="ck_transport_listings_status",
        ),
        Index(
            "ix_transport_listings_search",
            "status", "vehicle_type", "service_district", "service_state",
        ),
        Index("ix_transport_listings_owner_created", "owner_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    vehicle_type: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    price_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    price_unit: Mapped[str] = mapped_column(String(12), nullable=False)
    load_capacity_kg: Mapped[int] = mapped_column(nullable=False)
    service_village: Mapped[str] = mapped_column(String(120), nullable=False)
    service_mandal: Mapped[str] = mapped_column(String(120), nullable=False)
    service_district: Mapped[str] = mapped_column(String(120), nullable=False)
    service_state: Mapped[str] = mapped_column(String(120), nullable=False)
    registration_status: Mapped[str] = mapped_column(String(20), nullable=False, default="not_provided")
    insurance_status: Mapped[str] = mapped_column(String(20), nullable=False, default="not_provided")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    owner = relationship("User")
    bookings: Mapped[list["TransportBooking"]] = relationship(
        back_populates="listing", cascade="all, delete-orphan"
    )


class TransportBooking(Base):
    __tablename__ = "transport_bookings"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested', 'accepted', 'rejected', 'cancelled', 'completed')",
            name="ck_transport_bookings_status",
        ),
        CheckConstraint("load_weight_kg > 0", name="ck_transport_bookings_load_positive"),
        UniqueConstraint("farmer_id", "idempotency_key", name="uq_transport_booking_farmer_idempotency"),
        Index(
            "ix_transport_bookings_listing_date",
            "listing_id", "status", "pickup_date",
        ),
        Index("ix_transport_bookings_farmer_created", "farmer_id", "created_at"),
        Index("ix_transport_bookings_owner_created", "owner_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("transport_listings.id", ondelete="CASCADE"), nullable=False
    )
    farmer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(80), nullable=False)
    pickup_date: Mapped[date] = mapped_column(Date, nullable=False)
    pickup_village: Mapped[str] = mapped_column(String(120), nullable=False)
    pickup_mandal: Mapped[str] = mapped_column(String(120), nullable=False)
    pickup_district: Mapped[str] = mapped_column(String(120), nullable=False)
    pickup_state: Mapped[str] = mapped_column(String(120), nullable=False)
    destination_village: Mapped[str] = mapped_column(String(120), nullable=False)
    destination_mandal: Mapped[str] = mapped_column(String(120), nullable=False)
    destination_district: Mapped[str] = mapped_column(String(120), nullable=False)
    destination_state: Mapped[str] = mapped_column(String(120), nullable=False)
    load_description: Mapped[str] = mapped_column(String(200), nullable=False)
    load_weight_kg: Mapped[int] = mapped_column(nullable=False)
    price_amount_snapshot: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    price_unit_snapshot: Mapped[str] = mapped_column(String(12), nullable=False)
    estimated_charge: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    notes: Mapped[str | None] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="requested")
    decision_note: Mapped[str | None] = mapped_column(String(500))
    farmer_contact_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    owner_contact_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    listing: Mapped[TransportListing] = relationship(back_populates="bookings")
    farmer = relationship("User", foreign_keys=[farmer_id])
    owner = relationship("User", foreign_keys=[owner_id])
