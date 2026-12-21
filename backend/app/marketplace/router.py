from datetime import date, datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_roles
from app.audit import record_audit_event
from app.db import get_db
from app.marketplace.schemas import (
    BookingCreate, BookingDecision, BookingResponse, ContactConsentUpdate, ContactConsentResponse,
    ContactParty, BookingContactDetailsResponse, ListingCreate,
    ListingResponse, ListingUpdate,
)
from app.models import EquipmentBooking, EquipmentListing, OwnerProfile, User

router = APIRouter(prefix="/marketplace", tags=["Equipment marketplace"])


def _owned_listing(db: Session, listing_id: UUID, owner_id: UUID) -> EquipmentListing:
    listing = db.scalar(select(EquipmentListing).where(
        EquipmentListing.id == listing_id, EquipmentListing.owner_id == owner_id
    ))
    if listing is None:
        raise HTTPException(status_code=404, detail="Listing not found.")
    return listing


def _require_verified_owner(db: Session, owner_id: UUID) -> OwnerProfile:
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
        raise HTTPException(
            status_code=403,
            detail="An approved, current owner verification is required for this action.",
        )
    return profile


def _booking_response(booking: EquipmentBooking) -> BookingResponse:
    return BookingResponse(
        id=booking.id,
        listing_id=booking.listing_id,
        farmer_id=booking.farmer_id,
        owner_id=booking.owner_id,
        start_date=booking.start_date,
        end_date=booking.end_date,
        notes=booking.notes,
        status=booking.status,
        decision_note=booking.decision_note,
        farmer_contact_consent=booking.farmer_contact_consent_at is not None,
        owner_contact_consent=booking.owner_contact_consent_at is not None,
        created_at=booking.created_at,
        listing_title=booking.listing.title if booking.listing else None,
    )


def _existing_idempotent_booking(
    db: Session, farmer_id: UUID, key: str, listing_id: UUID, payload: BookingCreate
) -> EquipmentBooking | None:
    existing = db.scalar(select(EquipmentBooking).where(
        EquipmentBooking.farmer_id == farmer_id,
        EquipmentBooking.idempotency_key == key,
    ))
    if existing is None:
        return None
    if (
        existing.listing_id != listing_id
        or existing.start_date != payload.start_date
        or existing.end_date != payload.end_date
        or existing.notes != payload.notes
    ):
        raise HTTPException(
            status_code=409,
            detail="This idempotency key was already used for a different booking request.",
        )
    return existing


@router.get("/listings", response_model=list[ListingResponse])
def search_listings(
    category: str | None = None,
    district: str | None = Query(default=None, min_length=2, max_length=120),
    state: str | None = Query(default=None, min_length=2, max_length=120),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("farmer")),
):
    now = datetime.now(timezone.utc)
    query = (
        select(EquipmentListing)
        .join(User, EquipmentListing.owner_id == User.id)
        .join(OwnerProfile, OwnerProfile.user_id == User.id)
        .where(
            EquipmentListing.status == "active",
            User.account_status == "active",
            OwnerProfile.verification_status == "verified",
            OwnerProfile.verification_expires_at > now,
        )
    )
    if category:
        query = query.where(EquipmentListing.category == category)
    if district:
        query = query.where(func.lower(EquipmentListing.service_district) == district.strip().lower())
    if state:
        query = query.where(func.lower(EquipmentListing.service_state) == state.strip().lower())
    return list(db.scalars(query.order_by(EquipmentListing.created_at.desc()).limit(100)).all())


@router.get("/listings/mine", response_model=list[ListingResponse])
def my_listings(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner")),
):
    return list(db.scalars(select(EquipmentListing).where(
        EquipmentListing.owner_id == current_user.id
    ).order_by(EquipmentListing.created_at.desc())).all())


@router.post("/listings", response_model=ListingResponse, status_code=status.HTTP_201_CREATED)
def create_listing(
    payload: ListingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner")),
):
    _require_verified_owner(db, current_user.id)
    listing = EquipmentListing(owner_id=current_user.id, **payload.model_dump())
    db.add(listing)
    db.flush()
    record_audit_event(
        db, actor=current_user, action="equipment_listing.created",
        resource_type="equipment_listing", resource_id=listing.id,
        details={"decision": "created"},
    )
    db.commit()
    db.refresh(listing)
    return listing


@router.patch("/listings/{listing_id}", response_model=ListingResponse)
def update_listing(
    listing_id: UUID,
    payload: ListingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner")),
):
    listing = _owned_listing(db, listing_id, current_user.id)
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("status") == "active":
        _require_verified_owner(db, current_user.id)
    if changes.get("status") in {"paused", "unavailable"}:
        active_booking = db.scalar(select(EquipmentBooking.id).where(
            EquipmentBooking.listing_id == listing.id,
            EquipmentBooking.status == "accepted",
            EquipmentBooking.end_date >= date.today(),
        ).limit(1))
        if active_booking is not None:
            raise HTTPException(
                status_code=409,
                detail="This listing has an accepted booking. Complete or resolve it before pausing the listing.",
            )
    previous_status = listing.status
    for field, value in changes.items():
        setattr(listing, field, value)
    record_audit_event(
        db, actor=current_user, action="equipment_listing.updated",
        resource_type="equipment_listing", resource_id=listing.id,
        details={"decision": "updated", "previous_status": previous_status, "new_status": listing.status},
    )
    db.commit()
    db.refresh(listing)
    return listing


@router.post(
    "/listings/{listing_id}/bookings",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
)
def request_booking(
    listing_id: UUID,
    payload: BookingCreate,
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=16, max_length=80),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("farmer")),
):
    db.scalar(select(User).where(User.id == current_user.id).with_for_update())
    existing = _existing_idempotent_booking(
        db, current_user.id, idempotency_key, listing_id, payload
    )
    if existing is not None:
        return _booking_response(existing)

    listing = db.scalar(select(EquipmentListing).where(
        EquipmentListing.id == listing_id
    ).with_for_update())
    if listing is None or listing.status != "active":
        raise HTTPException(status_code=404, detail="This listing is not available.")
    owner = db.get(User, listing.owner_id)
    if owner is None or owner.account_status != "active":
        raise HTTPException(status_code=404, detail="This listing is not available.")
    _require_verified_owner(db, listing.owner_id)
    if listing.owner_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot book your own listing.")

    existing = _existing_idempotent_booking(
        db, current_user.id, idempotency_key, listing_id, payload
    )
    if existing is not None:
        return _booking_response(existing)

    booking = EquipmentBooking(
        listing_id=listing.id,
        farmer_id=current_user.id,
        owner_id=listing.owner_id,
        idempotency_key=idempotency_key,
        **payload.model_dump(),
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return _booking_response(booking)


@router.get("/bookings/mine", response_model=list[BookingResponse])
def my_bookings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == "farmer":
        query = select(EquipmentBooking).where(EquipmentBooking.farmer_id == current_user.id)
    elif current_user.role == "owner":
        query = select(EquipmentBooking).where(EquipmentBooking.owner_id == current_user.id)
    else:
        raise HTTPException(status_code=403, detail="Farmer or owner access is required.")
    bookings = db.scalars(query.order_by(EquipmentBooking.created_at.desc())).all()
    return [_booking_response(item) for item in bookings]




@router.put("/bookings/{booking_id}/contact-consent", response_model=ContactConsentResponse)
def update_booking_contact_consent(
    booking_id: UUID,
    payload: ContactConsentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    booking = db.scalar(select(EquipmentBooking).where(
        EquipmentBooking.id == booking_id,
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
        db, actor=current_user, action="equipment_booking.contact_consent_updated",
        resource_type="equipment_booking", resource_id=booking.id,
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
    booking = db.scalar(select(EquipmentBooking).where(EquipmentBooking.id == booking_id).with_for_update())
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
        db, actor=current_user, action="equipment_booking.contact_details_viewed",
        resource_type="equipment_booking", resource_id=booking.id,
        details={"decision": "released"},
    )
    db.commit()
    return BookingContactDetailsResponse(
        farmer=ContactParty(full_name=farmer.full_name, phone_number=farmer.phone_number),
        owner=ContactParty(full_name=owner.full_name, phone_number=owner.phone_number),
    )


@router.post("/bookings/{booking_id}/decision", response_model=BookingResponse)
def decide_booking(
    booking_id: UUID,
    payload: BookingDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner")),
):
    booking = db.scalar(select(EquipmentBooking).where(
        EquipmentBooking.id == booking_id,
        EquipmentBooking.owner_id == current_user.id,
    ).with_for_update())
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking request not found.")
    if booking.status != "requested":
        raise HTTPException(status_code=409, detail="This booking request has already been handled.")

    previous_status = booking.status
    if payload.decision == "accept":
        _require_verified_owner(db, current_user.id)
        listing = db.scalar(select(EquipmentListing).where(
            EquipmentListing.id == booking.listing_id
        ).with_for_update())
        if listing is None or listing.status != "active":
            raise HTTPException(status_code=409, detail="This listing is no longer active.")
        conflict = db.scalar(select(EquipmentBooking.id).where(
            EquipmentBooking.listing_id == booking.listing_id,
            EquipmentBooking.id != booking.id,
            EquipmentBooking.status == "accepted",
            EquipmentBooking.start_date <= booking.end_date,
            EquipmentBooking.end_date >= booking.start_date,
        ).limit(1))
        if conflict is not None:
            raise HTTPException(status_code=409, detail="These dates overlap an accepted booking.")
        booking.status = "accepted"
    else:
        booking.status = "rejected"
    booking.decision_note = payload.note
    record_audit_event(
        db, actor=current_user, action="equipment_booking.accepted" if payload.decision == "accept" else "equipment_booking.rejected",
        resource_type="equipment_booking", resource_id=booking.id,
        details={"decision": payload.decision, "previous_status": previous_status, "new_status": booking.status},
    )
    db.commit()
    db.refresh(booking)
    return _booking_response(booking)


@router.post("/bookings/{booking_id}/cancel", response_model=BookingResponse)
def cancel_booking(
    booking_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("farmer")),
):
    booking = db.scalar(select(EquipmentBooking).where(
        EquipmentBooking.id == booking_id,
        EquipmentBooking.farmer_id == current_user.id,
    ).with_for_update())
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found.")
    if booking.status != "requested":
        raise HTTPException(status_code=409, detail="Only pending booking requests can be cancelled.")
    previous_status = booking.status
    booking.status = "cancelled"
    record_audit_event(
        db, actor=current_user, action="equipment_booking.cancelled",
        resource_type="equipment_booking", resource_id=booking.id,
        details={"previous_status": previous_status, "new_status": booking.status},
    )
    db.commit()
    db.refresh(booking)
    return _booking_response(booking)


@router.post("/bookings/{booking_id}/complete", response_model=BookingResponse)
def complete_booking(
    booking_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner")),
):
    booking = db.scalar(select(EquipmentBooking).where(
        EquipmentBooking.id == booking_id,
        EquipmentBooking.owner_id == current_user.id,
    ).with_for_update())
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found.")
    if booking.status != "accepted":
        raise HTTPException(status_code=409, detail="Only accepted bookings can be completed.")
    previous_status = booking.status
    booking.status = "completed"
    record_audit_event(
        db, actor=current_user, action="equipment_booking.completed",
        resource_type="equipment_booking", resource_id=booking.id,
        details={"previous_status": previous_status, "new_status": booking.status},
    )
    db.commit()
    db.refresh(booking)
    return _booking_response(booking)
