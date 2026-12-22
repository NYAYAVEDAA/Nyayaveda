"""Password hashing and hardened JWT token utilities."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
from typing import Any
import uuid

import bcrypt
import jwt

from app.core.config import get_settings


def hash_password(password: str) -> str:
    """Hash a plaintext password or OTP using bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against its stored bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except ValueError:
        return False


_OTP_HMAC_PREFIX = "hmac-sha256:"


def _compute_otp_hmac(otp_plain: str, *, onboarding_id: int | None = None) -> str:
    settings = get_settings()
    msg = f"{onboarding_id}:{otp_plain}" if onboarding_id is not None else otp_plain
    return hmac.new(
        settings.OTP_PEPPER.encode("utf-8"),
        msg.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def hash_otp(otp_plain: str, *, onboarding_id: int | None = None) -> str:
    """Hash a one-time verification code using keyed HMAC-SHA256 with OTP_PEPPER."""
    return f"{_OTP_HMAC_PREFIX}{_compute_otp_hmac(otp_plain, onboarding_id=onboarding_id)}"


def verify_otp(otp_plain: str, stored_hash: str, *, onboarding_id: int | None = None) -> bool:
    """Verify an OTP in constant time using HMAC-SHA256 (or legacy bcrypt hash fallback)."""
    if stored_hash.startswith(_OTP_HMAC_PREFIX):
        expected = stored_hash[len(_OTP_HMAC_PREFIX) :]
        candidate = _compute_otp_hmac(otp_plain, onboarding_id=onboarding_id)
        return hmac.compare_digest(expected, candidate)
    return verify_password(otp_plain, stored_hash)


def _create_token(
    subject: str | int,
    role: str,
    token_type: str,
    expires_delta: timedelta,
    token_version: int = 1,
    session_id: int | None = None,
) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "type": token_type,
        "ver": token_version,
        "jti": uuid.uuid4().hex,
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "iat": now,
        "exp": now + expires_delta,
    }
    if session_id is not None:
        payload["sid"] = session_id
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_access_token(user_id: int, role: str, token_version: int = 1, *, session_id: int) -> str:
    settings = get_settings()
    return _create_token(
        subject=user_id,
        role=role,
        token_type="access",
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        token_version=token_version,
        session_id=session_id,
    )


def create_refresh_token(user_id: int, role: str, token_version: int = 1) -> str:
    settings = get_settings()
    return _create_token(
        subject=user_id,
        role=role,
        token_type="refresh",
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        token_version=token_version,
    )


def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT token including issuer, audience, and expiry."""
    settings = get_settings()
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        audience=settings.JWT_AUDIENCE,
        issuer=settings.JWT_ISSUER,
        options={"require": ["sub", "type", "exp", "iat", "jti", "ver"]},
    )
