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


def register_owner(client, name="Equipment Owner", phone="+919999999999", email="owner@example.com"):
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
        "category": "tractor",
        "title": "45 HP tractor with operator",
        "description": "Suitable for ploughing and field preparation.",
        "price_amount": "900.00",
        "price_unit": "acre",
        "condition": "good",
        "service_village": "Bapatla",
        "service_mandal": "Bapatla",
        "service_district": "Bapatla",
        "service_state": "Andhra Pradesh",
        "load_capacity_kg": None,
    }
    data.update(overrides)
    return data


def create_listing(client, owner_token, **overrides):
    response = client.post(
        "/api/v1/marketplace/listings",
        json=listing_payload(**overrides),
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def request_booking(client, farmer_token, listing_id, start, end, key=None):
    key = key or str(uuid4())
    return client.post(
        f"/api/v1/marketplace/listings/{listing_id}/bookings",
        json={"start_date": start.isoformat(), "end_date": end.isoformat()},
        headers={
            "Authorization": f"Bearer {farmer_token}",
            "Idempotency-Key": key,
        },
    )


def test_owner_can_create_listing_and_farmer_can_search(client):
    owner_token = register_owner(client)
    farmer_token = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    listing = create_listing(client, owner_token)
    updated = client.patch(
        f"/api/v1/marketplace/listings/{listing['id']}",
        json={"description": "Updated field preparation service."},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert updated.status_code == 200
    response = client.get(
        "/api/v1/marketplace/listings?category=tractor&district=Bapatla",
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [listing["id"]]
    assert "owner_id" not in response.json()[0]
    assert "phone_number" not in response.json()[0]
    with Session(app.state.test_engine) as session:
        actions = set(session.scalars(select(AuditLog.action)).all())
        assert "equipment_listing.created" in actions
        assert "equipment_listing.updated" in actions


def test_farmer_cannot_create_owner_listing(client):
    farmer_token = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    response = client.post(
        "/api/v1/marketplace/listings",
        json=listing_payload(),
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert response.status_code == 403


def test_listing_and_booking_lifecycle(client):
    owner_token = register_owner(client)
    farmer_token = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    listing = create_listing(client, owner_token)
    start = date.today() + timedelta(days=3)
    end = start + timedelta(days=1)

    requested = request_booking(client, farmer_token, listing["id"], start, end)
    assert requested.status_code == 201
    booking_id = requested.json()["id"]
    assert requested.json()["status"] == "requested"
    premature_consent = client.put(
        f"/api/v1/marketplace/bookings/{booking_id}/contact-consent",
        json={"share_contact": True},
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert premature_consent.status_code == 409

    accepted = client.post(
        f"/api/v1/marketplace/bookings/{booking_id}/decision",
        json={"decision": "accept"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "accepted"
    assert "phone_number" not in accepted.json()

    outsider_token = register_farmer(
        client, "Another Farmer", "+919876543212", "another@example.com"
    )
    outsider_access = client.get(
        f"/api/v1/marketplace/bookings/{booking_id}/contact-details",
        headers={"Authorization": f"Bearer {outsider_token}"},
    )
    assert outsider_access.status_code == 404

    other_owner_token = register_owner(
        client, name="Other Equipment Owner", phone="+919999999998",
        email="other-owner@example.com",
    )
    other_owner_access = client.get(
        f"/api/v1/marketplace/bookings/{booking_id}/contact-details",
        headers={"Authorization": f"Bearer {other_owner_token}"},
    )
    assert other_owner_access.status_code == 404

    hidden_before_consent = client.get(
        f"/api/v1/marketplace/bookings/{booking_id}/contact-details",
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert hidden_before_consent.status_code == 403

    farmer_consent = client.put(
        f"/api/v1/marketplace/bookings/{booking_id}/contact-consent",
        json={"share_contact": True},
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert farmer_consent.status_code == 200
    assert farmer_consent.json() == {
        "own_consent": True,
        "other_party_consent": False,
        "contact_details_available": False,
    }
    one_sided_access = client.get(
        f"/api/v1/marketplace/bookings/{booking_id}/contact-details",
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert one_sided_access.status_code == 403

    owner_consent = client.put(
        f"/api/v1/marketplace/bookings/{booking_id}/contact-consent",
        json={"share_contact": True},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert owner_consent.status_code == 200
    assert owner_consent.json()["contact_details_available"] is True

    contacts = client.get(
        f"/api/v1/marketplace/bookings/{booking_id}/contact-details",
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert contacts.status_code == 200
    assert contacts.json()["farmer"] == {
        "full_name": "Ravi Kumar", "phone_number": "+919876543210"
    }
    assert contacts.json()["owner"] == {
        "full_name": "Equipment Owner", "phone_number": "+919999999999"
    }

    owner_revocation = client.put(
        f"/api/v1/marketplace/bookings/{booking_id}/contact-consent",
        json={"share_contact": False},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert owner_revocation.status_code == 200
    hidden_after_revocation = client.get(
        f"/api/v1/marketplace/bookings/{booking_id}/contact-details",
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert hidden_after_revocation.status_code == 403

    completed = client.post(
        f"/api/v1/marketplace/bookings/{booking_id}/complete",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"

    closed_booking_access = client.get(
        f"/api/v1/marketplace/bookings/{booking_id}/contact-details",
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert closed_booking_access.status_code == 409

    with Session(app.state.test_engine) as session:
        actions = set(session.scalars(select(AuditLog.action)).all())
        assert "equipment_booking.accepted" in actions
        assert "equipment_booking.completed" in actions
        assert "equipment_booking.contact_consent_updated" in actions
        assert "equipment_booking.contact_details_viewed" in actions


def test_repeated_booking_request_with_same_key_is_idempotent(client):
    owner_token = register_owner(client)
    farmer_token = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    listing = create_listing(client, owner_token)
    start = date.today() + timedelta(days=3)
    key = str(uuid4())

    first = request_booking(client, farmer_token, listing["id"], start, start, key)
    retry = request_booking(client, farmer_token, listing["id"], start, start, key)
    assert first.status_code == 201
    assert retry.status_code == 201
    assert first.json()["id"] == retry.json()["id"]


def test_overlapping_accepted_booking_is_rejected(client):
    owner_token = register_owner(client)
    first_farmer = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    second_farmer = register_farmer(client, "Sita Devi", "+919876543211", "sita@example.com")
    listing = create_listing(client, owner_token)
    start = date.today() + timedelta(days=5)
    end = start + timedelta(days=2)

    first = request_booking(client, first_farmer, listing["id"], start, end)
    second = request_booking(client, second_farmer, listing["id"], start + timedelta(days=1), end + timedelta(days=1))
    assert first.status_code == 201
    assert second.status_code == 201

    first_decision = client.post(
        f"/api/v1/marketplace/bookings/{first.json()['id']}/decision",
        json={"decision": "accept"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert first_decision.status_code == 200

    second_decision = client.post(
        f"/api/v1/marketplace/bookings/{second.json()['id']}/decision",
        json={"decision": "accept"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert second_decision.status_code == 409
    assert "overlap" in second_decision.json()["detail"]


def test_farmer_can_cancel_only_pending_request(client):
    owner_token = register_owner(client)
    farmer_token = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    listing = create_listing(client, owner_token)
    start = date.today() + timedelta(days=2)
    requested = request_booking(client, farmer_token, listing["id"], start, start)
    booking_id = requested.json()["id"]

    cancelled = client.post(
        f"/api/v1/marketplace/bookings/{booking_id}/cancel",
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"


def test_users_cannot_view_another_users_bookings(client):
    owner_token = register_owner(client)
    farmer_token = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    other_farmer = register_farmer(client, "Sita Devi", "+919876543211", "sita@example.com")
    listing = create_listing(client, owner_token)
    start = date.today() + timedelta(days=2)
    request_booking(client, farmer_token, listing["id"], start, start)

    other_bookings = client.get(
        "/api/v1/marketplace/bookings/mine",
        headers={"Authorization": f"Bearer {other_farmer}"},
    )
    assert other_bookings.status_code == 200
    assert other_bookings.json() == []


def test_invalid_listing_price_and_booking_dates_are_rejected(client):
    owner_token = register_owner(client)
    farmer_token = register_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    invalid_listing = client.post(
        "/api/v1/marketplace/listings",
        json=listing_payload(price_amount="0"),
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert invalid_listing.status_code == 422

    listing = create_listing(client, owner_token)
    start = date.today() + timedelta(days=2)
    invalid_booking = request_booking(
        client, farmer_token, listing["id"], start + timedelta(days=1), start
    )
    assert invalid_booking.status_code == 422


def test_listing_search_requires_authentication(client):
    assert client.get("/api/v1/marketplace/listings").status_code == 401
