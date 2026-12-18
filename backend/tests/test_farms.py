import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app import models
from app.core.config import settings
from app.db import Base, get_db
from app.main import app

@pytest.fixture()
def client(monkeypatch):
    engine = create_engine("sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False}, poolclass=StaticPool)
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

def create_farmer(client, name, phone, email):
    response = client.post("/api/v1/auth/register", json={
        "full_name": name, "phone_number": phone, "email": email,
        "password": "A-strong-password-123", "preferred_language": "te",
        "accept_terms": True})
    assert response.status_code == 201
    return response.json()["access_token"]

def plot_payload(**overrides):
    data = {"soil_type":"black", "water_source":"borewell",
        "village":"Kothapalli", "mandal":"Bapatla",
        "district":"Bapatla", "state":"Andhra Pradesh"}
    data.update(overrides)
    return data

def test_farmer_can_save_soil_water_and_location(client):
    token = create_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    response = client.post("/api/v1/farmer/plots", json=plot_payload(),
        headers={"Authorization":f"Bearer {token}"})
    assert response.status_code == 201
    saved = response.json()
    assert saved["soil_type"] == "black"
    assert saved["water_source"] == "borewell"
    assert saved["village"] == "Kothapalli"
    listed = client.get("/api/v1/farmer/plots",
        headers={"Authorization":f"Bearer {token}"})
    assert len(listed.json()) == 1

def test_farmer_can_select_crop_and_start_progress(client):
    token = create_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    headers = {"Authorization":f"Bearer {token}"}
    plot = client.post("/api/v1/farmer/plots", json=plot_payload(), headers=headers).json()
    cycle = client.post(f"/api/v1/farmer/plots/{plot['id']}/crop-cycles",
        json={"crop_name":"Paddy", "season":"kharif", "cultivation_date":"2026-06-15"},
        headers=headers)
    assert cycle.status_code == 201
    assert cycle.json()["crop_name"] == "Paddy"
    assert cycle.json()["status"] == "active"

def test_farmer_cannot_read_another_farmers_plot(client):
    first_token = create_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    second_token = create_farmer(client, "Sita Devi", "+919876543211", "sita@example.com")
    plot = client.post("/api/v1/farmer/plots", json=plot_payload(),
        headers={"Authorization":f"Bearer {first_token}"}).json()
    response = client.get(f"/api/v1/farmer/plots/{plot['id']}",
        headers={"Authorization":f"Bearer {second_token}"})
    assert response.status_code == 404

def test_invalid_soil_or_water_value_is_rejected(client):
    token = create_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    response = client.post("/api/v1/farmer/plots",
        json=plot_payload(soil_type="unknown", water_source="unknown"),
        headers={"Authorization":f"Bearer {token}"})
    assert response.status_code == 422

def test_farmer_cannot_create_crop_for_another_plot(client):
    first_token = create_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    second_token = create_farmer(client, "Sita Devi", "+919876543211", "sita@example.com")
    plot = client.post("/api/v1/farmer/plots", json=plot_payload(),
        headers={"Authorization":f"Bearer {first_token}"}).json()
    response = client.post(f"/api/v1/farmer/plots/{plot['id']}/crop-cycles",
        json={"crop_name":"Maize", "season":"rabi"},
        headers={"Authorization":f"Bearer {second_token}"})
    assert response.status_code == 404

def test_harvest_date_before_cultivation_is_rejected(client):
    token = create_farmer(client, "Ravi Kumar", "+919876543210", "ravi@example.com")
    headers = {"Authorization":f"Bearer {token}"}
    plot = client.post("/api/v1/farmer/plots", json=plot_payload(), headers=headers).json()
    response = client.post(f"/api/v1/farmer/plots/{plot['id']}/crop-cycles",
        json={"crop_name":"Maize", "season":"rabi", "cultivation_date":"2026-08-01",
              "expected_harvest_date":"2026-07-01"}, headers=headers)
    assert response.status_code == 422

def test_farmer_endpoints_require_authentication(client):
    response = client.get("/api/v1/farmer/plots")
    assert response.status_code == 401
