from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone_number: str | None = Field(default=None, min_length=8, max_length=16)
    email: EmailStr | None = None
    password: str = Field(min_length=10, max_length=128)
    preferred_language: Literal["te", "hi", "en"] = "te"
    accept_terms: bool

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Enter your name.")
        return value

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is not None:
            value = "".join(value.split()).replace("-", "").replace("(", "").replace(")", "")
            if not value.lstrip("+").isdigit() or not 8 <= len(value.lstrip("+")) <= 15:
                raise ValueError("Enter a valid phone number with country code.")
            if value.startswith("+") and len(value) < 9:
                raise ValueError("Enter a valid phone number with country code.")
        return value

    @model_validator(mode="after")
    def require_contact_and_consent(self):
        if not self.phone_number and not self.email:
            raise ValueError("Provide a phone number or email address.")
        if not self.accept_terms:
            raise ValueError("You must accept the terms to create an account.")
        return self

class LoginRequest(BaseModel):
    identifier: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("identifier")
    @classmethod
    def normalize_identifier(cls, value: str) -> str:
        value = value.strip()
        if "@" not in value:
            value = "".join(value.split()).replace("-", "").replace("(", "").replace(")", "")
        return value

class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=20)

class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    full_name: str
    phone_number: str | None
    email: str | None
    role: str
    account_status: str
    is_phone_verified: bool
    is_email_verified: bool
    preferred_language: str

class TokenResponse(BaseModel):
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: Literal["bearer", "cookie"] = "bearer"
    expires_in: int
    user: UserResponse


class LanguagePreferenceUpdate(BaseModel):
    preferred_language: Literal["te", "hi", "en"]


class PhoneVerificationConfirm(BaseModel):
    challenge_id: str = Field(min_length=36, max_length=36)
    code: str = Field(pattern=r"^\d{6}$")


class PhoneVerificationResult(BaseModel):
    verified: bool
    message: str


class PasswordResetRequest(BaseModel):
    phone_number: str = Field(pattern=r"^\+[1-9]\d{7,14}$")


class PasswordResetConfirm(BaseModel):
    phone_number: str = Field(pattern=r"^\+[1-9]\d{7,14}$")
    code: str = Field(pattern=r"^\d{6}$")
    new_password: str = Field(min_length=10, max_length=128)
