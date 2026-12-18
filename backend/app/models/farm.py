import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Plot(Base):
    __tablename__ = "plots"
    __table_args__ = (
        CheckConstraint(
            "soil_type IN ('red', 'black', 'sandy', 'red_sandy', 'clay', 'other')",
            name="ck_plots_soil_type",
        ),
        CheckConstraint(
            "water_source IN ('borewell', 'canal', 'rainwater', 'river', 'lake_pond', 'other')",
            name="ck_plots_water_source",
        ),
        Index("ix_plots_farmer_created", "farmer_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farmer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    plot_name: Mapped[str | None] = mapped_column(String(120))
    soil_type: Mapped[str] = mapped_column(String(20), nullable=False)
    water_source: Mapped[str] = mapped_column(String(20), nullable=False)
    village: Mapped[str] = mapped_column(String(120), nullable=False)
    mandal: Mapped[str] = mapped_column(String(120), nullable=False)
    district: Mapped[str] = mapped_column(String(120), nullable=False)
    state: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    farmer: Mapped["User"] = relationship(back_populates="plots")
    crop_cycles: Mapped[list["CropCycle"]] = relationship(back_populates="plot", cascade="all, delete-orphan")


class CropCycle(Base):
    __tablename__ = "crop_cycles"
    __table_args__ = (
        CheckConstraint(
            "season IN ('kharif', 'rabi', 'zaid', 'perennial', 'other')",
            name="ck_crop_cycles_season",
        ),
        CheckConstraint(
            "status IN ('planned', 'active', 'harvested', 'cancelled')",
            name="ck_crop_cycles_status",
        ),
        CheckConstraint(
            "expected_harvest_date IS NULL OR expected_harvest_date >= cultivation_date",
            name="ck_crop_cycles_harvest_after_start",
        ),
        Index("ix_crop_cycles_plot_status", "plot_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    plot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("plots.id", ondelete="CASCADE"), nullable=False
    )
    crop_name: Mapped[str] = mapped_column(String(100), nullable=False)
    variety: Mapped[str | None] = mapped_column(String(120))
    season: Mapped[str] = mapped_column(String(20), nullable=False, default="other")
    cultivation_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_harvest_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="planned")
    notes: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    plot: Mapped[Plot] = relationship(back_populates="crop_cycles")
