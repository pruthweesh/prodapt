"""Pydantic schemas for user authentication, profile management, and persisted settings."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _normalize_email(raw: str) -> str:
    cleaned = (raw or "").strip().lower()
    if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1] or len(cleaned) < 5 or " " in cleaned:
        raise ValueError("Enter a valid email address.")
    return cleaned


def _validate_password_strength(raw: str) -> str:
    if not raw or len(raw) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(raw) > 128:
        raise ValueError("Password must be 128 characters or fewer.")
    has_letter = any(c.isalpha() for c in raw)
    has_digit_or_sym = any(c.isdigit() or not c.isalnum() for c in raw)
    if not (has_letter and has_digit_or_sym):
        raise ValueError("Password must include letters and at least one number or symbol.")
    return raw


class UserRegisterRequest(BaseModel):
    email: str = Field(..., max_length=255)
    full_name: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=8, max_length=128)
    company_name: Optional[str] = Field(default=None, max_length=150)
    job_title: Optional[str] = Field(default=None, max_length=120)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _normalize_email(v)

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return _validate_password_strength(v)


class UserLoginRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _normalize_email(v)


class UserProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    company_name: Optional[str] = Field(default=None, max_length=150)
    job_title: Optional[str] = Field(default=None, max_length=120)
    bio: Optional[str] = Field(default=None, max_length=1000)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, v: str) -> str:
        return _validate_password_strength(v)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., max_length=255)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _normalize_email(v)


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, v: str) -> str:
        return _validate_password_strength(v)


class UserRead(BaseModel):
    id: UUID
    email: str
    full_name: str
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    bio: Optional[str] = None
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: datetime
    last_login_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class UserSettingsRead(BaseModel):
    theme: str = "light"
    email_notifications: bool = True
    pipeline_alerts: bool = True
    default_target_state: Optional[str] = None
    default_currency: str = "INR"
    compact_mode: bool = False
    data_retention_opt_in: bool = True
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class UserSettingsUpdateRequest(BaseModel):
    theme: Optional[Literal["light", "dark", "system"]] = None
    email_notifications: Optional[bool] = None
    pipeline_alerts: Optional[bool] = None
    default_target_state: Optional[str] = Field(default=None, max_length=120)
    default_currency: Optional[str] = Field(default=None, min_length=3, max_length=10)
    compact_mode: Optional[bool] = None
    data_retention_opt_in: Optional[bool] = None

    @field_validator("default_currency")
    @classmethod
    def normalize_currency(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip().upper()
        if not cleaned.isalpha() or len(cleaned) != 3:
            raise ValueError("Currency must be a 3-letter ISO code (e.g. INR).")
        return cleaned


class AuthSessionResponse(BaseModel):
    user: UserRead
    settings: UserSettingsRead
    message: Optional[str] = None


class MessageResponse(BaseModel):
    message: str


class ContactInquiryRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., max_length=255)
    company: Optional[str] = Field(default=None, max_length=120)
    topic: str = Field(default="General Inquiry", max_length=120)
    message: str = Field(..., min_length=10, max_length=4000)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _normalize_email(v)
