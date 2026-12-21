import logging
from typing import Protocol

import httpx
from fastapi import HTTPException

from app.core.config import settings

logger = logging.getLogger(__name__)


class SmsSender(Protocol):
    def send_verification_code(self, phone_number: str, code: str) -> None: ...


class UnconfiguredSmsSender:
    """Fail closed until a real SMS provider is configured."""

    def send_verification_code(self, phone_number: str, code: str) -> None:
        raise HTTPException(
            status_code=503,
            detail="Phone verification delivery is not configured yet.",
        )


class Msg91SmsSender:
    """Send our backend-generated OTP through MSG91's OTP API."""

    endpoint = "https://control.msg91.com/api/v5/otp"

    def __init__(self, authkey: str, template_id: str) -> None:
        self.authkey = authkey
        self.template_id = template_id

    def send_verification_code(self, phone_number: str, code: str) -> None:
        # MSG91 expects the international number without the leading plus sign.
        mobile = phone_number.removeprefix("+")
        try:
            response = httpx.post(
                self.endpoint,
                params={
                    "template_id": self.template_id,
                    "mobile": mobile,
                    "otp": code,
                    "otp_length": "6",
                    "otp_expiry": "5",
                    "realTimeResponse": "1",
                },
                headers={
                    "authkey": self.authkey,
                    "content-type": "application/json",
                    "accept": "application/json",
                },
                json={},
                timeout=8.0,
            )
            response.raise_for_status()
            result = response.json()
            if not isinstance(result, dict) or result.get("type") != "success":
                raise ValueError("MSG91 did not confirm the OTP request.")
        except (httpx.HTTPError, ValueError, TypeError):
            # Never log credentials, phone numbers, OTPs, or provider response bodies.
            logger.warning("MSG91 phone verification delivery failed")
            raise HTTPException(
                status_code=503,
                detail="Phone verification delivery is temporarily unavailable.",
            ) from None


def get_sms_sender() -> SmsSender:
    provider = settings.sms_provider.strip().lower()
    if provider == "msg91" and settings.msg91_authkey and settings.msg91_otp_template_id:
        return Msg91SmsSender(
            authkey=settings.msg91_authkey,
            template_id=settings.msg91_otp_template_id,
        )
    return UnconfiguredSmsSender()
