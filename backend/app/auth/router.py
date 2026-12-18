from datetime import datetime, timezone
from uuid import UUID, uuid4
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.auth.dependencies import get_current_user
from app.auth.schemas import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse, UserResponse
from app.core.security import create_access_token, create_refresh_token, decode_token, hash_password, verify_password
from app.db import get_db
from app.models import AuthSession, FarmerProfile, User

router = APIRouter(prefix="/auth", tags=["Authentication"])

def _user_response(user: User) -> UserResponse:
    return UserResponse(id=str(user.id), full_name=user.full_name,
        phone_number=user.phone_number, email=user.email, role=user.role,
        account_status=user.account_status, is_phone_verified=user.is_phone_verified,
        is_email_verified=user.is_email_verified,
        preferred_language=user.farmer_profile.preferred_language if user.farmer_profile else "te")

def _issue_tokens(db: Session, user: User) -> TokenResponse:
    session_id = uuid4()
    access_token, expires_in = create_access_token(user.id)
    refresh_token, expires_at = create_refresh_token(user.id, session_id)
    db.add(AuthSession(id=session_id, user_id=user.id, expires_at=expires_at))
    db.flush()
    return TokenResponse(access_token=access_token, refresh_token=refresh_token,
                          expires_in=expires_in, user=_user_response(user))

@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    conditions = []
    if payload.phone_number:
        conditions.append(User.phone_number == payload.phone_number)
    if payload.email:
        conditions.append(User.email == str(payload.email).lower())
    if db.scalar(select(User).where(or_(*conditions))):
        raise HTTPException(status_code=409, detail="An account already exists with these details.")
    user = User(full_name=payload.full_name, phone_number=payload.phone_number,
        email=str(payload.email).lower() if payload.email else None,
        password_hash=hash_password(payload.password), role="farmer", account_status="active",
        is_phone_verified=False, is_email_verified=False)
    user.farmer_profile = FarmerProfile(preferred_language=payload.preferred_language,
                                        consent_to_terms_at=datetime.now(timezone.utc))
    db.add(user)
    try:
        db.flush()
        response = _issue_tokens(db, user)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account already exists with these details.")
    return response

@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    identifier = payload.identifier.strip()
    user = db.scalar(select(User).where(or_(User.email == identifier.lower(),
                                            User.phone_number == identifier)))
    if user is None or user.password_hash is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="The login details are incorrect.")
    if user.account_status != "active":
        raise HTTPException(status_code=403, detail="This account is not currently active.")
    response = _issue_tokens(db, user)
    db.commit()
    return response

@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    try:
        claims = decode_token(payload.refresh_token, "refresh")
        session_id, user_id = UUID(claims["jti"]), UUID(claims["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")
    auth_session = db.get(AuthSession, session_id)
    now = datetime.now(timezone.utc)
    if auth_session is None or auth_session.user_id != user_id or auth_session.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Refresh session is no longer valid.")
    expiry = auth_session.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if expiry <= now:
        raise HTTPException(status_code=401, detail="Refresh session has expired.")
    user = db.get(User, user_id)
    if user is None or user.account_status != "active":
        raise HTTPException(status_code=401, detail="Account is unavailable.")
    auth_session.revoked_at = now
    response = _issue_tokens(db, user)
    db.commit()
    return response

@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: RefreshRequest, current_user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    try:
        claims = decode_token(payload.refresh_token, "refresh")
        session_id = UUID(claims["jti"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid refresh token.")
    auth_session = db.get(AuthSession, session_id)
    if auth_session and auth_session.user_id == current_user.id and auth_session.revoked_at is None:
        auth_session.revoked_at = datetime.now(timezone.utc)
        db.commit()
    return None

@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    return _user_response(current_user)
