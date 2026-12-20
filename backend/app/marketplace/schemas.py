from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

ListingCategory = Literal[
    "tractor", "rotavator", "tiller", "cultivator", "seed_drill",
    "sprayer", "harvester", "plough", "trailer", "other",
]
PriceUnit = Literal["hour", "acre", "day", "trip"]
ListingStatus = Literal["active", "paused", "unavailable"]
BookingStatus = Literal["requested", "accepted", "rejected", "cancelled", "completed"]


class ListingCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    category: ListingCategory
    title: str = Field(min_length=3, max_length=140)
    description: str | None = Field(default=None, max_length=3000)
    price_amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    price_unit: PriceUnit
    condition: str | None = Field(default=None, max_length=40)
    service_village: str = Field(min_length=2, max_length=120)
    service_mandal: str = Field(min_length=2, max_length=120)
    service_district: str = Field(min_length=2, max_length=120)
    service_state: str = Field(min_length=2, max_length=120)
    load_capacity_kg: int | None = Field(default=None, gt=0, le=100000)


class ListingUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=3, max_length=140)
    description: str | None = Field(default=None, max_length=3000)
    price_amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    price_unit: PriceUnit | None = None
    condition: str | None = Field(default=None, max_length=40)
    status: ListingStatus | None = None
    load_capacity_kg: int | None = Field(default=None, gt=0, le=100000)

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        for field in ("title", "price_amount", "price_unit", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be cleared.")
        return self


class ListingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    category: ListingCategory
    title: str
    description: str | None
    price_amount: Decimal
    price_unit: PriceUnit
    condition: str | None
    service_village: str
    service_mandal: str
    service_district: str
    service_state: str
    load_capacity_kg: int | None
    status: ListingStatus
    created_at: datetime


class BookingCreate(BaseModel):
    start_date: date
    end_date: date
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date cannot be before start date.")
        if self.start_date < date.today():
            raise ValueError("Booking start date cannot be in the past.")
        return self


class BookingDecision(BaseModel):
    decision: Literal["accept", "reject"]
    note: str | None = Field(default=None, max_length=500)



class ContactConsentUpdate(BaseModel):
    share_contact: bool


class ContactConsentResponse(BaseModel):
    own_consent: bool
    other_party_consent: bool
    contact_details_available: bool


class ContactParty(BaseModel):
    full_name: str
    phone_number: str


class BookingContactDetailsResponse(BaseModel):
    farmer: ContactParty
    owner: ContactParty


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    listing_id: UUID
    farmer_id: UUID
    owner_id: UUID
    start_date: date
    end_date: date
    notes: str | None
    status: BookingStatus
    decision_note: str | None
    farmer_contact_consent: bool = False
    owner_contact_consent: bool = False
    created_at: datetime
    listing_title: str | None = None
