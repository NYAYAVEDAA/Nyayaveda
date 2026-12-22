"""Audit trail helper writing sanitized security events to AUDIT_LOGS (Table 4.13)."""

import re

from fastapi import Request
from sqlalchemy.orm import Session

from app.db.models import AuditLog

_SENSITIVE_KV_RE = re.compile(
    r"(?i)\b(password|passwd|otp|token|secret|api_key|authorization|bearer)\s*[:=]\s*[^\s,;]+"
)


def sanitize_audit_details(details: str | None) -> str | None:
    """Strip any secret/password/OTP/token values before persisting audit details."""
    if details is None:
        return None
    cleaned = _SENSITIVE_KV_RE.sub(lambda m: f"{m.group(1)}=[REDACTED]", details)
    return cleaned[:1000]


def record_audit(
    db: Session,
    *,
    action: str,
    user_id: int | None = None,
    resource_id: str | int | None = None,
    details: str | None = None,
    request: Request | None = None,
) -> AuditLog:
    """Persist a sanitized audit log entry in the current DB session."""
    ip_address = None
    if request is not None and request.client is not None:
        ip_address = request.client.host

    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_id=str(resource_id)[:255] if resource_id is not None else None,
        details=sanitize_audit_details(details),
        ip_address=ip_address,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
