"""PostgreSQL concurrency tests for owner acceptance of competing bookings.

These tests call the same synchronous route handlers used by FastAPI, but use
independent database sessions and threads so PostgreSQL row locks are exercised.
They are skipped on SQLite because SQLite does not implement SELECT FOR UPDATE.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import engine
from app.marketplace.router import decide_booking
from app.marketplace.schemas import BookingDecision
from app.models import (
    EquipmentBooking,
    EquipmentListing,
    OwnerProfile,
    TransportBooking,
    TransportListing,
    User,
)
from app.transport.router import decide_transport
from app.transport.schemas import TransportBookingDecision


pytestmark = pytest.mark.skipif(
    engine.dialect.name != "postgresql",
    reason="PostgreSQL row-locking behaviour is required for this test.",
)


def _create_owner_and_farmers(session: Session, suffix: str):
    owner = User(
        full_name=f"Owner {suffix}",
        phone_number=f"+9198{uuid4().int % 10**8:08d}",
        email=f"owner-{suffix}@example.test",
        password_hash="test-only-not-used",
        role="owner",
        account_status="active",
    )
    farmers = [
        User(
            full_name=f"Farmer {index} {suffix}",
            phone_number=f"+9177{uuid4().int % 10**8:08d}",
            email=f"farmer-{index}-{suffix}@example.test",
            password_hash="test-only-not-used",
            role="farmer",
            account_status="active",
        )
        for index in (1, 2)
    ]
    session.add_all([owner, *farmers])
    session.flush()
    session.add(
        OwnerProfile(
            user_id=owner.id,
            service_district="Guntur",
            service_state="Andhra Pradesh",
            verification_status="verified",
            verification_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
    )
    session.flush()
    return owner, farmers


def _run_two_acceptances(call, booking_ids, owner):
    barrier = Barrier(2)

    def accept(booking_id):
        with Session(engine) as session:
            barrier.wait(timeout=10)
            try:
                response = call(
                    booking_id,
                    BookingDecision(decision="accept"),
                    session,
                    owner,
                )
                return 200 if response.status == "accepted" else response.status
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(accept, booking_ids))

    return results


def test_equipment_concurrent_acceptance_cannot_double_book_listing():
    suffix = uuid4().hex
    start = date.today() + timedelta(days=10)
    end = start + timedelta(days=2)

    with Session(engine) as session:
        owner, farmers = _create_owner_and_farmers(session, suffix)
        listing = EquipmentListing(
            owner_id=owner.id,
            category="tractor",
            title=f"Concurrency tractor {suffix}",
            description="PostgreSQL concurrency test listing.",
            price_amount=900,
            price_unit="acre",
            condition="good",
            service_village="Bapatla",
            service_mandal="Bapatla",
            service_district="Guntur",
            service_state="Andhra Pradesh",
            status="active",
        )
        session.add(listing)
        session.flush()
        bookings = [
            EquipmentBooking(
                listing_id=listing.id,
                farmer_id=farmer.id,
                owner_id=owner.id,
                idempotency_key=f"equipment-{suffix}-{index}",
                start_date=start,
                end_date=end,
                status="requested",
            )
            for index, farmer in enumerate(farmers, start=1)
        ]
        session.add_all(bookings)
        session.commit()
        booking_ids = [booking.id for booking in bookings]
        owner_id = owner.id

    with Session(engine) as session:
        owner = session.get(User, owner_id)

    results = _run_two_acceptances(decide_booking, booking_ids, owner)

    assert sorted(results) == [200, 409]
    with Session(engine) as session:
        statuses = list(
            session.scalars(
                select(EquipmentBooking.status).where(
                    EquipmentBooking.id.in_(booking_ids)
                )
            )
        )
    assert statuses.count("accepted") == 1
    assert statuses.count("requested") == 1


def test_transport_concurrent_acceptance_cannot_double_book_vehicle_date():
    suffix = uuid4().hex
    pickup_date = date.today() + timedelta(days=12)

    with Session(engine) as session:
        owner, farmers = _create_owner_and_farmers(session, suffix)
        listing = TransportListing(
            owner_id=owner.id,
            vehicle_type="pickup",
            title=f"Concurrency pickup {suffix}",
            description="PostgreSQL concurrency test vehicle.",
            price_amount=2500,
            price_unit="trip",
            load_capacity_kg=3000,
            service_village="Bapatla",
            service_mandal="Bapatla",
            service_district="Guntur",
            service_state="Andhra Pradesh",
            registration_status="submitted",
            insurance_status="submitted",
            status="active",
        )
        session.add(listing)
        session.flush()
        bookings = [
            TransportBooking(
                listing_id=listing.id,
                farmer_id=farmer.id,
                owner_id=owner.id,
                idempotency_key=f"transport-{suffix}-{index}",
                pickup_date=pickup_date,
                pickup_village="Bapatla",
                pickup_mandal="Bapatla",
                pickup_district="Guntur",
                pickup_state="Andhra Pradesh",
                destination_village="Guntur",
                destination_mandal="Guntur",
                destination_district="Guntur",
                destination_state="Andhra Pradesh",
                load_description="Paddy bags",
                load_weight_kg=1500,
                price_amount_snapshot=2500,
                price_unit_snapshot="trip",
                estimated_charge=2500,
                status="requested",
            )
            for index, farmer in enumerate(farmers, start=1)
        ]
        session.add_all(bookings)
        session.commit()
        booking_ids = [booking.id for booking in bookings]
        owner_id = owner.id

    with Session(engine) as session:
        owner = session.get(User, owner_id)

    def decide(booking_id, _payload, db, current_user):
        return decide_transport(
            booking_id,
            TransportBookingDecision(decision="accept"),
            db,
            current_user,
        )

    results = _run_two_acceptances(decide, booking_ids, owner)

    assert sorted(results) == [200, 409]
    with Session(engine) as session:
        statuses = list(
            session.scalars(
                select(TransportBooking.status).where(
                    TransportBooking.id.in_(booking_ids)
                )
            )
        )
    assert statuses.count("accepted") == 1
    assert statuses.count("requested") == 1
