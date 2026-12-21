import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import hash_password
from app.db import Base, get_db
from app.main import app
from app.models import AuditLog, User


def test_audit_events_are_created_and_admin_only(monkeypatch):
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
    try:
        with TestClient(app) as client:
            farmer = client.post("/api/v1/auth/register", json={
                "full_name": "Audit Test Farmer",
                "phone_number": "+919876543210",
                "email": "audit-farmer@example.com",
                "password": "A-strong-password-123",
                "preferred_language": "en",
                "accept_terms": True,
            })
            assert farmer.status_code == 201
            owner_application = client.post("/api/v1/auth/register-owner", json={
                "full_name": "Audit Equipment Owner",
                "phone_number": "+919876543211",
                "email": "audit-owner@example.com",
                "password": "A-strong-password-123",
                "preferred_language": "en",
                "accept_terms": True,
                "service_village": "Bapatla",
                "service_mandal": "Bapatla",
                "service_district": "Bapatla",
                "service_state": "Andhra Pradesh",
            })
            assert owner_application.status_code == 201
            expert_application = client.post("/api/v1/auth/register-expert", json={
                "full_name": "Audit Agriculture Expert",
                "phone_number": "+919876543212",
                "email": "audit-expert@example.com",
                "password": "A-strong-password-123",
                "preferred_language": "en",
                "accept_terms": True,
                "specialization": "Crop pathology",
                "qualification": "MSc Agriculture",
                "institution": "Agricultural University",
            })
            assert expert_application.status_code == 201
            farmer_token = farmer.json()["access_token"]
            farmer_login = client.post("/api/v1/auth/login", json={
                "identifier": "audit-farmer@example.com",
                "password": "A-strong-password-123",
            })
            assert farmer_login.status_code == 200

            failed_login = client.post("/api/v1/auth/login", json={
                "identifier": "audit-farmer@example.com",
                "password": "incorrect-password",
            })
            assert failed_login.status_code == 401

            farmer_events = client.get(
                "/api/v1/admin/audit-logs",
                headers={"Authorization": f"Bearer {farmer_token}"},
            )
            assert farmer_events.status_code == 403

            with Session(engine) as session:
                admin = User(
                    full_name="Audit Administrator",
                    email="audit-admin@example.com",
                    password_hash=hash_password("An-extra-strong-admin-password-2026"),
                    role="admin",
                    account_status="active",
                )
                session.add(admin)
                session.commit()

            admin_login = client.post("/api/v1/auth/login", json={
                "identifier": "audit-admin@example.com",
                "password": "An-extra-strong-admin-password-2026",
            })
            assert admin_login.status_code == 200
            admin_token = admin_login.json()["access_token"]

            listing = client.get(
                "/api/v1/admin/audit-logs?limit=100",
                headers={"Authorization": f"Bearer {admin_token}"},
            )
            assert listing.status_code == 200
            events = listing.json()
            actions = {item["action"] for item in events}
            assert "account.registered" in actions
            assert "account.owner_application_submitted" in actions
            assert "account.expert_application_submitted" in actions
            assert "auth.login_succeeded" in actions
            assert "auth.login_failed" in actions
            failed_event = next(item for item in events if item["action"] == "auth.login_failed")
            assert failed_event["actor_id"] is None
            assert failed_event["actor_role"] == "system"
            assert failed_event["resource_id"] is None
            assert failed_event["details"] == {"decision": "invalid_credentials"}
            assert all("password" not in item["details"] for item in events)
            assert all("phone_number" not in item["details"] for item in events)

            limited = client.get(
                "/api/v1/admin/audit-logs?limit=1000&offset=-5",
                headers={"Authorization": f"Bearer {admin_token}"},
            )
            assert limited.status_code == 200
            assert len(limited.json()) <= 100

            with Session(engine) as session:
                rows = session.scalars(select(AuditLog)).all()
                assert len(rows) >= 5
                assert all(row.actor_role in {"farmer", "owner", "expert", "admin", "system"} for row in rows)
                registration_events = [
                    row for row in rows
                    if row.action in {"account.owner_application_submitted", "account.expert_application_submitted"}
                ]
                assert len(registration_events) == 2
                assert all(row.details == {"verification_status": "pending"} for row in registration_events)
                event_id = rows[0].id
                event = session.get(AuditLog, event_id)
                event.action = "tampered"
                with pytest.raises(ValueError, match="immutable"):
                    session.commit()
                session.rollback()
                event = session.get(AuditLog, event_id)
                session.delete(event)
                with pytest.raises(ValueError, match="cannot be deleted"):
                    session.commit()
                session.rollback()
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()
        del app.state.test_engine
