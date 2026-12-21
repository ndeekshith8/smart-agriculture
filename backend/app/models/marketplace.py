import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint, Date, DateTime, ForeignKey, Index, Numeric,
    String, Text, UniqueConstraint, Uuid, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class EquipmentListing(Base):
    __tablename__ = "equipment_listings"
    __table_args__ = (
        CheckConstraint(
            "category IN ('tractor', 'rotavator', 'tiller', 'cultivator', 'seed_drill', "
            "'sprayer', 'harvester', 'plough', 'trailer', 'other')",
            name="ck_equipment_listings_category",
        ),
        CheckConstraint(
            "price_unit IN ('hour', 'acre', 'day', 'trip')",
            name="ck_equipment_listings_price_unit",
        ),
        CheckConstraint("price_amount > 0", name="ck_equipment_listings_price_positive"),
        CheckConstraint(
            "status IN ('active', 'paused', 'unavailable')",
            name="ck_equipment_listings_status",
        ),
        Index(
            "ix_equipment_listings_search",
            "status", "category", "service_district", "service_state",
        ),
        Index("ix_equipment_listings_owner_created", "owner_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    price_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    price_unit: Mapped[str] = mapped_column(String(12), nullable=False)
    condition: Mapped[str | None] = mapped_column(String(40))
    service_village: Mapped[str] = mapped_column(String(120), nullable=False)
    service_mandal: Mapped[str] = mapped_column(String(120), nullable=False)
    service_district: Mapped[str] = mapped_column(String(120), nullable=False)
    service_state: Mapped[str] = mapped_column(String(120), nullable=False)
    load_capacity_kg: Mapped[int | None] = mapped_column()
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    owner = relationship("User")
    bookings: Mapped[list["EquipmentBooking"]] = relationship(
        back_populates="listing", cascade="all, delete-orphan"
    )


class EquipmentBooking(Base):
    __tablename__ = "equipment_bookings"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested', 'accepted', 'rejected', 'cancelled', 'completed')",
            name="ck_equipment_bookings_status",
        ),
        CheckConstraint("end_date >= start_date", name="ck_equipment_bookings_date_order"),
        UniqueConstraint("farmer_id", "idempotency_key", name="uq_equipment_booking_farmer_idempotency"),
        Index(
            "ix_equipment_bookings_listing_dates",
            "listing_id", "status", "start_date", "end_date",
        ),
        Index("ix_equipment_bookings_farmer_created", "farmer_id", "created_at"),
        Index("ix_equipment_bookings_owner_created", "owner_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("equipment_listings.id", ondelete="CASCADE"), nullable=False
    )
    farmer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(80), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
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

    listing: Mapped[EquipmentListing] = relationship(back_populates="bookings")
    farmer = relationship("User", foreign_keys=[farmer_id])
    owner = relationship("User", foreign_keys=[owner_id])
