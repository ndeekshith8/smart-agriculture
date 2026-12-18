from datetime import date, timedelta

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
from app.models import User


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


def register_farmer(client):
    response = client.post("/api/v1/auth/register", json={
        "full_name": "Ravi Kumar",
        "phone_number": "+919876543210",
        "email": "ravi@example.com",
        "password": "A-strong-password-123",
        "preferred_language": "en",
        "accept_terms": True,
    })
    assert response.status_code == 201
    return response.json()["access_token"]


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


def price_payload(**overrides):
    data = {
        "crop_name": "Paddy",
        "variety": "Common",
        "grade": "FAQ",
        "market_name": "Guntur Market",
        "district": "Guntur",
        "state": "Andhra Pradesh",
        "min_price": "2100.00",
        "max_price": "2350.00",
        "modal_price": "2250.00",
        "price_unit": "quintal",
        "published_on": date.today().isoformat(),
        "source_name": "AGMARKNET",
        "source_url": "https://agmarknet.gov.in/",
        "notes": "Market bulletin entry.",
    }
    data.update(overrides)
    return data


def test_admin_can_publish_market_price_and_farmer_can_search(client):
    admin_token = create_admin(client)
    farmer_token = register_farmer(client)
    created = client.post(
        "/api/v1/admin/market-prices",
        json=price_payload(),
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert created.status_code == 201
    assert created.json()["price_unit"] == "quintal"
    assert created.json()["is_stale"] is False
    admin_records = client.get(
        "/api/v1/admin/market-prices",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_records.status_code == 200
    assert len(admin_records.json()) == 1

    response = client.get(
        "/api/v1/market/prices?crop_name=paddy&district=Guntur",
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["modal_price"] == "2250.00"
    assert response.json()[0]["source_name"] == "AGMARKNET"


def test_duplicate_market_price_record_is_rejected(client):
    admin_token = create_admin(client)
    headers = {"Authorization": f"Bearer {admin_token}"}
    first = client.post("/api/v1/admin/market-prices", json=price_payload(), headers=headers)
    second = client.post("/api/v1/admin/market-prices", json=price_payload(), headers=headers)
    assert first.status_code == 201
    assert second.status_code == 409


def test_invalid_market_price_range_is_rejected(client):
    admin_token = create_admin(client)
    response = client.post(
        "/api/v1/admin/market-prices",
        json=price_payload(modal_price="2400.00"),
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 422


def test_market_prices_require_farmer_role(client):
    response = client.get("/api/v1/market/prices")
    assert response.status_code == 401


def test_profit_estimate_calculates_revenue_costs_and_breakeven(client):
    farmer_token = register_farmer(client)
    response = client.post(
        "/api/v1/market/profit-estimate",
        json={
            "crop_name": "Paddy",
            "quantity_quintals": "100",
            "selling_price_per_quintal": "2300",
            "transport_cost": "8000",
            "loading_unloading_cost": "1000",
            "mandi_fees": "500",
            "weighing_cost": "200",
            "toll_cost": "300",
            "spoilage_cost": "1000",
            "other_costs": "0",
        },
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["gross_revenue"] == "230000.00"
    assert data["total_costs"] == "11000.00"
    assert data["estimated_net_profit"] == "219000.00"
    assert data["breakeven_price_per_quintal"] == "110.00"


def test_profit_estimate_rejects_zero_quantity(client):
    farmer_token = register_farmer(client)
    response = client.post(
        "/api/v1/market/profit-estimate",
        json={
            "crop_name": "Paddy",
            "quantity_quintals": "0",
            "selling_price_per_quintal": "2300",
        },
        headers={"Authorization": f"Bearer {farmer_token}"},
    )
    assert response.status_code == 422


def test_old_market_price_is_marked_stale(client):
    admin_token = create_admin(client)
    old_date = (date.today() - timedelta(days=10)).isoformat()
    response = client.post(
        "/api/v1/admin/market-prices",
        json=price_payload(published_on=old_date),
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 201
    assert response.json()["is_stale"] is True
