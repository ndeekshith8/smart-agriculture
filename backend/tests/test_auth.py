import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app import models
from app.auth.cookies import require_csrf
from app.auth.sms import Msg91SmsSender, UnconfiguredSmsSender, get_sms_sender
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

def payload(**overrides):
    data = {"full_name":"Ravi Kumar","phone_number":"+91 9876543210",
        "email":"ravi@example.com","password":"A-strong-password-123",
        "preferred_language":"te","accept_terms":True}
    data.update(overrides)
    return data

def test_registration_creates_farmer_and_tokens(client):
    response = client.post("/api/v1/auth/register", json=payload())
    assert response.status_code == 201
    data = response.json()
    assert data["user"]["role"] == "farmer"
    assert data["user"]["is_phone_verified"] is False
    profile = client.get("/api/v1/auth/me",
        headers={"Authorization":f"Bearer {data['access_token']}"})
    assert profile.status_code == 200
    assert profile.json()["full_name"] == "Ravi Kumar"

def test_registration_ignores_client_role(client):
    response = client.post("/api/v1/auth/register", json=payload(role="admin"))
    assert response.status_code == 201
    assert response.json()["user"]["role"] == "farmer"

def test_duplicate_contact_is_rejected(client):
    client.post("/api/v1/auth/register", json=payload())
    response = client.post("/api/v1/auth/register", json=payload())
    assert response.status_code == 409

def test_login_rejects_wrong_password(client):
    client.post("/api/v1/auth/register", json=payload())
    response = client.post("/api/v1/auth/login",
        json={"identifier":"ravi@example.com","password":"wrong-password"})
    assert response.status_code == 401

def test_refresh_rotates_and_rejects_reuse(client):
    client.post("/api/v1/auth/register", json=payload())
    login = client.post("/api/v1/auth/login",
        json={"identifier":"+919876543210","password":"A-strong-password-123"})
    old_token = login.json()["refresh_token"]
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token":old_token})
    assert refreshed.status_code == 200
    assert refreshed.json()["refresh_token"] != old_token
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token":old_token})
    assert reused.status_code == 401

def test_logout_revokes_refresh_session(client):
    data = client.post("/api/v1/auth/register", json=payload()).json()
    response = client.post("/api/v1/auth/logout",
        json={"refresh_token":data["refresh_token"]},
        headers={"Authorization":f"Bearer {data['access_token']}"})
    assert response.status_code == 204
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token":data["refresh_token"]})
    assert refreshed.status_code == 401

def test_me_requires_authentication(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_farmer_can_update_and_retrieve_preferred_language(client):
    registration = client.post("/api/v1/auth/register", json=payload())
    token = registration.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    updated = client.patch(
        "/api/v1/auth/preferences",
        json={"preferred_language": "hi"},
        headers=headers,
    )
    profile = client.get("/api/v1/auth/me", headers=headers)
    assert updated.status_code == 200
    assert updated.json()["preferred_language"] == "hi"
    assert profile.status_code == 200
    assert profile.json()["preferred_language"] == "hi"


def test_language_preference_rejects_unsupported_language(client):
    registration = client.post("/api/v1/auth/register", json=payload())
    token = registration.json()["access_token"]
    response = client.patch(
        "/api/v1/auth/preferences",
        json={"preferred_language": "ta"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422


def test_cookie_session_uses_httponly_tokens_and_requires_csrf(client, monkeypatch):
    monkeypatch.setattr(settings, "auth_cookie_mode", True)
    monkeypatch.setattr(settings, "auth_cookie_secure", False)

    registered = client.post("/api/v1/auth/register", json=payload())
    assert registered.status_code == 201
    data = registered.json()
    assert data["token_type"] == "cookie"
    assert data["access_token"] is None
    assert data["refresh_token"] is None
    assert "HttpOnly" in registered.headers.get("set-cookie", "")
    assert client.get("/api/v1/auth/me").status_code == 200

    csrf_token = client.cookies.get("sa_csrf")
    assert csrf_token
    denied = client.patch(
        "/api/v1/auth/preferences",
        json={"preferred_language": "hi"},
    )
    assert denied.status_code == 403

    headers = {
        "X-CSRF-Token": csrf_token,
        "Origin": settings.frontend_origin,
    }
    wrong_origin = client.patch(
        "/api/v1/auth/preferences",
        json={"preferred_language": "hi"},
        headers={"X-CSRF-Token": csrf_token, "Origin": "https://attacker.example"},
    )
    assert wrong_origin.status_code == 403

    cross_site = client.patch(
        "/api/v1/auth/preferences",
        json={"preferred_language": "hi"},
        headers={**headers, "Sec-Fetch-Site": "cross-site"},
    )
    assert cross_site.status_code == 403

    updated = client.patch(
        "/api/v1/auth/preferences",
        json={"preferred_language": "hi"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["preferred_language"] == "hi"

    refreshed = client.post("/api/v1/auth/refresh", headers=headers)
    assert refreshed.status_code == 200
    assert refreshed.json()["token_type"] == "cookie"
    assert refreshed.json()["access_token"] is None
    assert client.get("/api/v1/auth/me").status_code == 200

    new_csrf = client.cookies.get("sa_csrf")
    logged_out = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": new_csrf, "Origin": settings.frontend_origin},
    )
    assert logged_out.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401



def test_csrf_signature_rejects_forged_cookie_value(monkeypatch):
    monkeypatch.setattr(settings, "auth_secret_key", "test-secret-key-that-is-at-least-32-characters")
    forged_token = "attacker-controlled-nonce." + ("0" * 64)
    request = Request({
        "type": "http",
        "http_version": "1.1",
        "method": "PATCH",
        "scheme": "http",
        "path": "/api/v1/auth/preferences",
        "raw_path": b"/api/v1/auth/preferences",
        "query_string": b"",
        "headers": [
            (b"cookie", f"sa_csrf={forged_token}".encode()),
            (b"x-csrf-token", forged_token.encode()),
        ],
        "client": ("testclient", 12345),
        "server": ("testserver", 80),
    })
    with pytest.raises(HTTPException) as error:
        require_csrf(request)
    assert error.value.status_code == 403



class _CapturingSmsSender:
    def __init__(self):
        self.sent = []

    def send_verification_code(self, phone_number, code):
        self.sent.append((phone_number, code))


def _auth_headers(client):
    registered = client.post("/api/v1/auth/register", json=payload())
    assert registered.status_code == 201
    return {"Authorization": f"Bearer {registered.json()['access_token']}"}


def test_phone_verification_fails_closed_without_sms_provider(client):
    headers = _auth_headers(client)
    response = client.post("/api/v1/auth/phone-verification/request", headers=headers)
    assert response.status_code == 503
    profile = client.get("/api/v1/auth/me", headers=headers)
    assert profile.json()["is_phone_verified"] is False


def test_phone_verification_sends_no_code_in_api_and_is_single_use(client):
    sender = _CapturingSmsSender()
    app.dependency_overrides[get_sms_sender] = lambda: sender
    headers = _auth_headers(client)

    requested = client.post("/api/v1/auth/phone-verification/request", headers=headers)
    assert requested.status_code == 202
    data = requested.json()
    assert "code" not in data
    assert len(sender.sent) == 1
    assert sender.sent[0][0] == "+919876543210"
    code = sender.sent[0][1]
    assert len(code) == 6 and code.isdigit()

    verified = client.post(
        "/api/v1/auth/phone-verification/verify",
        headers=headers,
        json={"challenge_id": data["challenge_id"], "code": code},
    )
    assert verified.status_code == 200
    assert verified.json()["verified"] is True
    profile = client.get("/api/v1/auth/me", headers=headers)
    assert profile.json()["is_phone_verified"] is True

    reused = client.post(
        "/api/v1/auth/phone-verification/verify",
        headers=headers,
        json={"challenge_id": data["challenge_id"], "code": code},
    )
    assert reused.status_code == 400


def test_phone_verification_locks_after_five_incorrect_attempts(client):
    sender = _CapturingSmsSender()
    app.dependency_overrides[get_sms_sender] = lambda: sender
    headers = _auth_headers(client)
    requested = client.post("/api/v1/auth/phone-verification/request", headers=headers)
    challenge_id = requested.json()["challenge_id"]
    actual_code = sender.sent[0][1]
    wrong_code = "000000" if actual_code != "000000" else "000001"

    for _ in range(5):
        response = client.post(
            "/api/v1/auth/phone-verification/verify",
            headers=headers,
            json={"challenge_id": challenge_id, "code": wrong_code},
        )
        assert response.status_code == 400

    correct_after_lock = client.post(
        "/api/v1/auth/phone-verification/verify",
        headers=headers,
        json={"challenge_id": challenge_id, "code": actual_code},
    )
    assert correct_after_lock.status_code == 400
    profile = client.get("/api/v1/auth/me", headers=headers)
    assert profile.json()["is_phone_verified"] is False


def test_phone_verification_resend_cooldown(client):
    sender = _CapturingSmsSender()
    app.dependency_overrides[get_sms_sender] = lambda: sender
    headers = _auth_headers(client)
    first = client.post("/api/v1/auth/phone-verification/request", headers=headers)
    second = client.post("/api/v1/auth/phone-verification/request", headers=headers)
    assert first.status_code == 202
    assert second.status_code == 429
    assert len(sender.sent) == 1



def test_msg91_sender_sends_backend_generated_otp(monkeypatch):
    captured = {}

    class _Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"type": "success", "request_id": "provider-request-id"}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return _Response()

    monkeypatch.setattr("app.auth.sms.httpx.post", fake_post)
    sender = Msg91SmsSender(authkey="test-authkey", template_id="approved-template")
    sender.send_verification_code("+919876543210", "123456")

    assert captured["url"] == "https://control.msg91.com/api/v5/otp"
    assert captured["params"]["template_id"] == "approved-template"
    assert captured["params"]["mobile"] == "919876543210"
    assert captured["params"]["otp"] == "123456"
    assert captured["params"]["otp_length"] == "6"
    assert captured["params"]["otp_expiry"] == "5"
    assert captured["headers"]["authkey"] == "test-authkey"
    assert captured["timeout"] == 8.0


def test_msg91_sender_rejects_provider_error_without_exposing_details(monkeypatch):
    class _Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"type": "error", "message": "sensitive provider detail"}

    monkeypatch.setattr("app.auth.sms.httpx.post", lambda *args, **kwargs: _Response())
    sender = Msg91SmsSender(authkey="test-authkey", template_id="approved-template")
    with pytest.raises(HTTPException) as error:
        sender.send_verification_code("+919876543210", "123456")
    assert error.value.status_code == 503
    assert "sensitive provider detail" not in error.value.detail
    assert "test-authkey" not in error.value.detail


def test_msg91_sender_converts_network_errors_to_service_unavailable(monkeypatch):
    import httpx

    def fail_request(*args, **kwargs):
        raise httpx.TimeoutException("request timed out")

    monkeypatch.setattr("app.auth.sms.httpx.post", fail_request)
    sender = Msg91SmsSender(authkey="test-authkey", template_id="approved-template")
    with pytest.raises(HTTPException) as error:
        sender.send_verification_code("+919876543210", "123456")
    assert error.value.status_code == 503


def test_sms_sender_factory_requires_complete_msg91_configuration(monkeypatch):
    monkeypatch.setattr(settings, "sms_provider", "msg91")
    monkeypatch.setattr(settings, "msg91_authkey", "test-authkey")
    monkeypatch.setattr(settings, "msg91_otp_template_id", "approved-template")
    assert isinstance(get_sms_sender(), Msg91SmsSender)

    monkeypatch.setattr(settings, "msg91_authkey", None)
    assert isinstance(get_sms_sender(), UnconfiguredSmsSender)

    monkeypatch.setattr(settings, "sms_provider", "disabled")
    monkeypatch.setattr(settings, "msg91_authkey", "test-authkey")
    assert isinstance(get_sms_sender(), UnconfiguredSmsSender)


def _verify_registered_phone(client, headers, sender):
    requested = client.post("/api/v1/auth/phone-verification/request", headers=headers)
    assert requested.status_code == 202
    code = sender.sent[-1][1]
    verified = client.post(
        "/api/v1/auth/phone-verification/verify",
        headers=headers,
        json={"challenge_id": requested.json()["challenge_id"], "code": code},
    )
    assert verified.status_code == 200


def test_password_reset_requires_verified_phone_and_revokes_existing_sessions(client, monkeypatch):
    from app.auth import router as auth_router

    sender = _CapturingSmsSender()
    app.dependency_overrides[get_sms_sender] = lambda: sender
    headers = _auth_headers(client)
    _verify_registered_phone(client, headers, sender)

    captured_challenges = []
    original_digest = auth_router._phone_otp_digest

    def capture_reset_challenge(challenge_id, code, purpose="phone-verification"):
        if purpose == "password-reset":
            captured_challenges.append(str(challenge_id))
        return original_digest(challenge_id, code, purpose)

    monkeypatch.setattr(auth_router, "_phone_otp_digest", capture_reset_challenge)
    requested = client.post(
        "/api/v1/auth/password-reset/request",
        json={"phone_number": "+919876543210"},
    )
    assert requested.status_code == 202
    assert "challenge_id" not in requested.json()
    assert captured_challenges
    reset_code = sender.sent[-1][1]

    confirmed = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={
            "challenge_id": captured_challenges[-1],
            "code": reset_code,
            "new_password": "A-new-strong-password-456",
        },
    )
    assert confirmed.status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401

    old_password = client.post(
        "/api/v1/auth/login",
        json={"identifier": "+919876543210", "password": "A-strong-password-123"},
    )
    new_password = client.post(
        "/api/v1/auth/login",
        json={"identifier": "+919876543210", "password": "A-new-strong-password-456"},
    )
    assert old_password.status_code == 401
    assert new_password.status_code == 200


def test_password_reset_request_does_not_disclose_unknown_phone(client):
    sender = _CapturingSmsSender()
    app.dependency_overrides[get_sms_sender] = lambda: sender
    headers = _auth_headers(client)
    _verify_registered_phone(client, headers, sender)

    known = client.post(
        "/api/v1/auth/password-reset/request",
        json={"phone_number": "+919876543210"},
    )
    unknown = client.post(
        "/api/v1/auth/password-reset/request",
        json={"phone_number": "+919876543211"},
    )
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
