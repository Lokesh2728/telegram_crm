"""Pydantic request and response schemas for Telegram authentication."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator
from app.utils.phone import normalize_phone_number


class TelegramLoginRequest(BaseModel):
    """Payload to initiate Telegram login via phone number."""

    phone_number: str = Field(
        ...,
        description="Phone number with country code (e.g. +1234567890)",
        examples=["+12025550143"],
    )

    @field_validator("phone_number")
    @classmethod
    def validate_and_normalize_phone(cls, v: str) -> str:
        return normalize_phone_number(v)


class TelegramLoginData(BaseModel):
    """Response data returned after sending login code."""

    verification_required: bool = Field(
        default=True,
        description="Indicates whether OTP verification is required to continue",
    )
    delivery_type: str = Field(
        default="app",
        description="Delivery channel for login code (app, sms, call)",
    )
    phone_number: str = Field(
        description="Masked phone number for confirmation",
    )
    timeout_seconds: int = Field(
        default=120,
        description="Seconds before the code request expires or can be resent",
    )


class TelegramVerifyOTPRequest(BaseModel):
    """Payload to verify OTP login code."""

    phone_number: str = Field(
        ...,
        description="Phone number with country code",
        examples=["+12025550143"],
    )
    otp_code: str = Field(
        ...,
        min_length=3,
        max_length=10,
        description="Verification code received from Telegram",
        examples=["12345"],
    )

    @field_validator("phone_number")
    @classmethod
    def validate_and_normalize_phone(cls, v: str) -> str:
        return normalize_phone_number(v)

    @field_validator("otp_code")
    @classmethod
    def clean_otp(cls, v: str) -> str:
        return v.strip()


class TelegramVerify2FARequest(BaseModel):
    """Payload to complete authentication with 2FA password."""

    phone_number: str = Field(
        ...,
        description="Phone number with country code",
        examples=["+12025550143"],
    )
    password: str = Field(
        ...,
        min_length=1,
        description="Telegram Cloud Password (Two-Factor Authentication)",
    )

    @field_validator("phone_number")
    @classmethod
    def validate_and_normalize_phone(cls, v: str) -> str:
        return normalize_phone_number(v)


class TelegramAccountData(BaseModel):
    """Safe authenticated account metadata without secrets."""

    telegram_user_id: Optional[int] = Field(None, description="Unique Telegram user ID")
    first_name: Optional[str] = Field(None, description="Account first name")
    username: Optional[str] = Field(None, description="Telegram handle without @")
    phone_number: str = Field(description="Masked phone number")
    auth_status: str = Field(description="Current authentication status")
    is_connected: bool = Field(description="Whether MTProto client is actively connected")
    session_available: bool = Field(description="Whether persistent session file exists on disk")
    two_factor_required: bool = Field(
        default=False,
        description="True if 2FA password verification is still needed",
    )


class TelegramStatusData(BaseModel):
    """Current connection and authentication status."""

    is_connected: bool = Field(description="Whether Telethon client is actively connected to MTProto")
    is_authenticated: bool = Field(description="Whether the active session is fully authorized")
    session_available: bool = Field(description="Whether persistent session file exists on disk")
    telegram_user_id: Optional[int] = Field(None, description="Telegram user ID if authenticated")
    first_name: Optional[str] = Field(None, description="Telegram first name")
    username: Optional[str] = Field(None, description="Telegram handle without @")
    phone_number: Optional[str] = Field(None, description="Masked phone number")
    auth_status: Optional[str] = Field(None, description="Stored account authentication status")
    last_connected_at: Optional[datetime] = Field(None, description="Timestamp of most recent connection")


class TelegramDisconnectRequest(BaseModel):
    """Payload for disconnect endpoint."""

    phone_number: Optional[str] = Field(
        None,
        description="Phone number to disconnect. Defaults to the active account if omitted.",
    )
    delete_session: bool = Field(
        default=False,
        description="If true, permanently removes session file and clears account authorization.",
    )

    @field_validator("phone_number")
    @classmethod
    def validate_optional_phone(cls, v: Optional[str]) -> Optional[str]:
        if v:
            return normalize_phone_number(v)
        return None


class TelegramDisconnectData(BaseModel):
    """Response data returned after disconnect operation."""

    disconnected: bool = Field(default=True, description="Client disconnected state")
    session_deleted: bool = Field(default=False, description="Whether session file was permanently deleted")
    phone_number: Optional[str] = Field(None, description="Masked phone number of disconnected account")


class TelegramAccountListItem(BaseModel):
    """Registered Telegram account record item."""

    id: int = Field(description="Internal database primary key ID")
    telegram_user_id: Optional[int] = Field(None, description="Telegram user ID")
    phone_number: str = Field(description="Phone number")
    username: Optional[str] = Field(None, description="Telegram username without @")
    first_name: Optional[str] = Field(None, description="First name")
    last_name: Optional[str] = Field(None, description="Last name")
    auth_status: str = Field(description="Authentication state")
    is_active: bool = Field(description="Whether account is the active MTProto account")
    last_connected_at: Optional[datetime] = Field(None, description="Last connection timestamp")
    created_at: datetime = Field(description="Account registration timestamp")


