from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator


class MarketPriceCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    crop_name: str = Field(min_length=2, max_length=100)
    variety: str | None = Field(default=None, max_length=120)
    grade: str | None = Field(default=None, max_length=80)
    market_name: str = Field(min_length=2, max_length=160)
    district: str = Field(min_length=2, max_length=120)
    state: str = Field(min_length=2, max_length=120)
    min_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    max_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    modal_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    price_unit: Literal["quintal"] = "quintal"
    published_on: date
    source_name: Literal["AGMARKNET", "eNAM", "other"]
    source_url: HttpUrl | None = None
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_prices(self):
        if self.published_on > date.today():
            raise ValueError("Market price date cannot be in the future.")
        if not self.min_price <= self.modal_price <= self.max_price:
            raise ValueError("Modal price must be between the minimum and maximum prices.")
        return self


class MarketPriceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    crop_name: str
    variety: str | None
    grade: str | None
    market_name: str
    district: str
    state: str
    min_price: Decimal
    max_price: Decimal
    modal_price: Decimal
    price_unit: Literal["quintal"]
    published_on: date
    source_name: Literal["AGMARKNET", "eNAM", "other"]
    source_url: str | None
    is_stale: bool


class ProfitEstimateRequest(BaseModel):
    crop_name: str = Field(min_length=2, max_length=100)
    quantity_quintals: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    selling_price_per_quintal: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    transport_cost: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    loading_unloading_cost: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    mandi_fees: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    weighing_cost: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    toll_cost: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    spoilage_cost: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    other_costs: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)


class ProfitEstimateResponse(BaseModel):
    crop_name: str
    quantity_quintals: Decimal
    selling_price_per_quintal: Decimal
    gross_revenue: Decimal
    transport_cost: Decimal
    loading_unloading_cost: Decimal
    mandi_fees: Decimal
    weighing_cost: Decimal
    toll_cost: Decimal
    spoilage_cost: Decimal
    other_costs: Decimal
    total_costs: Decimal
    estimated_net_profit: Decimal
    breakeven_price_per_quintal: Decimal
    currency: Literal["INR"] = "INR"
    estimate_note: str
