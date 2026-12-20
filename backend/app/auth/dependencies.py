from datetime import datetime, timezone
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.auth.cookies import ACCESS_COOKIE, require_csrf
from app.core.security import decode_token
from app.db import get_db
from app.models import AgriculturalExpertProfile, AuthSession, OwnerProfile, User

_bearer = HTTPBearer(auto_error=False)


def expire_owner_verification_if_needed(db: Session, user: User) -> bool:
    if user.role != "owner":
        return False
    profile = db.get(OwnerProfile, user.id)
    if profile is None or profile.verification_status != "verified":
        return False
    expiry = profile.verification_expires_at
    if expiry is not None and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if expiry is not None and expiry > datetime.now(timezone.utc):
        return False

    now = datetime.now(timezone.utc)
    profile.verification_status = "expired"
    profile.verification_note = "Owner verification period has ended."
    user.account_status = "suspended"
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
    return True


def expire_expert_verification_if_needed(db: Session, user: User) -> bool:
    if user.role != "expert":
        return False
    profile = db.get(AgriculturalExpertProfile, user.id)
    if profile is None or profile.verification_status != "verified":
        return False
    expiry = profile.verification_expires_at
    if expiry is not None and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if expiry is not None and expiry > datetime.now(timezone.utc):
        return False

    now = datetime.now(timezone.utc)
    profile.verification_status = "expired"
    profile.verification_note = "Expert verification period has ended."
    user.account_status = "suspended"
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
    return True


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    token = credentials.credentials if credentials is not None else request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required.")
    if credentials is None and request.method not in {"GET", "HEAD", "OPTIONS"}:
        require_csrf(request)
    try:
        payload = decode_token(token, "access")
        user_id, session_id = UUID(payload["sub"]), UUID(payload["sid"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid or expired access token.")

    auth_session = db.get(AuthSession, session_id)
    if (
        auth_session is None
        or auth_session.user_id != user_id
        or auth_session.revoked_at is not None
    ):
        raise HTTPException(status_code=401, detail="Session is no longer valid.")
    session_expiry = auth_session.expires_at
    if session_expiry.tzinfo is None:
        session_expiry = session_expiry.replace(tzinfo=timezone.utc)
    if session_expiry <= datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session has expired.")

    user = db.get(User, user_id)
    if user is None or user.account_status != "active":
        raise HTTPException(status_code=401, detail="Account is unavailable.")
    if user.role == "owner":
        if expire_owner_verification_if_needed(db, user):
            raise HTTPException(
                status_code=403,
                detail="Owner verification has expired. Contact support to renew it.",
            )
        profile = db.get(OwnerProfile, user.id)
        if profile is None or profile.verification_status != "verified":
            raise HTTPException(
                status_code=403,
                detail="A verified owner account is required.",
            )
    if user.role == "expert":
        if expire_expert_verification_if_needed(db, user):
            raise HTTPException(status_code=403, detail="Expert verification has expired. Contact support to renew it.")
        profile = db.get(AgriculturalExpertProfile, user.id)
        if profile is None or profile.verification_status != "verified":
            raise HTTPException(status_code=403, detail="A verified agricultural expert account is required.")
    return user


def require_roles(*allowed_roles: str):
    def role_dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
        return user
    return role_dependency
