from datetime import date, datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator

SoilType = Literal["red", "black", "sandy", "red_sandy", "clay", "other"]
WaterSource = Literal["borewell", "canal", "rainwater", "river", "lake_pond", "other"]
Season = Literal["kharif", "rabi", "zaid", "perennial", "other"]
CropStatus = Literal["planned", "active", "harvested", "cancelled"]

class PlotCreate(BaseModel):
    soil_type: SoilType
    water_source: WaterSource
    village: str = Field(min_length=2, max_length=120)
    mandal: str = Field(min_length=2, max_length=120)
    district: str = Field(min_length=2, max_length=120)
    state: str = Field(min_length=2, max_length=120)

class PlotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    soil_type: SoilType
    water_source: WaterSource
    village: str
    mandal: str
    district: str
    state: str
    created_at: datetime

class CropCycleCreate(BaseModel):
    crop_name: str = Field(min_length=2, max_length=100)
    variety: str | None = Field(default=None, max_length=120)
    season: Season = "other"
    cultivation_date: date = Field(default_factory=date.today)
    expected_harvest_date: date | None = None
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def check_dates(self):
        if self.expected_harvest_date and self.expected_harvest_date < self.cultivation_date:
            raise ValueError("Expected harvest date cannot be before cultivation date.")
        return self

class CropCycleUpdate(BaseModel):
    variety: str | None = Field(default=None, max_length=120)
    expected_harvest_date: date | None = None
    status: CropStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        return self

class CropCycleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    plot_id: UUID
    crop_name: str
    variety: str | None
    season: Season
    cultivation_date: date
    expected_harvest_date: date | None
    status: CropStatus
    notes: str | None
    created_at: datetime
