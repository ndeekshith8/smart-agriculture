from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_liveness_returns_alive():
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_readiness_confirms_database_connection():
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}


def test_root_returns_api_message():
    response = client.get("/")

    assert response.status_code == 200
    assert "Smart Agriculture API" in response.json()["message"]
