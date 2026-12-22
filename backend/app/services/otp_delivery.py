"""Secure OTP delivery channels for Senior Lawyer onboarding verification.

OTPs are sent only to the verified Senior Lawyer's registered channel (SMTP email,
signed webhook, or thread-safe in-memory dev sink for automated tests/local dev).
Plaintext OTPs are never logged or returned to the onboarding applicant.
"""

from collections import deque
from email.message import EmailMessage
import json
import logging
import smtplib
from threading import Lock
import urllib.request

from fastapi import HTTPException, status
import httpx

from app.core.config import get_settings
from app.core.url_security import validate_external_url

logger = logging.getLogger(__name__)

_OUTBOX_LOCK = Lock()
_DEV_OTP_OUTBOX: deque[dict] = deque(maxlen=100)


def clear_otp_outbox() -> None:
    """Clear the in-memory development/test OTP outbox."""
    with _OUTBOX_LOCK:
        _DEV_OTP_OUTBOX.clear()


def get_last_dispatched_otp_for_test(
    *,
    onboarding_id: int | None = None,
    senior_email: str | None = None,
) -> str | None:
    """Retrieve the latest OTP from the test/dev sink (never exposed via HTTP in prod)."""
    with _OUTBOX_LOCK:
        for entry in reversed(_DEV_OTP_OUTBOX):
            if onboarding_id is not None and entry["onboarding_id"] != onboarding_id:
                continue
            if senior_email is not None and entry["senior_email"].lower() != senior_email.lower():
                continue
            return entry["otp"]
    return None


def deliver_otp_to_senior(
    *,
    onboarding_id: int,
    senior_email: str,
    senior_name: str,
    applicant_name: str,
    applicant_enrollment_no: str,
    otp_plain: str,
    expires_minutes: int,
) -> str:
    """Deliver an onboarding OTP exclusively to the registered Senior Lawyer."""
    settings = get_settings()
    channel = settings.OTP_DELIVERY_CHANNEL

    if settings.ENVIRONMENT == "production" and channel == "dev_sink":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Secure OTP delivery channel is not configured for production.",
        )

    if channel == "brevo":
        if not settings.BREVO_API_KEY or not settings.BREVO_SENDER_EMAIL:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Brevo OTP delivery is not configured (missing BREVO_API_KEY or BREVO_SENDER_EMAIL).",
            )
        text_body = (
            f"Dear {senior_name},\n\n"
            f"Advocate {applicant_name} (Enrollment: {applicant_enrollment_no}) has requested "
            f"onboarding verification under your supervision (Request #{onboarding_id}).\n\n"
            f"Your one-time verification code is: {otp_plain}\n"
            f"This code expires in {expires_minutes} minutes and can be used only once.\n\n"
            "If you did not expect this request, reject it in your NYAYAVEDA Senior Portal."
        )
        try:
            resp = httpx.post(
                settings.BREVO_API_URL,
                headers={
                    "api-key": settings.BREVO_API_KEY,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json={
                    "sender": {
                        "name": settings.BREVO_SENDER_NAME,
                        "email": settings.BREVO_SENDER_EMAIL,
                    },
                    "to": [{"email": senior_email, "name": senior_name}],
                    "subject": "NYAYAVEDA - Junior Advocate Onboarding Verification Code",
                    "textContent": text_body,
                },
                timeout=10.0,
            )
            if resp.status_code >= 400:
                logger.error(
                    "Brevo OTP dispatch failed for onboarding_id=%s status=%s",
                    onboarding_id,
                    resp.status_code,
                )
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to deliver verification code via Brevo email service.",
                )
        except HTTPException:
            raise
        except Exception as exc:
            logger.error("Brevo OTP dispatch error for onboarding_id=%s", onboarding_id)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to deliver verification code via Brevo email service.",
            ) from exc
        logger.info("OTP dispatched via Brevo API for onboarding_id=%s (plaintext OTP suppressed)", onboarding_id)
        return "brevo"

    if channel == "smtp":
        if not settings.OTP_SMTP_HOST:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OTP SMTP host is not configured.",
            )
        msg = EmailMessage()
        msg["Subject"] = "NYAYAVEDA - Junior Advocate Onboarding Verification Code"
        msg["From"] = settings.OTP_SMTP_FROM
        msg["To"] = senior_email
        msg.set_content(
            f"Dear {senior_name},\n\n"
            f"Advocate {applicant_name} (Enrollment: {applicant_enrollment_no}) has requested "
            f"onboarding verification under your supervision (Request #{onboarding_id}).\n\n"
            f"Your one-time verification code is: {otp_plain}\n"
            f"This code expires in {expires_minutes} minutes and can be used only once.\n\n"
            "If you did not expect this request, reject it in your NYAYAVEDA Senior Portal."
        )
        try:
            with smtplib.SMTP(settings.OTP_SMTP_HOST, settings.OTP_SMTP_PORT, timeout=10) as smtp:
                smtp.starttls()
                if settings.OTP_SMTP_USER and settings.OTP_SMTP_PASSWORD:
                    smtp.login(settings.OTP_SMTP_USER, settings.OTP_SMTP_PASSWORD)
                smtp.send_message(msg)
        except Exception as exc:
            logger.error("Failed to dispatch OTP email to senior_user for onboarding_id=%s", onboarding_id)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to deliver verification code via SMTP channel.",
            ) from exc
        return "smtp"

    if channel == "webhook":
        if not settings.OTP_WEBHOOK_URL:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OTP webhook URL is not configured.",
            )
        safe_webhook_url = validate_external_url(settings.OTP_WEBHOOK_URL)
        payload = json.dumps(
            {
                "event": "onboarding_otp",
                "onboarding_id": onboarding_id,
                "senior_email": senior_email,
                "senior_name": senior_name,
                "applicant_name": applicant_name,
                "applicant_enrollment_no": applicant_enrollment_no,
                "otp": otp_plain,
                "expires_minutes": expires_minutes,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            safe_webhook_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status >= 400:
                    raise RuntimeError(f"Webhook returned {resp.status}")
        except Exception as exc:
            logger.error("Failed to dispatch OTP webhook for onboarding_id=%s", onboarding_id)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to deliver verification code via webhook channel.",
            ) from exc
        return "webhook"

    # dev_sink (non-production only)
    with _OUTBOX_LOCK:
        _DEV_OTP_OUTBOX.append(
            {
                "onboarding_id": onboarding_id,
                "senior_email": senior_email,
                "otp": otp_plain,
            }
        )
    logger.info(
        "OTP dispatched via dev_sink for onboarding_id=%s (plaintext OTP suppressed)",
        onboarding_id,
    )
    return "dev_sink"


def get_last_password_reset_otp_for_test(*, email: str) -> str | None:
    """Retrieve latest password-reset OTP from test/dev sink (never returned via HTTP)."""
    with _OUTBOX_LOCK:
        for entry in reversed(_DEV_OTP_OUTBOX):
            if entry.get("kind") == "password_reset" and entry.get("email", "").lower() == email.lower():
                return entry["otp"]
    return None


def deliver_password_reset_otp(
    *,
    user_email: str,
    user_name: str,
    otp_plain: str,
    expires_minutes: int,
) -> str:
    """Deliver password reset OTP strictly to the user's registered email address."""
    settings = get_settings()
    channel = settings.OTP_DELIVERY_CHANNEL

    if settings.ENVIRONMENT == "production" and channel == "dev_sink":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Secure OTP delivery channel is not configured for production.",
        )

    text_body = (
        f"Dear {user_name},\n\n"
        f"We received a request to reset your NYAYAVEDA account password.\n\n"
        f"Your 6-digit password reset code is: {otp_plain}\n"
        f"This code expires in {expires_minutes} minutes and can be used only once.\n\n"
        "If you did not request this reset, please ignore this email and review your active sessions."
    )

    if channel == "brevo":
        if not settings.BREVO_API_KEY or not settings.BREVO_SENDER_EMAIL:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Brevo OTP delivery is not configured (missing BREVO_API_KEY or BREVO_SENDER_EMAIL).",
            )
        try:
            resp = httpx.post(
                settings.BREVO_API_URL,
                headers={
                    "api-key": settings.BREVO_API_KEY,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json={
                    "sender": {
                        "name": settings.BREVO_SENDER_NAME,
                        "email": settings.BREVO_SENDER_EMAIL,
                    },
                    "to": [{"email": user_email, "name": user_name}],
                    "subject": "NYAYAVEDA - Password Reset Verification Code",
                    "textContent": text_body,
                },
                timeout=10.0,
            )
            if resp.status_code >= 400:
                logger.error("Brevo password reset OTP dispatch failed status=%s", resp.status_code)
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to deliver password reset OTP via Brevo email service.",
                )
        except HTTPException:
            raise
        except Exception as exc:
            logger.error("Brevo password reset OTP dispatch error")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to deliver password reset OTP via Brevo email service.",
            ) from exc
        logger.info("Password reset OTP dispatched via Brevo API (plaintext OTP suppressed)")
        return "brevo"

    if channel == "smtp":
        if not settings.OTP_SMTP_HOST:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OTP SMTP host is not configured.",
            )
        msg = EmailMessage()
        msg["Subject"] = "NYAYAVEDA - Password Reset Verification Code"
        msg["From"] = settings.OTP_SMTP_FROM
        msg["To"] = user_email
        msg.set_content(text_body)
        try:
            with smtplib.SMTP(settings.OTP_SMTP_HOST, settings.OTP_SMTP_PORT, timeout=10) as smtp:
                smtp.starttls()
                if settings.OTP_SMTP_USER and settings.OTP_SMTP_PASSWORD:
                    smtp.login(settings.OTP_SMTP_USER, settings.OTP_SMTP_PASSWORD)
                smtp.send_message(msg)
        except Exception as exc:
            logger.error("Failed to dispatch password reset OTP via SMTP")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to deliver password reset OTP via SMTP channel.",
            ) from exc
        return "smtp"

    if channel == "webhook":
        if not settings.OTP_WEBHOOK_URL:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OTP webhook URL is not configured.",
            )
        safe_webhook_url = validate_external_url(settings.OTP_WEBHOOK_URL)
        payload = json.dumps(
            {
                "event": "password_reset_otp",
                "email": user_email,
                "name": user_name,
                "otp": otp_plain,
                "expires_minutes": expires_minutes,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            safe_webhook_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status >= 400:
                    raise RuntimeError(f"Webhook returned {resp.status}")
        except Exception as exc:
            logger.error("Failed to dispatch password reset OTP webhook")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to deliver password reset OTP via webhook channel.",
            ) from exc
        return "webhook"

    with _OUTBOX_LOCK:
        _DEV_OTP_OUTBOX.append({"kind": "password_reset", "email": user_email, "otp": otp_plain})
    logger.info("Password reset OTP dispatched via dev_sink (plaintext OTP suppressed)")
    return "dev_sink"
