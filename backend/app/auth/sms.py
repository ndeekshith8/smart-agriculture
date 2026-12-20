from typing import Protocol

from fastapi import HTTPException


class SmsSender(Protocol):
    def send_verification_code(self, phone_number: str, code: str) -> None: ...


class UnconfiguredSmsSender:
    """Fail closed until a real SMS provider is configured."""

    def send_verification_code(self, phone_number: str, code: str) -> None:
        raise HTTPException(
            status_code=503,
            detail="Phone verification delivery is not configured yet.",
        )


def get_sms_sender() -> SmsSender:
    return UnconfiguredSmsSender()
