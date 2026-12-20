from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from uuid import UUID, uuid4

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.cookies import (
    REFRESH_COOKIE, clear_auth_cookies, cookie_auth_enabled, cookie_token_response, require_csrf,
)
from app.auth.dependencies import (
    expire_expert_verification_if_needed, expire_owner_verification_if_needed, get_current_user,
)
from app.auth.rate_limit import enforce_auth_attempt_rate_limit
from app.auth.sms import SmsSender, UnconfiguredSmsSender, get_sms_sender
from app.audit import record_audit_event
from app.core.config import settings
from app.auth.schemas import (
    LanguagePreferenceUpdate, LoginRequest, PasswordResetConfirm, PasswordResetRequest, PhoneVerificationConfirm, PhoneVerificationResult, RefreshRequest, RegisterRequest, TokenResponse, UserResponse,
)
from app.core.security import (
    create_access_token, create_refresh_token, decode_token, hash_password, verify_password,
)
from app.db import get_db
from app.models import AgriculturalExpertProfile, AuthSession, FarmerProfile, OwnerProfile, PhoneVerificationChallenge, User
from app.experts.schemas import (
    ExpertApplicationResponse, ExpertApplicationStatusResponse, ExpertRegisterRequest,
)
from app.owners.schemas import (
    OwnerApplicationResponse, OwnerApplicationStatusResponse, OwnerRegisterRequest,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])

 
def _record_failed_auth_attempt(db: Session) -> None:
    """Record a failed credential check without retaining the submitted identifier or IP."""
    record_audit_event(
        db,
        actor=None,
        action="auth.login_failed",
        resource_type="authentication_attempt",
        details={"decision": "invalid_credentials"},
    )
    db.commit()


def _user_response(user: User) -> UserResponse:
    if user.farmer_profile:
        language = user.farmer_profile.preferred_language
    elif user.owner_profile:
        language = user.owner_profile.preferred_language
    elif user.expert_profile:
        language = user.expert_profile.preferred_language
    else:
        language = "te"
    return UserResponse(
        id=str(user.id),
        full_name=user.full_name,
        phone_number=user.phone_number,
        email=user.email,
        role=user.role,
        account_status=user.account_status,
        is_phone_verified=user.is_phone_verified,
        is_email_verified=user.is_email_verified,
        preferred_language=language,
    )


def _issue_tokens(db: Session, user: User) -> TokenResponse:
    session_id = uuid4()
    access_token, expires_in = create_access_token(user.id, session_id)
    refresh_token, expires_at = create_refresh_token(user.id, session_id)
    db.add(AuthSession(id=session_id, user_id=user.id, expires_at=expires_at))
    db.flush()
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        user=_user_response(user),
    )



def _phone_otp_digest(challenge_id: UUID, code: str, purpose: str = "phone-verification") -> str:
    secret = settings.auth_secret_key
    if not secret:
        raise RuntimeError("AUTH_SECRET_KEY must be configured for phone verification.")
    message = f"{purpose}:{challenge_id}:{code}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


@router.post("/phone-verification/request", status_code=status.HTTP_202_ACCEPTED)
def request_phone_verification(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    sms_sender: SmsSender = Depends(get_sms_sender),
):
    # Apply shared IP + account-phone limits before opening the row-lock transaction.
    enforce_auth_attempt_rate_limit(request, f"otp-request:{current_user.phone_number or current_user.id}", db)
    # Serialize challenge issuance per account so parallel requests cannot bypass cooldowns.
    locked_user = db.scalar(
        select(User).where(User.id == current_user.id).with_for_update()
    )
    if locked_user is None:
        raise HTTPException(status_code=401, detail="Account is unavailable.")
    current_user = locked_user
    if not current_user.phone_number:
        raise HTTPException(status_code=400, detail="Add a phone number before requesting verification.")
    if current_user.is_phone_verified:
        raise HTTPException(status_code=409, detail="This phone number is already verified.")

    now = datetime.now(timezone.utc)
    recent_count = db.scalar(
        select(func.count(PhoneVerificationChallenge.id)).where(
            PhoneVerificationChallenge.user_id == current_user.id,
            PhoneVerificationChallenge.purpose == "phone_verification",
            PhoneVerificationChallenge.created_at >= now - timedelta(hours=1),
        )
    ) or 0
    if recent_count >= 3:
        raise HTTPException(status_code=429, detail="Too many verification messages. Try again later.")

    latest = db.scalar(
        select(PhoneVerificationChallenge)
        .where(PhoneVerificationChallenge.user_id == current_user.id, PhoneVerificationChallenge.purpose == "phone_verification")
        .order_by(PhoneVerificationChallenge.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    if latest is not None:
        created_at = latest.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if (now - created_at).total_seconds() < 60:
            raise HTTPException(status_code=429, detail="Please wait before requesting another code.")

    active = db.scalars(
        select(PhoneVerificationChallenge).where(
            PhoneVerificationChallenge.user_id == current_user.id,
            PhoneVerificationChallenge.purpose == "phone_verification",
            PhoneVerificationChallenge.consumed_at.is_(None),
        ).with_for_update()
    ).all()
    for previous in active:
        previous.consumed_at = now

    challenge_id = uuid4()
    code = f"{secrets.randbelow(1_000_000):06d}"
    challenge = PhoneVerificationChallenge(
        id=challenge_id,
        user_id=current_user.id,
        purpose="phone_verification",
        phone_number=current_user.phone_number,
        otp_digest=_phone_otp_digest(challenge_id, code),
        attempts=0,
        expires_at=now + timedelta(minutes=5),
    )
    db.add(challenge)
    try:
        db.flush()
        sms_sender.send_verification_code(current_user.phone_number, code)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {
        "challenge_id": str(challenge_id),
        "expires_in_seconds": 300,
        "resend_after_seconds": 60,
        "message": "A verification code has been sent if delivery is available.",
    }


@router.post("/phone-verification/verify", response_model=PhoneVerificationResult)
def verify_phone_number(
    payload: PhoneVerificationConfirm,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Rate-limit guesses across workers as well as enforcing the per-challenge attempt cap.
    enforce_auth_attempt_rate_limit(request, f"otp-verify:{current_user.phone_number or current_user.id}", db)
    try:
        challenge_id = UUID(payload.challenge_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="The verification request is invalid.")

    challenge = db.scalar(
        select(PhoneVerificationChallenge)
        .where(
            PhoneVerificationChallenge.id == challenge_id,
            PhoneVerificationChallenge.user_id == current_user.id,
            PhoneVerificationChallenge.purpose == "phone_verification",
        )
        .with_for_update()
    )
    if challenge is None:
        raise HTTPException(status_code=400, detail="The verification code is invalid or expired.")

    now = datetime.now(timezone.utc)
    expiry = challenge.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if (
        challenge.consumed_at is not None
        or challenge.attempts >= 5
        or expiry <= now
        or challenge.phone_number != current_user.phone_number
    ):
        raise HTTPException(status_code=400, detail="The verification code is invalid or expired.")

    expected = _phone_otp_digest(challenge.id, payload.code)
    if not hmac.compare_digest(challenge.otp_digest, expected):
        challenge.attempts += 1
        if challenge.attempts >= 5:
            challenge.consumed_at = now
        db.commit()
        raise HTTPException(status_code=400, detail="The verification code is invalid or expired.")

    challenge.consumed_at = now
    current_user.is_phone_verified = True
    record_audit_event(
        db,
        actor=current_user,
        action="auth.phone_verified",
        resource_type="user",
        resource_id=current_user.id,
        details={"decision": "verified"},
    )
    db.commit()
    return PhoneVerificationResult(verified=True, message="Phone number verified successfully.")


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, response: Response, db: Session = Depends(get_db)):
    conditions = []
    if payload.phone_number:
        conditions.append(User.phone_number == payload.phone_number)
    if payload.email:
        conditions.append(User.email == str(payload.email).lower())
    if db.scalar(select(User).where(or_(*conditions))):
        raise HTTPException(status_code=409, detail="An account already exists with these details.")
    user = User(
        full_name=payload.full_name,
        phone_number=payload.phone_number,
        email=str(payload.email).lower() if payload.email else None,
        password_hash=hash_password(payload.password),
        role="farmer",
        account_status="active",
        is_phone_verified=False,
        is_email_verified=False,
    )
    user.farmer_profile = FarmerProfile(
        preferred_language=payload.preferred_language,
        consent_to_terms_at=datetime.now(timezone.utc),
    )
    db.add(user)
    try:
        db.flush()
        tokens = _issue_tokens(db, user)
        record_audit_event(db, actor=user, action="account.registered", resource_type="user", resource_id=user.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account already exists with these details.")
    return cookie_token_response(response, tokens) if cookie_auth_enabled() else tokens


@router.post(
    "/register-owner",
    response_model=OwnerApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_owner(payload: OwnerRegisterRequest, db: Session = Depends(get_db)):
    conditions = [User.phone_number == payload.phone_number]
    if payload.email:
        conditions.append(User.email == str(payload.email).lower())
    if db.scalar(select(User).where(or_(*conditions))):
        raise HTTPException(status_code=409, detail="An account already exists with these details.")

    user = User(
        full_name=payload.full_name,
        phone_number=payload.phone_number,
        email=str(payload.email).lower() if payload.email else None,
        password_hash=hash_password(payload.password),
        role="owner",
        account_status="pending",
        is_phone_verified=False,
        is_email_verified=False,
    )
    user.owner_profile = OwnerProfile(
        business_name=payload.business_name,
        owner_type=payload.owner_type,
        registration_reference=payload.registration_reference,
        service_village=payload.service_village,
        service_mandal=payload.service_mandal,
        service_district=payload.service_district,
        service_state=payload.service_state,
        preferred_language=payload.preferred_language,
        consent_to_terms_at=datetime.now(timezone.utc),
        verification_status="pending",
    )
    db.add(user)
    try:
        db.flush()
        record_audit_event(
            db, actor=user, action="account.owner_application_submitted",
            resource_type="user", resource_id=user.id,
            details={"verification_status": "pending"},
        )
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account already exists with these details.")
    return OwnerApplicationResponse(
        user_id=user.id,
        account_status=user.account_status,
        verification_status=user.owner_profile.verification_status,
        message="Your owner application has been received. You can sign in after it is approved.",
    )


@router.post("/owner-application/status", response_model=OwnerApplicationStatusResponse)
def owner_application_status(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    identifier = payload.identifier.strip()
    enforce_auth_attempt_rate_limit(request, identifier, db)
    user = db.scalar(select(User).where(or_(
        User.email == identifier.lower(),
        User.phone_number == identifier,
    )))
    if (
        user is None
        or user.role != "owner"
        or user.password_hash is None
        or not verify_password(payload.password, user.password_hash)
    ):
        _record_failed_auth_attempt(db)
        raise HTTPException(status_code=401, detail="The application details are incorrect.")

    profile = db.get(OwnerProfile, user.id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Owner application not found.")
    expire_owner_verification_if_needed(db, user)
    messages = {
        "pending": "Your application is awaiting review. You can sign in after approval.",
        "verified": "Your owner application is approved. You can sign in now.",
        "rejected": "Your application was not approved. Please contact support for next steps.",
        "expired": "Your owner verification has expired. Contact support to renew it.",
        "revoked": "Your owner verification is no longer active. Contact support for next steps.",
    }
    return OwnerApplicationStatusResponse(
        user_id=user.id,
        account_status=user.account_status,
        verification_status=profile.verification_status,
        reviewed_at=profile.reviewed_at,
        verification_expires_at=profile.verification_expires_at,
        verification_note=profile.verification_note,
        message=messages[profile.verification_status],
    )


@router.post(
    "/register-expert",
    response_model=ExpertApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_expert(payload: ExpertRegisterRequest, db: Session = Depends(get_db)):
    conditions = []
    if payload.phone_number:
        conditions.append(User.phone_number == payload.phone_number)
    if payload.email:
        conditions.append(User.email == str(payload.email).lower())
    if db.scalar(select(User).where(or_(*conditions))):
        raise HTTPException(status_code=409, detail="An account already exists with these details.")

    user = User(
        full_name=payload.full_name,
        phone_number=payload.phone_number,
        email=str(payload.email).lower() if payload.email else None,
        password_hash=hash_password(payload.password),
        role="expert",
        account_status="pending",
        is_phone_verified=False,
        is_email_verified=False,
    )
    user.expert_profile = AgriculturalExpertProfile(
        specialization=payload.specialization,
        qualification=payload.qualification,
        institution=payload.institution,
        professional_registration_number=payload.professional_registration_number,
        service_district=payload.service_district,
        service_state=payload.service_state,
        preferred_language=payload.preferred_language,
        consent_to_terms_at=datetime.now(timezone.utc),
        verification_status="pending",
    )
    db.add(user)
    try:
        db.flush()
        record_audit_event(
            db, actor=user, action="account.expert_application_submitted",
            resource_type="user", resource_id=user.id,
            details={"verification_status": "pending"},
        )
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account already exists with these details.")
    return ExpertApplicationResponse(
        user_id=user.id,
        account_status="pending",
        verification_status="pending",
        message="Your expert application has been received. You can sign in after your credentials are verified.",
    )


@router.post("/expert-application/status", response_model=ExpertApplicationStatusResponse)
def expert_application_status(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    identifier = payload.identifier.strip()
    enforce_auth_attempt_rate_limit(request, identifier, db)
    user = db.scalar(select(User).where(or_(
        User.email == identifier.lower(),
        User.phone_number == identifier,
    )))
    if (
        user is None
        or user.role != "expert"
        or user.password_hash is None
        or not verify_password(payload.password, user.password_hash)
    ):
        _record_failed_auth_attempt(db)
        raise HTTPException(status_code=401, detail="The application details are incorrect.")

    profile = db.get(AgriculturalExpertProfile, user.id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Expert application not found.")
    expire_expert_verification_if_needed(db, user)
    messages = {
        "pending": "Your expert application is awaiting credential review.",
        "verified": "Your expert application is approved. You can sign in now.",
        "rejected": "Your expert application was not approved. Contact support for next steps.",
        "expired": "Your expert verification has expired. Contact support to renew it.",
        "revoked": "Your expert verification is no longer active. Contact support for next steps.",
    }
    return ExpertApplicationStatusResponse(
        user_id=user.id,
        account_status=user.account_status,
        verification_status=profile.verification_status,
        reviewed_at=profile.reviewed_at,
        verification_expires_at=profile.verification_expires_at,
        verification_note=profile.verification_note,
        message=messages[profile.verification_status],
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    identifier = payload.identifier.strip()
    enforce_auth_attempt_rate_limit(request, identifier, db)
    user = db.scalar(select(User).where(or_(
        User.email == identifier.lower(),
        User.phone_number == identifier,
    )))
    if user is None or user.password_hash is None or not verify_password(payload.password, user.password_hash):
        _record_failed_auth_attempt(db)
        raise HTTPException(status_code=401, detail="The login details are incorrect.")
    if user.role == "owner":
        expire_owner_verification_if_needed(db, user)
    if user.role == "expert":
        expire_expert_verification_if_needed(db, user)
    if user.account_status != "active":
        if user.role == "owner" and user.owner_profile:
            if user.owner_profile.verification_status == "expired":
                detail = "Your owner verification has expired. Contact support to renew it."
            elif user.owner_profile.verification_status == "pending":
                detail = "Your owner application is awaiting review. You can sign in after approval."
            elif user.owner_profile.verification_status == "rejected":
                detail = "Your owner application was not approved. Please contact support."
            else:
                detail = "Your owner account is not currently active."
        elif user.role == "expert" and user.expert_profile:
            if user.expert_profile.verification_status == "pending":
                detail = "Your expert application is awaiting credential review. You can sign in after approval."
            elif user.expert_profile.verification_status == "expired":
                detail = "Your expert verification has expired. Contact support to renew it."
            elif user.expert_profile.verification_status == "rejected":
                detail = "Your expert application was not approved. Contact support for next steps."
            else:
                detail = "Your expert account is not currently active."
        else:
            detail = "This account is not currently active."
        raise HTTPException(status_code=403, detail=detail)
    tokens = _issue_tokens(db, user)
    record_audit_event(db, actor=user, action="auth.login_succeeded", resource_type="user", resource_id=user.id)
    db.commit()
    return cookie_token_response(response, tokens) if cookie_auth_enabled() else tokens


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    db: Session = Depends(get_db),
):
    refresh_token = payload.refresh_token if payload is not None else request.cookies.get(REFRESH_COOKIE)
    if not refresh_token:
        raise HTTPException(status_code=401, detail="Refresh token is required.")
    if payload is None:
        require_csrf(request)
    try:
        claims = decode_token(refresh_token, "refresh")
        session_id, user_id = UUID(claims["jti"]), UUID(claims["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")
    auth_session = db.scalar(select(AuthSession).where(AuthSession.id == session_id).with_for_update())
    now = datetime.now(timezone.utc)
    if auth_session is None or auth_session.user_id != user_id or auth_session.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Refresh session is no longer valid.")
    expiry = auth_session.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if expiry <= now:
        raise HTTPException(status_code=401, detail="Refresh session has expired.")
    user = db.get(User, user_id)
    if user is not None and user.role == "owner":
        expire_owner_verification_if_needed(db, user)
    if user is not None and user.role == "expert":
        expire_expert_verification_if_needed(db, user)
    if user is None or user.account_status != "active":
        raise HTTPException(status_code=401, detail="Account is unavailable.")
    auth_session.revoked_at = now
    tokens = _issue_tokens(db, user)
    db.commit()
    return cookie_token_response(response, tokens) if cookie_auth_enabled() else tokens


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    refresh_token = payload.refresh_token if payload is not None else request.cookies.get(REFRESH_COOKIE)
    if refresh_token:
        try:
            claims = decode_token(refresh_token, "refresh")
            session_id = UUID(claims["jti"])
        except (jwt.InvalidTokenError, KeyError, ValueError):
            raise HTTPException(status_code=400, detail="Invalid refresh token.")
        auth_session = db.get(AuthSession, session_id)
        if auth_session and auth_session.user_id == current_user.id and auth_session.revoked_at is None:
            auth_session.revoked_at = datetime.now(timezone.utc)
    record_audit_event(db, actor=current_user, action="auth.logout", resource_type="user", resource_id=current_user.id)
    db.commit()
    clear_auth_cookies(response)
    return None


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    return _user_response(current_user)


@router.patch("/preferences", response_model=UserResponse)
def update_preferences(
    payload: LanguagePreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "farmer":
        profile = db.get(FarmerProfile, current_user.id)
    elif current_user.role == "owner":
        profile = db.get(OwnerProfile, current_user.id)
    elif current_user.role == "expert":
        profile = db.get(AgriculturalExpertProfile, current_user.id)
    else:
        profile = None

    if profile is not None:
        profile.preferred_language = payload.preferred_language
        db.commit()
        db.refresh(profile)
    return _user_response(current_user)


@router.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED)
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db),
    sms_sender: SmsSender = Depends(get_sms_sender),
):
    # Keep the disabled-provider response independent of the submitted phone number.
    if isinstance(sms_sender, UnconfiguredSmsSender):
        raise HTTPException(status_code=503, detail="Password recovery is temporarily unavailable.")

    enforce_auth_attempt_rate_limit(request, f"password-reset-request:{payload.phone_number}", db)
    user = db.scalar(
        select(User).where(
            User.phone_number == payload.phone_number,
            User.is_phone_verified.is_(True),
            User.password_hash.is_not(None),
            User.account_status != "closed",
        )
    )
    generic_response = {
        "message": "If an account with a verified phone number exists, a reset code will be sent.",
        "expires_in_seconds": 300,
        "resend_after_seconds": 60,
    }
    if user is None:
        return generic_response

    locked_user = db.scalar(select(User).where(User.id == user.id).with_for_update())
    if locked_user is None or not locked_user.is_phone_verified or locked_user.phone_number != payload.phone_number:
        return generic_response

    now = datetime.now(timezone.utc)
    recent_count = db.scalar(
        select(func.count(PhoneVerificationChallenge.id)).where(
            PhoneVerificationChallenge.user_id == locked_user.id,
            PhoneVerificationChallenge.purpose == "password_reset",
            PhoneVerificationChallenge.created_at >= now - timedelta(hours=1),
        )
    ) or 0
    if recent_count >= 3:
        raise HTTPException(status_code=429, detail="Too many recovery requests. Try again later.")

    latest = db.scalar(
        select(PhoneVerificationChallenge)
        .where(
            PhoneVerificationChallenge.user_id == locked_user.id,
            PhoneVerificationChallenge.purpose == "password_reset",
        )
        .order_by(PhoneVerificationChallenge.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    if latest is not None:
        created_at = latest.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if (now - created_at).total_seconds() < 60:
            raise HTTPException(status_code=429, detail="Please wait before requesting another code.")

    active = db.scalars(
        select(PhoneVerificationChallenge).where(
            PhoneVerificationChallenge.user_id == locked_user.id,
            PhoneVerificationChallenge.purpose == "password_reset",
            PhoneVerificationChallenge.consumed_at.is_(None),
        ).with_for_update()
    ).all()
    for previous in active:
        previous.consumed_at = now

    challenge_id = uuid4()
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(PhoneVerificationChallenge(
        id=challenge_id,
        user_id=locked_user.id,
        purpose="password_reset",
        phone_number=locked_user.phone_number,
        otp_digest=_phone_otp_digest(challenge_id, code, "password-reset"),
        attempts=0,
        expires_at=now + timedelta(minutes=5),
    ))
    try:
        db.flush()
        sms_sender.send_verification_code(locked_user.phone_number, code)
        db.commit()
    except HTTPException:
        db.rollback()
        # Do not turn provider delivery failures into an account-existence oracle.
        return generic_response
    except Exception:
        db.rollback()
        raise
    return generic_response


@router.post("/password-reset/confirm", status_code=status.HTTP_200_OK)
def confirm_password_reset(
    payload: PasswordResetConfirm,
    request: Request,
    db: Session = Depends(get_db),
):
    enforce_auth_attempt_rate_limit(request, f"password-reset-verify:{payload.challenge_id}", db)
    try:
        challenge_id = UUID(payload.challenge_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="The recovery code is invalid or expired.")

    challenge = db.scalar(
        select(PhoneVerificationChallenge)
        .where(
            PhoneVerificationChallenge.id == challenge_id,
            PhoneVerificationChallenge.purpose == "password_reset",
        )
        .with_for_update()
    )
    if challenge is None:
        raise HTTPException(status_code=400, detail="The recovery code is invalid or expired.")

    now = datetime.now(timezone.utc)
    expiry = challenge.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    user = db.scalar(select(User).where(User.id == challenge.user_id).with_for_update())
    if (
        user is None
        or not user.is_phone_verified
        or user.phone_number != challenge.phone_number
        or user.account_status == "closed"
        or challenge.consumed_at is not None
        or challenge.attempts >= 5
        or expiry <= now
    ):
        raise HTTPException(status_code=400, detail="The recovery code is invalid or expired.")

    expected = _phone_otp_digest(challenge.id, payload.code, "password-reset")
    if not hmac.compare_digest(challenge.otp_digest, expected):
        challenge.attempts += 1
        if challenge.attempts >= 5:
            challenge.consumed_at = now
        db.commit()
        raise HTTPException(status_code=400, detail="The recovery code is invalid or expired.")

    challenge.consumed_at = now
    user.password_hash = hash_password(payload.new_password)
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    record_audit_event(
        db,
        actor=user,
        action="auth.password_reset",
        resource_type="user",
        resource_id=user.id,
        details={"decision": "password_changed_sessions_revoked"},
    )
    db.commit()
    return {"message": "Password updated. Sign in again with your new password."}
