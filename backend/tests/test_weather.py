from datetime import date, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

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
    monkeypatch.setattr(settings, "weather_provider", "open_meteo")
    monkeypatch.setattr(settings, "weather_commercial_license_confirmed", False)
    monkeypatch.setattr(settings, "weather_api_key", None)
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


def farmer_token(client):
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


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


def test_weather_location_search_returns_indian_locations(client, monkeypatch):
    token = farmer_token(client)
    calls = []

    def fake_get(url, params, timeout):
        calls.append((url, params, timeout))
        return FakeResponse({"results": [
            {
                "name": "Bapatla",
                "admin1": "Andhra Pradesh",
                "admin2": "Bapatla",
                "country": "India",
                "country_code": "IN",
                "latitude": 15.904,
                "longitude": 80.467,
                "timezone": "Asia/Kolkata",
            },
            {
                "name": "Other Country",
                "country": "Other",
                "country_code": "XX",
                "latitude": 10,
                "longitude": 10,
            },
        ]})

    monkeypatch.setattr("app.weather.router.httpx.get", fake_get)
    response = client.get(
        "/api/v1/weather/locations?name=Bapatla%2C%20Bapatla%2C%20Guntur%2C%20Andhra%20Pradesh",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert len(response.json()["results"]) == 1
    assert response.json()["results"][0]["name"] == "Bapatla"
    assert calls[0][1]["countryCode"] == "IN"
    assert calls[0][1]["name"] == "Bapatla, Andhra Pradesh"


def test_weather_forecast_returns_current_and_seven_day_data(client, monkeypatch):
    token = farmer_token(client)

    def fake_get(url, params, timeout):
        return FakeResponse({
            "timezone": "Asia/Kolkata",
            "utc_offset_seconds": 19800,
            "current": {
                "time": "2026-12-18T15:00",
                "temperature_2m": 28.4,
                "relative_humidity_2m": 62,
                "apparent_temperature": 30.1,
                "precipitation": 0,
                "rain": 0,
                "weather_code": 1,
                "wind_speed_10m": 12.5,
            },
            "daily": {
                "time": [(date.today() + timedelta(days=i)).isoformat() for i in range(7)],
                "weather_code": [1, 2, 3, 45, 61, 2, 1],
                "temperature_2m_max": [31, 30, 29, 28, 27, 30, 31],
                "temperature_2m_min": [22, 22, 21, 21, 20, 21, 22],
                "precipitation_sum": [0, 0, 0, 0, 3.2, 0, 0],
                "precipitation_probability_max": [0, 10, 20, 30, 60, 10, 0],
            },
        })

    monkeypatch.setattr("app.weather.router.httpx.get", fake_get)
    response = client.get(
        "/api/v1/weather/forecast?latitude=15.904&longitude=80.467&location_name=Bapatla&admin1=Andhra%20Pradesh&admin2=Bapatla",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["current"]["temperature_c"] == 28.4
    assert data["current"]["humidity_percent"] == 62
    assert data["current"]["time"].endswith("+05:30")
    assert len(data["daily"]) == 7
    assert data["attribution"] == "Weather data by Open-Meteo.com"


def test_weather_is_not_available_when_provider_is_disabled(client, monkeypatch):
    token = farmer_token(client)
    monkeypatch.setattr(settings, "weather_provider", "disabled")
    response = client.get(
        "/api/v1/weather/locations?name=Bapatla",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 503


def test_production_weather_requires_commercial_license_and_key(client, monkeypatch):
    token = farmer_token(client)
    monkeypatch.setattr(settings, "app_env", "production")
    response = client.get(
        "/api/v1/weather/locations?name=Bapatla",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 503
    assert "commercial weather data licence" in response.json()["detail"]


def test_weather_endpoints_require_farmer_authentication(client):
    response = client.get("/api/v1/weather/locations?name=Bapatla")
    assert response.status_code == 401


def test_weather_forecast_rejects_coordinates_outside_india(client):
    token = farmer_token(client)
    response = client.get(
        "/api/v1/weather/forecast?latitude=45&longitude=80&location_name=Outside",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422


def test_weather_provider_timeout_returns_controlled_error(client, monkeypatch):
    token = farmer_token(client)

    def fake_get(url, params, timeout):
        raise httpx.TimeoutException("provider timeout")

    monkeypatch.setattr("app.weather.router.httpx.get", fake_get)
    response = client.get(
        "/api/v1/weather/locations?name=Bapatla",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 502
    assert "temporarily unavailable" in response.json()["detail"]


def test_production_weather_rejects_unlicensed_public_endpoint(client, monkeypatch):
    token = farmer_token(client)
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "weather_commercial_license_confirmed", True)
    monkeypatch.setattr(settings, "weather_api_key", "test-key")
    monkeypatch.setattr(settings, "weather_forecast_url", "https://customer-api.open-meteo.com/v1/forecast")
    response = client.get(
        "/api/v1/weather/locations?name=Bapatla",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 503
    assert "licensed commercial geocoding endpoint" in response.json()["detail"]


def test_production_weather_uses_configured_commercial_credentials(client, monkeypatch):
    token = farmer_token(client)
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "weather_commercial_license_confirmed", True)
    monkeypatch.setattr(settings, "weather_api_key", "licensed-test-key")
    monkeypatch.setattr(
        settings,
        "weather_forecast_url",
        "https://customer-api.open-meteo.com/v1/forecast",
    )
    monkeypatch.setattr(
        settings,
        "weather_geocoding_url",
        "https://customer-geocoding-api.open-meteo.com/v1/search",
    )
    calls = []

    def fake_get(url, params, timeout):
        calls.append(params)
        return FakeResponse({"results": []})

    monkeypatch.setattr("app.weather.router.httpx.get", fake_get)
    response = client.get(
        "/api/v1/weather/locations?name=Bapatla",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert calls[0]["apikey"] == "licensed-test-key"
