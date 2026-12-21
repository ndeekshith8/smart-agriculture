from datetime import date
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.db import Base, get_db
from app.main import app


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


def sample_image():
    buffer = BytesIO()
    image = Image.new("RGB", (320, 280), (90, 140, 70))
    exif = Image.Exif()
    exif[271] = "Example camera"
    image.save(buffer, format="JPEG", exif=exif)
    return buffer.getvalue()


def test_farmer_can_submit_private_crop_image_without_fake_diagnosis(client):
    token = register_farmer(client)
    cycle_id = create_crop_cycle(client, token)
    response = client.post(
        "/api/v1/farmer/disease-reports",
        data={"crop_cycle_id": cycle_id, "farmer_notes": "Leaves have spots."},
        files={"image": ("crop.jpg", sample_image(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["crop_name"] == "Paddy"
    assert data["status"] == "submitted"
    assert data["ai_status"] == "not_configured"
    assert data["ai_prediction"] is None
    assert data["ai_confidence"] is None
    assert data["image_available"] is True
    saved_images = list(Path(settings.upload_storage_path).glob("*.jpg"))
    assert len(saved_images) == 1
    with Image.open(saved_images[0]) as saved:
        assert saved.format == "JPEG"
        assert not saved.getexif()


def test_farmer_can_view_their_uploaded_image_and_report_history(client):
    token = register_farmer(client)
    cycle_id = create_crop_cycle(client, token)
    created = client.post(
        "/api/v1/farmer/disease-reports",
        data={"crop_cycle_id": cycle_id},
        files={"image": ("crop.jpg", sample_image(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    report_id = created.json()["id"]
    image = client.get(
        f"/api/v1/farmer/disease-reports/{report_id}/image",
        headers={"Authorization": f"Bearer {token}"},
    )
    history = client.get(
        "/api/v1/farmer/disease-reports",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/jpeg"
    assert image.headers["cache-control"] == "private, no-store"
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["id"] == report_id


def test_farmer_cannot_upload_against_another_farmers_crop_cycle(client):
    farmer_one = register_farmer(client, "1")
    farmer_two = register_farmer(client, "2")
    other_cycle_id = create_crop_cycle(client, farmer_two)
    response = client.post(
        "/api/v1/farmer/disease-reports",
        data={"crop_cycle_id": other_cycle_id},
        files={"image": ("crop.jpg", sample_image(), "image/jpeg")},
        headers={"Authorization": f"Bearer {farmer_one}"},
    )
    assert response.status_code == 404


def test_farmer_cannot_view_another_farmers_image(client):
    farmer_one = register_farmer(client, "1")
    farmer_two = register_farmer(client, "2")
    cycle_id = create_crop_cycle(client, farmer_one)
    created = client.post(
        "/api/v1/farmer/disease-reports",
        data={"crop_cycle_id": cycle_id},
        files={"image": ("crop.jpg", sample_image(), "image/jpeg")},
        headers={"Authorization": f"Bearer {farmer_one}"},
    )
    response = client.get(
        f"/api/v1/farmer/disease-reports/{created.json()['id']}/image",
        headers={"Authorization": f"Bearer {farmer_two}"},
    )
    assert response.status_code == 404


def test_upload_rejects_non_image_files(client):
    token = register_farmer(client)
    cycle_id = create_crop_cycle(client, token)
    response = client.post(
        "/api/v1/farmer/disease-reports",
        data={"crop_cycle_id": cycle_id},
        files={"image": ("notes.txt", b"this is not an image", "text/plain")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 415


def test_upload_rejects_files_over_eight_megabytes(client):
    token = register_farmer(client)
    cycle_id = create_crop_cycle(client, token)
    response = client.post(
        "/api/v1/farmer/disease-reports",
        data={"crop_cycle_id": cycle_id},
        files={"image": ("large.jpg", b"x" * (8 * 1024 * 1024 + 1), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 413


def test_upload_requires_farmer_authentication(client):
    response = client.post(
        "/api/v1/farmer/disease-reports",
        data={"crop_cycle_id": "00000000-0000-0000-0000-000000000000"},
        files={"image": ("crop.jpg", sample_image(), "image/jpeg")},
    )
    assert response.status_code == 401


def test_production_uploads_are_blocked_until_private_object_storage_is_ready(client, monkeypatch):
    token = register_farmer(client)
    cycle_id = create_crop_cycle(client, token)
    monkeypatch.setattr(settings, "app_env", "production")
    response = client.post(
        "/api/v1/farmer/disease-reports",
        data={"crop_cycle_id": cycle_id},
        files={"image": ("crop.jpg", sample_image(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 503
    assert "Private object storage" in response.json()["detail"]
