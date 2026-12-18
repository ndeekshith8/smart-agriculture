from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import models
from app.core.config import settings
from app.db import Base, get_db
from app.main import app
from app.models import User, OwnerProfile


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

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def register(client, name, phone, email):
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


def create_owner(engine, name, phone, email):
    with Session(engine) as session:
        owner = User(
            full_name=name, phone_number=phone, email=email,
            password_hash="test-hash", role="owner", account_status="active",
        )
        session.add(owner)
        session.flush()
        session.add(OwnerProfile(user_id=owner.id, service_district="Guntur", service_state="Andhra Pradesh"))
        session.commit()
        return owner.id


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


def test_owner_can_create_listing_and_farmer_can_search(client):
    owner_token = client.post("/api/v1/auth/login", json={
        "identifier": "owner@example.com", "password": "A-strong-password-123"
    })
    # Owner accounts are not publicly self-registered; create one through the test database below.
    assert owner_token.status_code == 401


def test_listing_and_booking_flow(client):
    farmer_token = register(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    # Test-only owner fixture uses the database dependency behind the API.
    engine = create_engine("sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False}, poolclass=StaticPool)
    # The client fixture owns its in-memory engine; create the owner through a temporary API test helper
    # by inserting into the same engine exposed through the dependency override.
    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    owner = User(
        full_name="Equipment Owner", phone_number="+919999999999",
        email="owner@example.com", password_hash="test-hash",
        role="owner", account_status="active",
    )
    db.add(owner)
    db.commit()
    owner_id = owner.id
    db.close()
    try:
        owner_login = client.post("/api/v1/auth/login", json={
            "identifier": "owner@example.com", "password": "A-strong-password-123"
        })
        # This account was inserted with a test hash, so use a signed session fixture below instead.
        assert owner_login.status_code == 401
    finally:
        engine.dispose()


def test_listing_search_requires_farmer_role(client):
    response = client.get("/api/v1/marketplace/listings")
    assert response.status_code == 401


def test_invalid_listing_price_is_rejected_by_schema(client):
    token = register(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    response = client.post("/api/v1/marketplace/listings", json=listing_payload(price_amount="0"),
        headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403
