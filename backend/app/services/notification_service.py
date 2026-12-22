"""Phase 8 Notification Service: Deduplicated In-App + Safe Email Alerts via Existing Configured Channels."""

from collections import deque
from datetime import datetime, timezone
from email.message import EmailMessage
import logging
import smtplib
from threading import Lock

import httpx
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Notification, NotificationPreference, User

logger = logging.getLogger(__name__)

_NOTIF_LOCK = Lock()
_DEV_NOTIFICATION_OUTBOX: deque[dict] = deque(maxlen=200)

_CATEGORY_PREF_MAP = {
    "hearing_reminder": "hearing_reminders",
    "hearing_scheduled": "hearing_reminders",
    "hearing_rescheduled": "hearing_reminders",
    "deadline_reminder": "deadline_reminders",
    "deadline_overdue": "deadline_reminders",
    "task_assigned": "task_updates",
    "task_updated": "task_updates",
    "task_submitted": "task_updates",
    "task_overdue": "task_updates",
    "review_requested": "approval_alerts",
    "approval_decision": "approval_alerts",
    "case_status_changed": "task_updates",
    "case_assigned": "task_updates",
    "consultation_requested": "hearing_reminders",
    "consultation_accepted": "hearing_reminders",
    "consultation_rejected": "hearing_reminders",
    "consultation_scheduled": "hearing_reminders",
    "consultation_rescheduled": "hearing_reminders",
    "consultation_cancelled": "hearing_reminders",
    "consultation_reminder": "hearing_reminders",
    "consultation_message": "task_updates",
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def clear_notification_outbox() -> None:
    with _NOTIF_LOCK:
        _DEV_NOTIFICATION_OUTBOX.clear()


def get_notification_outbox_for_test(*, user_id: int | None = None, event_type: str | None = None) -> list[dict]:
    with _NOTIF_LOCK:
        rows = list(_DEV_NOTIFICATION_OUTBOX)
    return [
        r
        for r in rows
        if (user_id is None or r["user_id"] == user_id) and (event_type is None or r["event_type"] == event_type)
    ]


def get_or_create_preferences(db: Session, *, user_id: int) -> NotificationPreference:
    pref = db.scalar(select(NotificationPreference).where(NotificationPreference.user_id == user_id))
    if pref is None:
        pref = NotificationPreference(user_id=user_id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


def update_preferences(
    db: Session,
    *,
    user_id: int,
    email_enabled: bool,
    in_app_enabled: bool,
    hearing_reminders: bool,
    deadline_reminders: bool,
    task_updates: bool,
    approval_alerts: bool,
) -> NotificationPreference:
    pref = get_or_create_preferences(db, user_id=user_id)
    pref.email_enabled = email_enabled
    pref.in_app_enabled = in_app_enabled
    pref.hearing_reminders = hearing_reminders
    pref.deadline_reminders = deadline_reminders
    pref.task_updates = task_updates
    pref.approval_alerts = approval_alerts
    db.commit()
    db.refresh(pref)
    return pref


def _dispatch_email_notification(*, recipient: User, subject: str, safe_body: str, event_type: str) -> tuple[str, str | None]:
    settings = get_settings()
    channel = settings.OTP_DELIVERY_CHANNEL

    if channel == "dev_sink":
        with _NOTIF_LOCK:
            _DEV_NOTIFICATION_OUTBOX.append(
                {
                    "user_id": recipient.user_id,
                    "email": recipient.email,
                    "event_type": event_type,
                    "subject": subject,
                }
            )
        return "sent", None

    if channel == "brevo":
        if not settings.BREVO_API_KEY or not settings.BREVO_SENDER_EMAIL:
            return "failed", "Brevo credentials missing"
        try:
            resp = httpx.post(
                settings.BREVO_API_URL,
                headers={
                    "api-key": settings.BREVO_API_KEY,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json={
                    "sender": {"name": settings.BREVO_SENDER_NAME, "email": settings.BREVO_SENDER_EMAIL},
                    "to": [{"email": recipient.email, "name": recipient.name}],
                    "subject": subject[:140],
                    "textContent": safe_body,
                },
                timeout=8.0,
            )
            if resp.status_code >= 400:
                return "failed", f"Brevo status {resp.status_code}"
            return "sent", None
        except Exception as exc:
            logger.warning("Brevo notification email error for user=%s: %s", recipient.user_id, type(exc).__name__)
            return "failed", type(exc).__name__

    if channel == "smtp" and settings.OTP_SMTP_HOST:
        try:
            msg = EmailMessage()
            msg["Subject"] = subject[:140]
            msg["From"] = settings.OTP_SMTP_FROM
            msg["To"] = recipient.email
            msg.set_content(safe_body)
            with smtplib.SMTP(settings.OTP_SMTP_HOST, settings.OTP_SMTP_PORT, timeout=8) as smtp:
                smtp.starttls()
                if settings.OTP_SMTP_USERNAME:
                    smtp.login(settings.OTP_SMTP_USERNAME, settings.OTP_SMTP_PASSWORD)
                smtp.send_message(msg)
            return "sent", None
        except Exception as exc:
            return "failed", type(exc).__name__

    return "sent", None


def send_workflow_notification(
    db: Session,
    *,
    user_id: int,
    case_id: int | None,
    event_type: str,
    title: str,
    message: str,
    dedup_key: str | None = None,
) -> Notification | None:
    """Create a deduplicated notification without exposing confidential case specifics over email."""
    if dedup_key:
        existing = db.scalar(select(Notification).where(Notification.dedup_key == dedup_key))
        if existing is not None:
            return existing

    recipient = db.get(User, user_id)
    if recipient is None or recipient.status != "active":
        return None

    pref = get_or_create_preferences(db, user_id=user_id)
    pref_attr = _CATEGORY_PREF_MAP.get(event_type)
    if pref_attr and not getattr(pref, pref_attr, True):
        return None
    if not pref.in_app_enabled and not pref.email_enabled:
        return None

    channel = "both" if (pref.in_app_enabled and pref.email_enabled) else ("in_app" if pref.in_app_enabled else "email")
    delivery_status = "sent"
    failure_reason = None

    if pref.email_enabled:
        # Never embed confidential document or client contents in outbound email bodies
        safe_email_body = (
            f"Hello {recipient.name},\n\n"
            f"You have a workflow update in NYAYAVEDA: {title}\n"
            f"Reference: Case #{case_id if case_id is not None else 'N/A'} | Event: {event_type}\n\n"
            "Sign in to your authorized NYAYAVEDA workspace to view full details securely."
        )
        delivery_status, failure_reason = _dispatch_email_notification(
            recipient=recipient,
            subject=f"NYAYAVEDA Workflow Alert: {title[:80]}",
            safe_body=safe_email_body,
            event_type=event_type,
        )

    row = Notification(
        user_id=user_id,
        case_id=case_id,
        event_type=event_type,
        title=title[:255],
        message=message[:1000],
        dedup_key=dedup_key,
        delivery_channel=channel,
        delivery_status=delivery_status,
        failure_reason=failure_reason,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_user_notifications(db: Session, *, user_id: int, unread_only: bool = False) -> list[Notification]:
    stmt = select(Notification).where(Notification.user_id == user_id).order_by(Notification.notification_id.desc())
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    return list(db.scalars(stmt).all())


def mark_notification_read(db: Session, *, notification_id: int, user_id: int) -> Notification:
    notif = db.get(Notification, notification_id)
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    if notif.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot access another user's notification.")
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = _utcnow()
        notif.delivery_status = "read"
        db.commit()
        db.refresh(notif)
    return notif
