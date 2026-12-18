from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_roles
from app.db import get_db
from app.marketplace.schemas import (
    BookingCreate, BookingDecision, BookingResponse, ListingCreate,
    ListingResponse, ListingUpdate,
)
from app.models import EquipmentBooking, EquipmentListing, User

router = APIRouter(prefix="/marketplace", tags=["Equipment marketplace"])


def _owned_listing(db: Session, listing_id: UUID, owner_id: UUID) -> EquipmentListing:
    listing = db.scalar(select(EquipmentListing).where(
        EquipmentListing.id == listing_id, EquipmentListing.owner_id == owner_id
    ))
    if listing is None:
        raise HTTPException(status_code=404, detail="Listing not found.")
    return listing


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
        created_at=booking.created_at,
        listing_title=booking.listing.title if booking.listing else None,
    )


@router.get("/listings", response_model=list[ListingResponse])
def search_listings(
    category: str | None = None,
    district: str | None = Query(default=None, min_length=2, max_length=120),
    state: str | None = Query(default=None, min_length=2, max_length=120),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("farmer")),
):
    query = select(EquipmentListing).where(EquipmentListing.status == "active")
    if category:
        query = query.where(EquipmentListing.category == category)
    if district:
        query = query.where(EquipmentListing.service_district.ilike(district.strip()))
    if state:
        query = query.where(EquipmentListing.service_state.ilike(state.strip()))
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
    listing = EquipmentListing(owner_id=current_user.id, **payload.model_dump())
    db.add(listing)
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
    for field, value in changes.items():
        setattr(listing, field, value)
    db.commit()
    db.refresh(listing)
    return listing


@router.post("/listings/{listing_id}/bookings", response_model=BookingResponse,
             status_code=status.HTTP_201_CREATED)
def request_booking(
    listing_id: UUID,
    payload: BookingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("farmer")),
):
    # Locking the listing serializes booking decisions for the same asset in PostgreSQL.
    listing = db.scalar(select(EquipmentListing).where(
        EquipmentListing.id == listing_id
    ).with_for_update())
    if listing is None or listing.status != "active":
        raise HTTPException(status_code=404, detail="This listing is not available.")
    if listing.owner_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot book your own listing.")
    booking = EquipmentBooking(
        listing_id=listing.id,
        farmer_id=current_user.id,
        owner_id=listing.owner_id,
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

    if payload.decision == "accept":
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
    booking.status = "cancelled"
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
    booking.status = "completed"
    db.commit()
    db.refresh(booking)
    return _booking_response(booking)
