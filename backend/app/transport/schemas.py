from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

VehicleType = Literal["tractor_trolley", "pickup", "mini_truck", "truck", "other"]
PriceUnit = Literal["trip", "tonne"]
ListingStatus = Literal["active", "paused", "unavailable"]
DocumentStatus = Literal["not_provided", "submitted", "verified", "rejected"]
BookingStatus = Literal["requested", "accepted", "rejected", "cancelled", "completed"]


class TransportListingCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    vehicle_type: VehicleType
    title: str = Field(min_length=3, max_length=140)
    description: str | None = Field(default=None, max_length=3000)
    price_amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    price_unit: PriceUnit
    load_capacity_kg: int = Field(gt=0, le=100000)
    service_village: str = Field(min_length=2, max_length=120)
    service_mandal: str = Field(min_length=2, max_length=120)
    service_district: str = Field(min_length=2, max_length=120)
    service_state: str = Field(min_length=2, max_length=120)
    registration_status: Literal["not_provided", "submitted"] = "not_provided"
    insurance_status: Literal["not_provided", "submitted"] = "not_provided"


class TransportListingUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=140)
    description: str | None = Field(default=None, max_length=3000)
    price_amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    price_unit: PriceUnit | None = None
    load_capacity_kg: int | None = Field(default=None, gt=0, le=100000)
    status: ListingStatus | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        for field in ("title", "price_amount", "price_unit", "load_capacity_kg", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be cleared.")
        return self


class TransportListingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    vehicle_type: VehicleType
    title: str
    description: str | None
    price_amount: Decimal
    price_unit: PriceUnit
    load_capacity_kg: int
    service_village: str
    service_mandal: str
    service_district: str
    service_state: str
    registration_status: DocumentStatus
    insurance_status: DocumentStatus
    status: ListingStatus
    created_at: datetime


class TransportBookingCreate(BaseModel):
    pickup_date: date
    pickup_village: str = Field(min_length=2, max_length=120)
    pickup_mandal: str = Field(min_length=2, max_length=120)
    pickup_district: str = Field(min_length=2, max_length=120)
    pickup_state: str = Field(min_length=2, max_length=120)
    destination_village: str = Field(min_length=2, max_length=120)
    destination_mandal: str = Field(min_length=2, max_length=120)
    destination_district: str = Field(min_length=2, max_length=120)
    destination_state: str = Field(min_length=2, max_length=120)
    load_description: str = Field(min_length=2, max_length=200)
    load_weight_kg: int = Field(gt=0, le=100000)
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_pickup_date(self):
        if self.pickup_date < date.today():
            raise ValueError("Pickup date cannot be in the past.")
        return self


class TransportBookingDecision(BaseModel):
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


class TransportBookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    listing_id: UUID
    farmer_id: UUID
    owner_id: UUID
    pickup_date: date
    pickup_village: str
    pickup_mandal: str
    pickup_district: str
    pickup_state: str
    destination_village: str
    destination_mandal: str
    destination_district: str
    destination_state: str
    load_description: str
    load_weight_kg: int
    price_amount_snapshot: Decimal
    price_unit_snapshot: PriceUnit
    estimated_charge: Decimal
    notes: str | None
    status: BookingStatus
    decision_note: str | None
    farmer_contact_consent: bool = False
    owner_contact_consent: bool = False
    created_at: datetime
    listing_title: str | None = None
