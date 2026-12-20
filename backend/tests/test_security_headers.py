from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app

client = TestClient(app)


def test_responses_include_baseline_security_headers():
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert response.headers["permissions-policy"] == "camera=(self), microphone=(self), geolocation=(self)"


def test_api_responses_include_no_store_headers():
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["pragma"] == "no-cache"


def test_hsts_is_only_added_in_production(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "development")
    development = client.get("/health/live")
    assert "strict-transport-security" not in development.headers

    monkeypatch.setattr(settings, "app_env", "production")
    production = client.get("/health/live")
    assert production.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"
