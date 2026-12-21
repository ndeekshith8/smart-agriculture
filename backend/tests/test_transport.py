from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import models
from app.core.config import settings
from app.core.security import hash_password
from app.db import Base, get_db
from app.main import app
from app.models import AuditLog, OwnerProfile, User


@pytest.fixture()
def client(monkeypatch):
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(settings, "auth_secret_key", "test-secret-key-that-is-at-least-32-characters")
    monkeypatch.setattr(settings, "app_env", "test")
    app.state.test_engine = engine

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()
    del app.state.test_engine


def register_farmer(client, name, phone, email):
    response = client.post("/api/v1/auth/register", json={
        "full_name": name,
        "phone_number": phone,
        "email": email,
        "password": "A-strong-password-123",
        "preferred_language": "en",
        "accept_terms": True,
    })
    assert response.status_code == 201
    return response.json()["access_token"]


def register_owner(client, name="Transport Owner", phone="+919999999999", email="transport-owner@example.com"):
    with Session(app.state.test_engine) as session:
        owner = User(
            full_name=name,
            phone_number=phone,
            email=email,
            password_hash=hash_password("A-strong-password-123"),
            role="owner",
            account_status="active",
        )
        session.add(owner)
        session.flush()
        session.add(OwnerProfile(
            user_id=owner.id,
            service_district="Guntur",
            service_state="Andhra Pradesh",
            verification_status="verified",
            verification_expires_at=datetime.now(timezone.utc) + timedelta(days=365),
        ))
        session.commit()
    response = client.post("/api/v1/auth/login", json={
        "identifier": email,
        "password": "A-strong-password-123",
    })
    assert response.status_code == 200
    return response.json()["access_token"]


def listing_payload(**overrides):
    data = {
        "vehicle_type": "pickup",
        "title": "Pickup vehicle with driver",
        "description": "Suitable for farm produce transport.",
        "price_amount": "2500.00",
        "price_unit": "tonne",
        "load_capacity_kg": 2500,
        "service_village": "Bapatla",
        "service_mandal": "Bapatla",
        "service_district": "Bapatla",
        "service_state": "Andhra Pradesh",
        "registration_status": "submitted",
        "insurance_status": "submitted",
    }
    data.update(overrides)
    return data


def create_listing(client, owner_token, **overrides):
    response = client.post(
        "/api/v1/transport/listings",
        json=listing_payload(**overrides),
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def booking_payload(start, **overrides):
    data = {
        "pickup_date": start.isoformat(),
        "pickup_village": "Bapatla",
        "pickup_mandal": "Bapatla",
        "pickup_district": "Bapatla",
        "pickup_state": "Andhra Pradesh",
        "destination_village": "Guntur",
        "destination_mandal": "Guntur",
        "destination_district": "Guntur",
        "destination_state": "Andhra Pradesh",
        "load_description": "Paddy bags",
        "load_weight_kg": 1500,
        "notes": "Call before arriving.",
    }
    data.update(overrides)
    return data


def request_transport(client, farmer_token, listing_id, start, key=None, **overrides):
    return client.post(
        f"/api/v1/transport/listings/{listing_id}/bookings",
        json=booking_payload(start, **overrides),
        headers={
            "Authorization": f"Bearer {farmer_token}",
            "Idempotency-Key": key or str(uuid4()),
        },
    )


def test_farmer_can_search_transport_and_create_booking(client):
    owner_token = register_owner(client)
    farmer_token = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    listing = create_listing(client, owner_token)
    updated = client.patch(
        f"/api/v1/transport/listings/{listing['id']}",
        json={"description": "Updated farm produce transport service."},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert updated.status_code == 200

    search = client.get(
        "/api/v1/transport/listings?vehicle_type=pickup&district=Bapatla",
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert search.status_code == 200
    assert [item["id"] for item in search.json()] == [listing["id"]]
    assert "owner_id" not in search.json()[0]
    assert "phone_number" not in search.json()[0]
    with Session(app.state.test_engine) as session:
        actions = set(session.scalars(select(AuditLog.action)).all())
        assert "transport_listing.created" in actions
        assert "transport_listing.updated" in actions

    start = date.today() + timedelta(days=3)
    booking = request_transport(client, farmer_token, listing["id"], start)
    assert booking.status_code == 201
    assert booking.json()["status"] == "requested"
    assert booking.json()["estimated_charge"] == "3750.00"
    assert booking.json()["price_unit_snapshot"] == "tonne"


def test_owner_can_accept_and_complete_transport_booking(client):
    owner_token = register_owner(client)
    farmer_token = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    listing = create_listing(client, owner_token)
    start = date.today() + timedelta(days=4)
    booking = request_transport(client, farmer_token, listing["id"], start)
    booking_id = booking.json()["id"]
    premature_consent = client.put(
        f"/api/v1/transport/bookings/{booking_id}/contact-consent",
        json={"share_contact": True},
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert premature_consent.status_code == 409

    accepted = client.post(
        f"/api/v1/transport/bookings/{booking_id}/decision",
        json={"decision": "accept"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "accepted"

    hidden_before_consent = client.get(
        f"/api/v1/transport/bookings/{booking_id}/contact-details",
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert hidden_before_consent.status_code == 403

    other_owner_token = register_owner(
        client, name="Other Transport Owner", phone="+919999999998",
        email="other-transport-owner@example.com",
    )
    other_owner_access = client.get(
        f"/api/v1/transport/bookings/{booking_id}/contact-details",
        headers={"Authorization": f"Bearer {other_owner_token}"},
    )
    assert other_owner_access.status_code == 404

    farmer_consent = client.put(
        f"/api/v1/transport/bookings/{booking_id}/contact-consent",
        json={"share_contact": True},
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert farmer_consent.status_code == 200
    assert farmer_consent.json()["contact_details_available"] is False
    one_sided_access = client.get(
        f"/api/v1/transport/bookings/{booking_id}/contact-details",
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert one_sided_access.status_code == 403

    owner_consent = client.put(
        f"/api/v1/transport/bookings/{booking_id}/contact-consent",
        json={"share_contact": True},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert owner_consent.status_code == 200
    assert owner_consent.json()["contact_details_available"] is True

    contacts = client.get(
        f"/api/v1/transport/bookings/{booking_id}/contact-details",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert contacts.status_code == 200
    assert contacts.json()["farmer"]["phone_number"] == "+919876543210"
    assert contacts.json()["owner"]["phone_number"] == "+919999999999"

    completed = client.post(
        f"/api/v1/transport/bookings/{booking_id}/complete",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"

    closed_booking_access = client.get(
        f"/api/v1/transport/bookings/{booking_id}/contact-details",
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert closed_booking_access.status_code == 409

    with Session(app.state.test_engine) as session:
        actions = set(session.scalars(select(AuditLog.action)).all())
        assert "transport_booking.accepted" in actions
        assert "transport_booking.completed" in actions
        assert "transport_booking.contact_consent_updated" in actions
        assert "transport_booking.contact_details_viewed" in actions


def test_transport_rejects_load_above_vehicle_capacity(client):
    owner_token = register_owner(client)
    farmer_token = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    listing = create_listing(client, owner_token, load_capacity_kg=1000)
    response = request_transport(
        client, farmer_token, listing["id"], date.today() + timedelta(days=2),
        load_weight_kg=1500,
    )
    assert response.status_code == 422
    assert "capacity" in response.json()["detail"]


def test_transport_prevents_overlapping_accepted_bookings(client):
    owner_token = register_owner(client)
    first_farmer = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    second_farmer = register_farmer(client, "Sita Devi", "+919876543211", "sita@example.com")
    listing = create_listing(client, owner_token)
    start = date.today() + timedelta(days=5)
    first = request_transport(client, first_farmer, listing["id"], start)
    second = request_transport(client, second_farmer, listing["id"], start)
    assert first.status_code == 201
    assert second.status_code == 201

    accepted = client.post(
        f"/api/v1/transport/bookings/{first.json()['id']}/decision",
        json={"decision": "accept"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert accepted.status_code == 200

    conflict = client.post(
        f"/api/v1/transport/bookings/{second.json()['id']}/decision",
        json={"decision": "accept"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert conflict.status_code == 409


def test_transport_booking_idempotency(client):
    owner_token = register_owner(client)
    farmer_token = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    listing = create_listing(client, owner_token)
    start = date.today() + timedelta(days=2)
    key = str(uuid4())
    first = request_transport(client, farmer_token, listing["id"], start, key)
    retry = request_transport(client, farmer_token, listing["id"], start, key)
    assert first.status_code == 201
    assert retry.status_code == 201
    assert first.json()["id"] == retry.json()["id"]


def test_transport_listing_requires_owner_role(client):
    farmer_token = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    response = client.post(
        "/api/v1/transport/listings",
        json=listing_payload(),
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert response.status_code == 403
