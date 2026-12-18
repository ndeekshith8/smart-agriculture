from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4
import jwt
from pwdlib import PasswordHash
from app.core.config import settings

_password_hash = PasswordHash.recommended()
ALGORITHM = "HS256"

def _secret_key() -> str:
    secret = settings.auth_secret_key
    if not secret or len(secret) < 32:
        raise RuntimeError("AUTH_SECRET_KEY must contain at least 32 characters.")
    if settings.app_env.lower() == "production" and secret.startswith(("development-only-", "replace-with-")):
        raise RuntimeError("A unique production AUTH_SECRET_KEY must be configured.")
    return secret

def hash_password(password: str) -> str:
    return _password_hash.hash(password)

def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hash.verify(password, password_hash)
    except (ValueError, TypeError):
        return False

def create_access_token(user_id: UUID, session_id: UUID) -> tuple[str, int]:
    lifetime = settings.access_token_minutes * 60
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "sid": str(session_id), "type": "access",
        "iat": now, "exp": now + timedelta(seconds=lifetime), "jti": str(uuid4())}
    return jwt.encode(payload, _secret_key(), algorithm=ALGORITHM), lifetime

def create_refresh_token(user_id: UUID, session_id: UUID) -> tuple[str, datetime]:
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_days)
    payload = {"sub": str(user_id), "type": "refresh", "iat": datetime.now(timezone.utc),
        "exp": expires_at, "jti": str(session_id)}
    return jwt.encode(payload, _secret_key(), algorithm=ALGORITHM), expires_at

def decode_token(token: str, expected_type: str) -> dict:
    payload = jwt.decode(token, _secret_key(), algorithms=[ALGORITHM])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Unexpected token type.")
    UUID(payload["sub"])
    UUID(payload["jti"])
    if expected_type == "access":
        UUID(payload["sid"])
    return payload
