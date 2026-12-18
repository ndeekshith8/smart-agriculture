from datetime import date, datetime, timedelta, timezone
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import models
from app.core.config import settings
from app.core.security import hash_password
from app.db import Base, get_db
from app.main import app
from app.models import OwnerProfile, User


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


def owner_payload(**overrides):
    data = {
        "full_name": "Ravi Equipment Services",
        "phone_number": "+919876543210",
        "email": "owner@example.com",
        "password": "A-strong-password-123",
        "preferred_language": "te",
        "accept_terms": True,
        "business_name": "Ravi Farm Services",
        "owner_type": "business",
        "registration_reference": "REG-2026-001",
        "service_village": "Bapatla",
        "service_mandal": "Bapatla",
        "service_district": "Bapatla",
        "service_state": "Andhra Pradesh",
    }
    data.update(overrides)
    return data


def create_admin(client):
    with Session(app.state.test_engine) as session:
        admin = User(
            full_name="Platform Administrator",
            email="admin@example.com",
            password_hash=hash_password("An-extra-strong-admin-password-2026"),
            role="admin",
            account_status="active",
        )
        session.add(admin)
        session.commit()
    response = client.post("/api/v1/auth/login", json={
        "identifier": "admin@example.com",
        "password": "An-extra-strong-admin-password-2026",
    })
    assert response.status_code == 200
    return response.json()["access_token"]


def test_owner_application_stays_pending_until_admin_approval(client):
    application = client.post("/api/v1/auth/register-owner", json=owner_payload())
    assert application.status_code == 201
    data = application.json()
    assert data["account_status"] == "pending"
    assert data["verification_status"] == "pending"

    blocked_login = client.post("/api/v1/auth/login", json={
        "identifier": "owner@example.com",
        "password": "A-strong-password-123",
    })
    assert blocked_login.status_code == 403
    assert "awaiting review" in blocked_login.json()["detail"]

    status_response = client.post("/api/v1/auth/owner-application/status", json={
        "identifier": "owner@example.com",
        "password": "A-strong-password-123",
    })
    assert status_response.status_code == 200
    assert status_response.json()["verification_status"] == "pending"

    admin_token = create_admin(client)
    applications = client.get(
        "/api/v1/admin/owner-applications",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert applications.status_code == 200
    assert len(applications.json()) == 1
    assert applications.json()[0]["owner_id"] == data["user_id"]

    approval = client.post(
        f"/api/v1/admin/owner-applications/{data['user_id']}/decision",
        json={"decision": "approve", "expires_on": (date.today() + timedelta(days=365)).isoformat()},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert approval.status_code == 200
    assert approval.json()["verification_status"] == "verified"

    owner_login = client.post("/api/v1/auth/login", json={
        "identifier": "owner@example.com",
        "password": "A-strong-password-123",
    })
    assert owner_login.status_code == 200
    assert owner_login.json()["user"]["role"] == "owner"


def test_admin_can_reject_owner_application(client):
    application = client.post("/api/v1/auth/register-owner", json=owner_payload())
    owner_id = application.json()["user_id"]
    admin_token = create_admin(client)

    rejected = client.post(
        f"/api/v1/admin/owner-applications/{owner_id}/decision",
        json={"decision": "reject", "note": "Registration details need correction."},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["verification_status"] == "rejected"

    status_response = client.post("/api/v1/auth/owner-application/status", json={
        "identifier": "owner@example.com",
        "password": "A-strong-password-123",
    })
    assert status_response.status_code == 200
    assert status_response.json()["verification_status"] == "rejected"


def test_owner_registration_rejects_duplicate_contact(client):
    first = client.post("/api/v1/auth/register-owner", json=owner_payload())
    second = client.post("/api/v1/auth/register-owner", json=owner_payload(phone_number="+919876543211"))
    assert first.status_code == 201
    assert second.status_code == 409


def test_farmer_cannot_review_owner_applications(client):
    farmer = client.post("/api/v1/auth/register", json={
        "full_name": "Ravi Farmer",
        "phone_number": "+919999999991",
        "email": "farmer@example.com",
        "password": "A-strong-password-123",
        "preferred_language": "te",
        "accept_terms": True,
    })
    response = client.get(
        "/api/v1/admin/owner-applications",
        headers={"Authorization": f"Bearer {farmer.json()['access_token']}"},
    )
    assert response.status_code == 403


def test_owner_approval_requires_a_future_expiry_date(client):
    application = client.post("/api/v1/auth/register-owner", json=owner_payload())
    admin_token = create_admin(client)
    response = client.post(
        f"/api/v1/admin/owner-applications/{application.json()['user_id']}/decision",
        json={"decision": "approve", "expires_on": date.today().isoformat()},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 422


def test_expired_owner_verification_revokes_existing_sessions(client):
    application = client.post("/api/v1/auth/register-owner", json=owner_payload())
    owner_id = application.json()["user_id"]
    admin_token = create_admin(client)
    approval = client.post(
        f"/api/v1/admin/owner-applications/{owner_id}/decision",
        json={"decision": "approve", "expires_on": (date.today() + timedelta(days=30)).isoformat()},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert approval.status_code == 200

    owner_login = client.post("/api/v1/auth/login", json={
        "identifier": "owner@example.com",
        "password": "A-strong-password-123",
    })
    assert owner_login.status_code == 200
    access_token = owner_login.json()["access_token"]
    refresh_token = owner_login.json()["refresh_token"]

    with Session(app.state.test_engine) as session:
        profile = session.get(OwnerProfile, UUID(owner_id))
        profile.verification_expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        session.commit()

    protected = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert protected.status_code == 403
    assert "expired" in protected.json()["detail"].lower()

    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert refreshed.status_code == 401

    with Session(app.state.test_engine) as session:
        profile = session.get(OwnerProfile, UUID(owner_id))
        owner = session.get(User, UUID(owner_id))
        assert profile.verification_status == "expired"
        assert owner.account_status == "suspended"
