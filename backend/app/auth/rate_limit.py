import hashlib
import hmac
import time
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.auth_rate_limit import AuthRateLimit


def _fingerprint(value: str) -> str:
    secret = settings.auth_secret_key
    if not secret:
        raise RuntimeError("AUTH_SECRET_KEY must be configured for authentication rate limiting.")
    return hmac.new(secret.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()


def enforce_login_rate_limit(request: Request, identifier: str, db: Session) -> None:
    """Apply shared PostgreSQL fixed-window limits without storing raw IPs or identifiers."""
    if db.bind is None or db.bind.dialect.name != "postgresql":
        if settings.app_env.lower() == "production":
            raise HTTPException(status_code=503, detail="Sign-in is temporarily unavailable.")
        return

    now = int(time.time())
    db.execute(delete(AuthRateLimit).where(
        AuthRateLimit.updated_at < datetime.now(timezone.utc) - timedelta(days=1)
    ))
    ip = request.client.host if request.client else "unknown"
    normalized_identifier = identifier.strip().lower()
    limits = (
        (_fingerprint(f"login-ip:{ip}"), now // 60, 20, 60),
        (_fingerprint(f"login-pair:{ip}:{normalized_identifier}"), now // 900, 5, 900),
    )

    retry_after = 0
    for key_hash, window_start, maximum, window_seconds in limits:
        statement = (
            insert(AuthRateLimit)
            .values(key_hash=key_hash, window_start=window_start, attempts=1)
            .on_conflict_do_update(
                index_elements=[AuthRateLimit.key_hash],
                set_={
                    "window_start": window_start,
                    "attempts": AuthRateLimit.attempts + 1,
                },
                where=AuthRateLimit.window_start == window_start,
            )
            .returning(AuthRateLimit.attempts, AuthRateLimit.window_start)
        )
        row = db.execute(statement).one_or_none()
        if row is None:
            # Existing row belongs to an older fixed window; reset it atomically.
            reset = (
                insert(AuthRateLimit)
                .values(key_hash=key_hash, window_start=window_start, attempts=1)
                .on_conflict_do_update(
                    index_elements=[AuthRateLimit.key_hash],
                    set_={"window_start": window_start, "attempts": 1},
                )
                .returning(AuthRateLimit.attempts)
            )
            attempts = db.execute(reset).scalar_one()
        else:
            attempts = row.attempts
        if attempts > maximum:
            retry_after = max(retry_after, window_seconds - (now % window_seconds))

    db.commit()
    if retry_after:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many sign-in attempts. Please wait before trying again.",
            headers={"Retry-After": str(retry_after)},
        )
