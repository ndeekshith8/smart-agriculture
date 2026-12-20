import uuid

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.auth.rate_limit import enforce_auth_attempt_rate_limit
from app.core.config import settings
from app.db import SessionLocal


def _request(ip: str) -> Request:
    return Request({
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/v1/auth/login",
        "raw_path": b"/api/v1/auth/login",
        "query_string": b"",
        "headers": [],
        "client": (ip, 12345),
        "server": ("testserver", 80),
    })


def test_login_pair_limit_returns_retry_after(monkeypatch):
    with SessionLocal() as session:
        if session.bind.dialect.name != "postgresql":
            pytest.skip("Shared rate-limit storage is PostgreSQL-specific.")

    monkeypatch.setattr(settings, "auth_secret_key", "test-secret-key-that-is-at-least-32-characters")
    monkeypatch.setattr(settings, "app_env", "test")
    request = _request("198.51.100.42")
    identifier = f"rate-limit-test-{uuid.uuid4()}@example.test"

    for _ in range(5):
        with SessionLocal() as session:
            enforce_auth_attempt_rate_limit(request, identifier, session)

    with SessionLocal() as session:
        with pytest.raises(HTTPException) as error:
            enforce_auth_attempt_rate_limit(request, identifier, session)

    assert error.value.status_code == 429
    assert int(error.value.headers["Retry-After"]) > 0
