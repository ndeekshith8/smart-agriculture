import hashlib
import hmac
import secrets
from hmac import compare_digest

from fastapi import HTTPException, Request, Response, status

from app.auth.schemas import TokenResponse
from app.core.config import settings

ACCESS_COOKIE = "sa_access"
REFRESH_COOKIE = "sa_refresh"
CSRF_COOKIE = "sa_csrf"


def cookie_auth_enabled() -> bool:
    return settings.auth_cookie_mode or settings.app_env.lower() == "production"


def _secure_cookie() -> bool:
    return settings.auth_cookie_secure or settings.app_env.lower() == "production"


def _new_csrf_token() -> str:
    secret = settings.auth_secret_key
    if not secret:
        raise RuntimeError("AUTH_SECRET_KEY must be configured for CSRF protection.")
    nonce = secrets.token_urlsafe(32)
    signature = hmac.new(secret.encode("utf-8"), nonce.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{nonce}.{signature}"


def set_auth_cookies(response: Response, tokens: TokenResponse) -> None:
    secure = _secure_cookie()
    same_site = "lax"
    domain = settings.auth_cookie_domain
    response.set_cookie(
        ACCESS_COOKIE,
        tokens.access_token,
        max_age=tokens.expires_in,
        httponly=True,
        secure=secure,
        samesite=same_site,
        domain=domain,
        path="/",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        tokens.refresh_token,
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        httponly=True,
        secure=secure,
        samesite=same_site,
        domain=domain,
        path=f"{settings.api_v1_prefix}/auth",
    )
    response.set_cookie(
        CSRF_COOKIE,
        _new_csrf_token(),
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        httponly=False,
        secure=secure,
        samesite=same_site,
        domain=domain,
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/", domain=settings.auth_cookie_domain, secure=_secure_cookie(), httponly=True, samesite="lax")
    response.delete_cookie(
        REFRESH_COOKIE,
        path=f"{settings.api_v1_prefix}/auth",
        domain=settings.auth_cookie_domain,
        secure=_secure_cookie(),
        httponly=True,
        samesite="lax",
    )
    response.delete_cookie(CSRF_COOKIE, path="/", domain=settings.auth_cookie_domain, secure=_secure_cookie(), samesite="lax")


def cookie_token_response(response: Response, tokens: TokenResponse) -> TokenResponse:
    set_auth_cookies(response, tokens)
    return TokenResponse(
        token_type="cookie",
        expires_in=tokens.expires_in,
        user=tokens.user,
    )


def require_csrf(request: Request) -> None:
    cookie_token = request.cookies.get(CSRF_COOKIE, "")
    header_token = request.headers.get("x-csrf-token", "")
    if not cookie_token or not header_token or not compare_digest(cookie_token, header_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your security token is missing or expired. Refresh the page and try again.",
        )

    try:
        nonce, signature = cookie_token.rsplit(".", 1)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid security token.")
    secret = settings.auth_secret_key
    expected = hmac.new(
        (secret or "").encode("utf-8"),
        nonce.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not secret or not compare_digest(signature, expected):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid security token.")

    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") != settings.frontend_origin.rstrip("/"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Request origin is not allowed.")

    fetch_site = request.headers.get("sec-fetch-site")
    if fetch_site == "cross-site":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-site requests are not allowed.")
