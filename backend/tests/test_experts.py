from datetime import date, datetime, timedelta, timezone
from uuid import UUID
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import hash_password
from app.db import Base, get_db
from app.main import app
from app.models import AgriculturalExpertProfile, User


@pytest.fixture()
def client(monkeypatch, tmp_path):
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(settings, "auth_secret_key", "test-secret-key-that-is-at-least-32-characters")
    monkeypatch.setattr(settings, "app_env", "test")
    monkeypatch.setattr(settings, "upload_storage_backend", "local")
    monkeypatch.setattr(settings, "upload_storage_path", tmp_path)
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


def register_farmer(client, suffix="1"):
    response = client.post("/api/v1/auth/register", json={
        "full_name": f"Farmer {suffix}",
        "phone_number": f"+9198765432{suffix}0",
        "email": f"farmer{suffix}@example.com",
        "password": "A-strong-password-123",
        "preferred_language": "en",
        "accept_terms": True,
    })
    assert response.status_code == 201
    return response.json()["access_token"]


def create_crop_cycle(client, token):
    headers = {"Authorization": f"Bearer {token}"}
    plot = client.post("/api/v1/farmer/plots", json={
        "soil_type": "red",
        "water_source": "borewell",
        "village": "Bapatla",
        "mandal": "Bapatla",
        "district": "Bapatla",
        "state": "Andhra Pradesh",
    }, headers=headers)
    assert plot.status_code == 201
    cycle = client.post(
        f"/api/v1/farmer/plots/{plot.json()['id']}/crop-cycles",
        json={
            "crop_name": "Paddy",
            "season": "kharif",
            "cultivation_date": date.today().isoformat(),
        },
        headers=headers,
    )
    assert cycle.status_code == 201
    return cycle.json()["id"]


def submit_report(client, farmer_token, cycle_id, consent=True):
    image = BytesIO()
    Image.new("RGB", (300, 300), (80, 140, 70)).save(image, format="JPEG")
    data = {"crop_cycle_id": cycle_id, "farmer_notes": "Brown spots on lower leaves."}
    if consent:
        data["consent_to_expert_review"] = "true"
    return client.post(
        "/api/v1/farmer/disease-reports",
        data=data,
        files={"image": ("crop.jpg", image.getvalue(), "image/jpeg")},
        headers={"Authorization": f"Bearer {farmer_token}"},
    )


def register_expert(client, suffix="1"):
    response = client.post("/api/v1/auth/register-expert", json={
        "full_name": f"Dr Expert {suffix}",
        "phone_number": f"+9198765433{suffix}0",
        "email": f"expert{suffix}@example.com",
        "password": "A-strong-password-123",
        "preferred_language": "en",
        "accept_terms": True,
        "specialization": "Plant pathology",
        "qualification": "M.Sc. Agriculture",
        "institution": "Agricultural University",
        "professional_registration_number": f"REG-{suffix}",
        "service_district": "Guntur",
        "service_state": "Andhra Pradesh",
    })
    assert response.status_code == 201
    return response.json()["user_id"]


def approve_expert(client, admin_token, expert_id):
    response = client.post(
        f"/api/v1/admin/expert-applications/{expert_id}/decision",
        json={"decision": "approve", "expires_on": (date.today() + timedelta(days=180)).isoformat(), "credentials_reviewed": True},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    return response.json()


def expert_token(client, suffix="1"):
    response = client.post("/api/v1/auth/login", json={
        "identifier": f"expert{suffix}@example.com",
        "password": "A-strong-password-123",
    })
    assert response.status_code == 200
    return response.json()["access_token"]


def test_expert_application_waits_for_admin_review(client):
    admin_token = create_admin(client)
    expert_id = register_expert(client)
    pending = client.post("/api/v1/auth/login", json={
        "identifier": "expert1@example.com",
        "password": "A-strong-password-123",
    })
    status_response = client.post("/api/v1/auth/expert-application/status", json={
        "identifier": "expert1@example.com",
        "password": "A-strong-password-123",
    })
    queue = client.get(
        "/api/v1/admin/expert-applications",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert pending.status_code == 403
    assert "awaiting credential review" in pending.json()["detail"]
    assert status_response.status_code == 200
    assert status_response.json()["verification_status"] == "pending"
    assert queue.status_code == 200
    assert queue.json()[0]["expert_id"] == expert_id


def test_admin_can_approve_expert_and_expert_can_sign_in(client):
    admin_token = create_admin(client)
    expert_id = register_expert(client)
    approved = approve_expert(client, admin_token, expert_id)
    token = expert_token(client)
    verified = client.get(
        "/api/v1/admin/verified-experts",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert approved["verification_status"] == "verified"
    assert token
    assert verified.status_code == 200
    assert len(verified.json()) == 1
    assert verified.json()[0]["expert_id"] == expert_id


def test_admin_can_assign_consented_report_and_expert_can_review_it(client):
    admin_token = create_admin(client)
    farmer = register_farmer(client)
    cycle_id = create_crop_cycle(client, farmer)
    report = submit_report(client, farmer, cycle_id, consent=True)
    assert report.status_code == 201
    report_id = report.json()["id"]

    expert_id = register_expert(client)
    approve_expert(client, admin_token, expert_id)
    expert = expert_token(client)

    assignment = client.post(
        f"/api/v1/admin/disease-reports/{report_id}/assign",
        json={"expert_id": expert_id},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    cases = client.get(
        "/api/v1/expert/cases",
        headers={"Authorization": f"Bearer {expert}"},
    )
    image = client.get(
        f"/api/v1/expert/cases/{report_id}/image",
        headers={"Authorization": f"Bearer {expert}"},
    )
    review = client.post(
        f"/api/v1/expert/cases/{report_id}/review",
        json={
            "guidance": "Remove badly affected leaves, avoid overhead watering and monitor new growth. Contact your local agriculture officer if the symptoms spread.",
            "outcome": "guidance_provided",
        },
        headers={"Authorization": f"Bearer {expert}"},
    )
    farmer_history = client.get(
        "/api/v1/farmer/disease-reports",
        headers={"Authorization": f"Bearer {farmer}"},
    )

    assert assignment.status_code == 200
    assert assignment.json()["report_status"] == "under_review"
    assert cases.status_code == 200
    assert len(cases.json()) == 1
    assert cases.json()[0]["village"] == "Bapatla"
    assert image.status_code == 200
    assert image.headers["cache-control"] == "private, no-store"
    assert review.status_code == 200
    assert review.json()["report_status"] == "resolved"
    assert farmer_history.status_code == 200
    assert farmer_history.json()[0]["expert_guidance"].startswith("Remove badly affected leaves")
    assert farmer_history.json()[0]["expert_name"] == "Dr Expert 1"


def test_admin_cannot_assign_report_without_farmer_consent(client):
    admin_token = create_admin(client)
    farmer = register_farmer(client)
    cycle_id = create_crop_cycle(client, farmer)
    report = submit_report(client, farmer, cycle_id, consent=False)
    expert_id = register_expert(client)
    approve_expert(client, admin_token, expert_id)
    response = client.post(
        f"/api/v1/admin/disease-reports/{report.json()['id']}/assign",
        json={"expert_id": expert_id},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 403


def test_expert_cannot_open_a_case_assigned_to_another_expert(client):
    admin_token = create_admin(client)
    farmer = register_farmer(client)
    cycle_id = create_crop_cycle(client, farmer)
    report = submit_report(client, farmer, cycle_id, consent=True)
    expert_one = register_expert(client, "1")
    expert_two = register_expert(client, "2")
    approve_expert(client, admin_token, expert_one)
    approve_expert(client, admin_token, expert_two)
    token_two = expert_token(client, "2")
    client.post(
        f"/api/v1/admin/disease-reports/{report.json()['id']}/assign",
        json={"expert_id": expert_one},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    response = client.get(
        f"/api/v1/expert/cases/{report.json()['id']}/image",
        headers={"Authorization": f"Bearer {token_two}"},
    )
    assert response.status_code == 404


def test_expired_expert_verification_revokes_access(client):
    admin_token = create_admin(client)
    expert_id = register_expert(client)
    approve_expert(client, admin_token, expert_id)
    token = expert_token(client)
    with Session(app.state.test_engine) as session:
        profile = session.get(AgriculturalExpertProfile, UUID(expert_id))
        profile.verification_expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        session.commit()
    response = client.get(
        "/api/v1/expert/cases",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_admin_cannot_approve_expert_without_confirming_credential_review(client):
    admin_token = create_admin(client)
    expert_id = register_expert(client)
    response = client.post(
        f"/api/v1/admin/expert-applications/{expert_id}/decision",
        json={"decision": "approve", "expires_on": (date.today() + timedelta(days=180)).isoformat()},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 422
    assert "original expert credentials" in response.json()["detail"][0]["msg"]


def test_farmer_can_withdraw_consent_and_expert_access_stops(client):
    admin_token = create_admin(client)
    farmer = register_farmer(client)
    cycle_id = create_crop_cycle(client, farmer)
    report = submit_report(client, farmer, cycle_id, consent=True)
    expert_id = register_expert(client)
    approve_expert(client, admin_token, expert_id)
    expert = expert_token(client)
    report_id = report.json()["id"]
    assigned = client.post(
        f"/api/v1/admin/disease-reports/{report_id}/assign",
        json={"expert_id": expert_id},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert assigned.status_code == 200

    withdrawn = client.patch(
        f"/api/v1/farmer/disease-reports/{report_id}/consent",
        json={"consent_to_expert_review": False},
        headers={"Authorization": f"Bearer {farmer}"},
    )
    expert_image = client.get(
        f"/api/v1/expert/cases/{report_id}/image",
        headers={"Authorization": f"Bearer {expert}"},
    )
    expert_cases = client.get(
        "/api/v1/expert/cases",
        headers={"Authorization": f"Bearer {expert}"},
    )
    assert withdrawn.status_code == 200
    assert withdrawn.json()["consent_to_expert_review"] is False
    assert withdrawn.json()["status"] == "closed"
    assert expert_image.status_code == 404
    assert expert_cases.status_code == 200
    assert expert_cases.json() == []


def test_farmer_can_enable_consent_before_assignment(client):
    admin_token = create_admin(client)
    farmer = register_farmer(client)
    cycle_id = create_crop_cycle(client, farmer)
    report = submit_report(client, farmer, cycle_id, consent=False)
    report_id = report.json()["id"]
    enabled = client.patch(
        f"/api/v1/farmer/disease-reports/{report_id}/consent",
        json={"consent_to_expert_review": True},
        headers={"Authorization": f"Bearer {farmer}"},
    )
    queue = client.get(
        "/api/v1/admin/disease-reports",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert enabled.status_code == 200
    assert enabled.json()["consent_to_expert_review"] is True
    assert any(item["report_id"] == report_id for item in queue.json())
