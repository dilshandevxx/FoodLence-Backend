"""Pydantic v2 schemas for authentication and user accounts."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class RegisterRequest(BaseModel):
    """Request schema for creating a new FoodLence user account."""

    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=72)
    display_name: str = Field(..., min_length=1, max_length=150)
    disclaimer_accepted: bool = Field(
        default=True,
        description="Medical liability disclaimer acceptance (Proposal Sec 10.4).",
    )
    device_name: str | None = Field(default=None, max_length=100)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Enter a valid email address.")
        return cleaned

    @field_validator("display_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Display name cannot be blank.")
        return cleaned


class LoginRequest(BaseModel):
    """Request schema for authenticating with email and password."""

    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=72)
    device_name: str | None = Field(default=None, max_length=100)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class RefreshTokenRequest(BaseModel):
    """Request schema for rotating an opaque refresh token."""

    refresh_token: str = Field(..., min_length=20, max_length=512)
    device_name: str | None = Field(default=None, max_length=100)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(..., min_length=20, max_length=512)


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class UserResponse(BaseModel):
    """Public representation of an authenticated FoodLence user."""

    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    email: str
    display_name: str
    roles: list[str]
    disclaimer_accepted_at: datetime
    is_active: bool
    created_at: datetime


class AuthResponse(BaseModel):
    """Authentication payload returning user details and token pair."""

    user: UserResponse
    tokens: TokenPairResponse


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Enter a valid email address.")
        return cleaned


class ResetPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    otp: str = Field(..., min_length=6, max_length=6)
    new_password: str = Field(..., min_length=8, max_length=72)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Enter a valid email address.")
        return cleaned

    @field_validator("otp")
    @classmethod
    def validate_otp(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) != 6 or not cleaned.isdigit():
            raise ValueError("Verification code must be a 6-digit number.")
        return cleaned


class MessageResponse(BaseModel):
    message: str


class GoogleAuthRequest(BaseModel):
    id_token: str | None = Field(default=None, max_length=4096)
    access_token: str | None = Field(default=None, max_length=4096)
    disclaimer_accepted: bool = Field(default=True)
    device_name: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def require_token(self) -> "GoogleAuthRequest":
        if not (self.id_token and self.id_token.strip()) and not (
            self.access_token and self.access_token.strip()
        ):
            raise ValueError("Either id_token or access_token must be provided.")
        return self
