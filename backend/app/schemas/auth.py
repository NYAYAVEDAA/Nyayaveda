"""Pydantic schemas for Module 1 (Authentication, User Profile, RBAC & Audit)."""

from datetime import datetime
from typing import Literal

import re

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

UserRoleLiteral = Literal["public_user", "advocate", "senior", "junior", "admin"]
RegisterRoleLiteral = Literal["public_user", "advocate", "senior", "junior"]
UserStatusLiteral = Literal["active", "inactive", "suspended"]


def _validate_strong_password(v: str) -> str:
    if len(v.encode("utf-8")) > 72:
        raise ValueError("Use a shorter password within 72 UTF-8 bytes.")
    if (
        len(v) < 8
        or not re.search(r"[A-Z]", v)
        or not re.search(r"[a-z]", v)
        or not re.search(r"\d", v)
        or not re.search(r"[^A-Za-z0-9]", v)
    ):
        raise ValueError(
            "Password must be at least 8 characters and include uppercase, lowercase, digit, and special character."
        )
    return v


class UserRegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=32)
    password: str = Field(min_length=8, max_length=128)
    role: RegisterRoleLiteral = "public_user"

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, v: str) -> str:
        return _validate_strong_password(v)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshTokenRequest(BaseModel):
    refresh_token: str | None = Field(default=None, min_length=10)


class UserProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    phone: str | None = Field(default=None, max_length=32)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_password_strength(cls, v: str) -> str:
        return _validate_strong_password(v)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_reset_password_strength(cls, v: str) -> str:
        return _validate_strong_password(v)


class ForgotPasswordResponse(BaseModel):
    message: str


class AdminUserUpdateRequest(BaseModel):
    role: UserRoleLiteral | None = None
    status: UserStatusLiteral | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    name: str
    email: EmailStr
    phone: str | None = None
    role: str
    status: str
    created_at: datetime
    updated_at: datetime


class TokenResponse(BaseModel):
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str = "bearer"
    user: UserResponse


class AccessTokenResponse(BaseModel):
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str = "bearer"


class UserSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: int
    current: bool = False
    expired: bool = False
    ip_address: str | None = None
    user_agent: str | None = None
    is_active: bool
    is_suspicious: bool = False
    last_seen_at: datetime
    expires_at: datetime
    created_at: datetime


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    log_id: int
    user_id: int | None
    action: str
    resource_id: str | None
    details: str | None
    timestamp: datetime
    ip_address: str | None
