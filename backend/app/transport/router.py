from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_roles
from app.audit import record_audit_event
from app.db import get_db
from app.models import OwnerProfile, TransportBooking, TransportListing, User
from app.transport.schemas import (
    ContactConsentUpdate, ContactConsentResponse, ContactParty, BookingContactDetailsResponse,
    TransportBookingCreate, TransportBookingDecision, TransportBookingResponse,
    TransportListingCreate, TransportListingResponse, TransportListingUpdate,
)

router = APIRouter(prefix="/transport", tags=["Farm transport"])


def _require_current_owner(db: Session, owner_id: UUID) -> None:
    profile = db.get(OwnerProfile, owner_id)
    expiry = profile.verification_expires_at if profile else None
    if expiry and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if (
        profile is None
        or profile.verification_status != "verified"
        or expiry is None
        or expiry <= datetime.now(timezone.utc)
    ):
        raise HTTPException(status_code=403, detail="A current verified owner account is required.")


def _booking_response(booking: TransportBooking) -> TransportBookingResponse:
    return TransportBookingResponse(
        id=booking.id,
        listing_id=booking.listing_id,
        farmer_id=booking.farmer_id,
        owner_id=booking.owner_id,
        pickup_date=booking.pickup_date,
        pickup_village=booking.pickup_village,
        pickup_mandal=booking.pickup_mandal,
        pickup_district=booking.pickup_district,
        pickup_state=booking.pickup_state,
        destination_village=booking.destination_village,
        destination_mandal=booking.destination_mandal,
        destination_district=booking.destination_district,
        destination_state=booking.destination_state,
        load_description=booking.load_description,
        load_weight_kg=booking.load_weight_kg,
        price_amount_snapshot=booking.price_amount_snapshot,
        price_unit_snapshot=booking.price_unit_snapshot,
        estimated_charge=booking.estimated_charge,
        notes=booking.notes,
        status=booking.status,
        decision_note=booking.decision_note,
        farmer_contact_consent=booking.farmer_contact_consent_at is not None,
        owner_contact_consent=booking.owner_contact_consent_at is not None,
        created_at=booking.created_at,
        listing_title=booking.listing.title if booking.listing else None,
    )


def _existing_request(
    db: Session,
    farmer_id: UUID,
    key: str,
    listing_id: UUID,
    payload: TransportBookingCreate,
) -> TransportBooking | None:
    existing = db.scalar(select(TransportBooking).where(
        TransportBooking.farmer_id == farmer_id,
        TransportBooking.idempotency_key == key,
    ))
    if existing is None:
        return None
    same_request = (
        existing.listing_id == listing_id
        and existing.pickup_date == payload.pickup_date
        and existing.pickup_village == payload.pickup_village
        and existing.pickup_mandal == payload.pickup_mandal
        and existing.pickup_district == payload.pickup_district
        and existing.pickup_state == payload.pickup_state
        and existing.destination_village == payload.destination_village
        and existing.destination_mandal == payload.destination_mandal
        and existing.destination_district == payload.destination_district
        and existing.destination_state == payload.destination_state
        and existing.load_description == payload.load_description
        and existing.load_weight_kg == payload.load_weight_kg
        and existing.notes == payload.notes
    )
    if not same_request:
        raise HTTPException(
            status_code=409,
            detail="This idempotency key was already used for a different transport request.",
        )
    return existing


@router.get("/listings", response_model=list[TransportListingResponse])
def search_transport(
    vehicle_type: str | None = None,
    district: str | None = Query(default=None, min_length=2, max_length=120),
    state: str | None = Query(default=None, min_length=2, max_length=120),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("farmer")),
):
    now = datetime.now(timezone.utc)
    query = (
        select(TransportListing)
        .join(User, TransportListing.owner_id == User.id)
        .join(OwnerProfile, OwnerProfile.user_id == User.id)
        .where(
            TransportListing.status == "active",
            User.account_status == "active",
            OwnerProfile.verification_status == "verified",
            OwnerProfile.verification_expires_at > now,
        )
    )
    if vehicle_type:
        query = query.where(TransportListing.vehicle_type == vehicle_type)
    if district:
        query = query.where(func.lower(TransportListing.service_district) == district.strip().lower())
    if state:
        query = query.where(func.lower(TransportListing.service_state) == state.strip().lower())
    return list(db.scalars(query.order_by(TransportListing.created_at.desc()).limit(100)).all())


@router.get("/listings/mine", response_model=list[TransportListingResponse])
def my_transport_listings(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner")),
):
    return list(db.scalars(select(TransportListing).where(
        TransportListing.owner_id == current_user.id
    ).order_by(TransportListing.created_at.desc())).all())


@router.post("/listings", response_model=TransportListingResponse, status_code=status.HTTP_201_CREATED)
def create_transport_listing(
    payload: TransportListingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner")),
):
    _require_current_owner(db, current_user.id)
    listing = TransportListing(owner_id=current_user.id, **payload.model_dump())
    db.add(listing)
    db.flush()
    record_audit_event(
        db, actor=current_user, action="transport_listing.created",
        resource_type="transport_listing", resource_id=listing.id,
        details={"decision": "created"},
    )
    db.commit()
    db.refresh(listing)
    return listing


@router.patch("/listings/{listing_id}", response_model=TransportListingResponse)
def update_transport_listing(
    listing_id: UUID,
    payload: TransportListingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner")),
):
    listing = db.scalar(select(TransportListing).where(
        TransportListing.id == listing_id,
        TransportListing.owner_id == current_user.id,
    ))
    if listing is None:
        raise HTTPException(status_code=404, detail="Transport listing not found.")
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("status") in {"paused", "unavailable"}:
        active_booking = db.scalar(select(TransportBooking.id).where(
            TransportBooking.listing_id == listing.id,
            TransportBooking.status == "accepted",
            TransportBooking.pickup_date >= date.today(),
        ).limit(1))
        if active_booking is not None:
            raise HTTPException(status_code=409, detail="This vehicle has an accepted transport booking.")
    previous_status = listing.status
    for field, value in changes.items():
        setattr(listing, field, value)
    record_audit_event(
        db, actor=current_user, action="transport_listing.updated",
        resource_type="transport_listing", resource_id=listing.id,
        details={"decision": "updated", "previous_status": previous_status, "new_status": listing.status},
    )
    db.commit()
    db.refresh(listing)
    return listing


@router.post(
    "/listings/{listing_id}/bookings",
    response_model=TransportBookingResponse,
    status_code=status.HTTP_201_CREATED,
)
def request_transport(
    listing_id: UUID,
    payload: TransportBookingCreate,
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=16, max_length=80),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("farmer")),
):
    db.scalar(select(User).where(User.id == current_user.id).with_for_update())
    existing = _existing_request(db, current_user.id, idempotency_key, listing_id, payload)
    if existing is not None:
        return _booking_response(existing)

    listing = db.scalar(select(TransportListing).where(
        TransportListing.id == listing_id
    ).with_for_update())
    if listing is None or listing.status != "active":
        raise HTTPException(status_code=404, detail="This transport vehicle is not available.")
    owner = db.get(User, listing.owner_id)
    if owner is None or owner.account_status != "active":
        raise HTTPException(status_code=404, detail="This transport vehicle is not available.")
    _require_current_owner(db, listing.owner_id)
    if listing.owner_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot request your own vehicle.")
    if payload.load_weight_kg > listing.load_capacity_kg:
        raise HTTPException(status_code=422, detail="The requested load exceeds this vehicle's capacity.")

    price_amount = Decimal(listing.price_amount)
    if listing.price_unit == "tonne":
        estimated_charge = (price_amount * Decimal(payload.load_weight_kg) / Decimal("1000")).quantize(
            Decimal("0.01")
        )
    else:
        estimated_charge = price_amount

    existing = _existing_request(db, current_user.id, idempotency_key, listing_id, payload)
    if existing is not None:
        return _booking_response(existing)

    booking = TransportBooking(
        listing_id=listing.id,
        farmer_id=current_user.id,
        owner_id=listing.owner_id,
        idempotency_key=idempotency_key,
        **payload.model_dump(),
        price_amount_snapshot=price_amount,
        price_unit_snapshot=listing.price_unit,
        estimated_charge=estimated_charge,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return _booking_response(booking)


@router.get("/bookings/mine", response_model=list[TransportBookingResponse])
def my_transport_bookings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == "farmer":
        query = select(TransportBooking).where(TransportBooking.farmer_id == current_user.id)
    elif current_user.role == "owner":
        query = select(TransportBooking).where(TransportBooking.owner_id == current_user.id)
    else:
        raise HTTPException(status_code=403, detail="Farmer or owner access is required.")
    bookings = db.scalars(query.order_by(TransportBooking.created_at.desc())).all()
    return [_booking_response(item) for item in bookings]




@router.put("/bookings/{booking_id}/contact-consent", response_model=ContactConsentResponse)
def update_booking_contact_consent(
    booking_id: UUID,
    payload: ContactConsentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    booking = db.scalar(select(TransportBooking).where(
        TransportBooking.id == booking_id,
    ).with_for_update())
    if booking is None or current_user.id not in {booking.farmer_id, booking.owner_id}:
        raise HTTPException(status_code=404, detail="Booking not found.")
    if booking.status != "accepted":
        raise HTTPException(status_code=409, detail="Contact sharing is available only for accepted bookings.")

    consent_at = datetime.now(timezone.utc) if payload.share_contact else None
    if current_user.id == booking.farmer_id:
        booking.farmer_contact_consent_at = consent_at
        own_consent = booking.farmer_contact_consent_at is not None
        other_consent = booking.owner_contact_consent_at is not None
    else:
        booking.owner_contact_consent_at = consent_at
        own_consent = booking.owner_contact_consent_at is not None
        other_consent = booking.farmer_contact_consent_at is not None

    record_audit_event(
        db, actor=current_user, action="transport_booking.contact_consent_updated",
        resource_type="transport_booking", resource_id=booking.id,
        details={"decision": "granted" if payload.share_contact else "revoked"},
    )
    db.commit()
    farmer = db.get(User, booking.farmer_id)
    owner = db.get(User, booking.owner_id)
    return ContactConsentResponse(
        own_consent=own_consent,
        other_party_consent=other_consent,
        contact_details_available=(
            booking.farmer_contact_consent_at is not None
            and booking.owner_contact_consent_at is not None
            and farmer is not None and bool(farmer.phone_number)
            and owner is not None and bool(owner.phone_number)
        ),
    )


@router.get("/bookings/{booking_id}/contact-details", response_model=BookingContactDetailsResponse)
def get_booking_contact_details(
    booking_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    booking = db.scalar(select(TransportBooking).where(TransportBooking.id == booking_id).with_for_update())
    if booking is None or current_user.id not in {booking.farmer_id, booking.owner_id}:
        raise HTTPException(status_code=404, detail="Booking not found.")
    if booking.status != "accepted":
        raise HTTPException(status_code=409, detail="Contact details are available only for accepted bookings.")
    if not booking.farmer_contact_consent_at or not booking.owner_contact_consent_at:
        raise HTTPException(status_code=403, detail="Both parties must agree to share contact details.")
    farmer = db.get(User, booking.farmer_id)
    owner = db.get(User, booking.owner_id)
    if farmer is None or owner is None or not farmer.phone_number or not owner.phone_number:
        raise HTTPException(status_code=409, detail="Both accounts must have a phone number to share.")
    record_audit_event(
        db, actor=current_user, action="transport_booking.contact_details_viewed",
        resource_type="transport_booking", resource_id=booking.id,
        details={"decision": "released"},
    )
    db.commit()
    return BookingContactDetailsResponse(
        farmer=ContactParty(full_name=farmer.full_name, phone_number=farmer.phone_number),
        owner=ContactParty(full_name=owner.full_name, phone_number=owner.phone_number),
    )


@router.post("/bookings/{booking_id}/decision", response_model=TransportBookingResponse)
def decide_transport(
    booking_id: UUID,
    payload: TransportBookingDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner")),
):
    booking = db.scalar(select(TransportBooking).where(
        TransportBooking.id == booking_id,
        TransportBooking.owner_id == current_user.id,
    ).with_for_update())
    if booking is None:
        raise HTTPException(status_code=404, detail="Transport request not found.")
    if booking.status != "requested":
        raise HTTPException(status_code=409, detail="This transport request has already been handled.")

    previous_status = booking.status
    if payload.decision == "accept":
        _require_current_owner(db, current_user.id)
        listing = db.scalar(select(TransportListing).where(
            TransportListing.id == booking.listing_id
        ).with_for_update())
        if listing is None or listing.status != "active":
            raise HTTPException(status_code=409, detail="This vehicle listing is no longer active.")
        if booking.load_weight_kg > listing.load_capacity_kg:
            raise HTTPException(status_code=409, detail="The requested load exceeds the current vehicle capacity.")
        conflict = db.scalar(select(TransportBooking.id).where(
            TransportBooking.listing_id == booking.listing_id,
            TransportBooking.id != booking.id,
            TransportBooking.status == "accepted",
            TransportBooking.pickup_date == booking.pickup_date,
        ).limit(1))
        if conflict is not None:
            raise HTTPException(status_code=409, detail="This vehicle already has an accepted booking for that date.")
        booking.status = "accepted"
    else:
        booking.status = "rejected"
    booking.decision_note = payload.note
    record_audit_event(
        db, actor=current_user, action="transport_booking.accepted" if payload.decision == "accept" else "transport_booking.rejected",
        resource_type="transport_booking", resource_id=booking.id,
        details={"decision": payload.decision, "previous_status": previous_status, "new_status": booking.status},
    )
    db.commit()
    db.refresh(booking)
    return _booking_response(booking)


@router.post("/bookings/{booking_id}/cancel", response_model=TransportBookingResponse)
def cancel_transport(
    booking_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("farmer")),
):
    booking = db.scalar(select(TransportBooking).where(
        TransportBooking.id == booking_id,
        TransportBooking.farmer_id == current_user.id,
    ).with_for_update())
    if booking is None:
        raise HTTPException(status_code=404, detail="Transport request not found.")
    if booking.status != "requested":
        raise HTTPException(status_code=409, detail="Only pending transport requests can be cancelled.")
    previous_status = booking.status
    booking.status = "cancelled"
    record_audit_event(
        db, actor=current_user, action="transport_booking.cancelled",
        resource_type="transport_booking", resource_id=booking.id,
        details={"previous_status": previous_status, "new_status": booking.status},
    )
    db.commit()
    db.refresh(booking)
    return _booking_response(booking)


@router.post("/bookings/{booking_id}/complete", response_model=TransportBookingResponse)
def complete_transport(
    booking_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner")),
):
    booking = db.scalar(select(TransportBooking).where(
        TransportBooking.id == booking_id,
        TransportBooking.owner_id == current_user.id,
    ).with_for_update())
    if booking is None:
        raise HTTPException(status_code=404, detail="Transport booking not found.")
    if booking.status != "accepted":
        raise HTTPException(status_code=409, detail="Only accepted transport bookings can be completed.")
    previous_status = booking.status
    booking.status = "completed"
    record_audit_event(
        db, actor=current_user, action="transport_booking.completed",
        resource_type="transport_booking", resource_id=booking.id,
        details={"previous_status": previous_status, "new_status": booking.status},
    )
    db.commit()
    db.refresh(booking)
    return _booking_response(booking)
