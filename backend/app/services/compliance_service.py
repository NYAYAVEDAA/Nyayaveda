"""Phase 10 Compliance & Security Operations Service: DPDP Consents, DSR Export, Retention, Breach Log & Key Rotation."""

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.encryption import rotate_encrypted_text
from app.db.models import (
    AIDraft,
    AuditLog,
    Case,
    Consultation,
    ConsultationMessage,
    DataBreachIncident,
    DataSubjectRequest,
    Document,
    DraftVersion,
    Note,
    Notification,
    PrivacyConsent,
    User,
)
from app.schemas.compliance import (
    BreachCreateRequest,
    ConsentCreateRequest,
    DSRCreateRequest,
    DSRProcessRequest,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_privacy_notice() -> dict[str, Any]:
    settings = get_settings()
    return {
        "notice_version": settings.PRIVACY_NOTICE_VERSION,
        "applicable_frameworks": [
            "Digital Personal Data Protection Act, 2023 (India)",
            "Information Technology Act, 2000 & IT (Reasonable Security Practices) Rules",
            "Bar Council of India Rules on Advocate–Client Privilege & Professional Confidentiality",
        ],
        "purposes": [
            {"purpose": "account_management", "description": "Identity authentication, RBAC verification & active session security."},
            {"purpose": "legal_case_processing", "description": "Case workspaces, hearings, deadlines & encrypted document management."},
            {"purpose": "ai_assisted_analysis", "description": "Permission-aware RAG & agent drafting strictly on authorized case data."},
            {"purpose": "communications", "description": "Deduplicated appointment alerts and encrypted lawyer-client messaging."},
        ],
        "data_minimization_statement": (
            "NYAYAVEDA collects only essential identity, advocate credential, and case workspace records. "
            "Passwords, OTPs, JWTs, and confidential file payloads are excluded from audit logs and email bodies."
        ),
        "retention_days": settings.DATA_RETENTION_DAYS,
        "third_party_processors": [
            {
                "processor": "OpenRouter / External LLM API",
                "enabled": bool(settings.OPENROUTER_API_KEY),
                "confidential_docs_blocked_by_default": not settings.ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS,
                "pii_redaction_enabled": settings.REDACT_PII_FOR_EXTERNAL_LLM,
            },
            {
                "processor": "Brevo / SMTP Transactional Email",
                "channel": settings.OTP_DELIVERY_CHANNEL,
                "data_sent": "Only security OTPs or generic redacted workflow alert titles (never document text).",
            },
        ],
        "compliance_disclaimer": (
            "Technical controls support DPDP Act 2023, IT Act, and advocate confidentiality readiness, "
            "but do not constitute formal legal certification. Qualified legal review is required before production launch."
        ),
    }


def record_consent(
    db: Session,
    *,
    user: User,
    payload: ConsentCreateRequest,
    request: Request | None = None,
) -> PrivacyConsent:
    settings = get_settings()
    existing = db.scalar(
        select(PrivacyConsent).where(
            PrivacyConsent.user_id == user.user_id,
            PrivacyConsent.purpose == payload.purpose,
            PrivacyConsent.notice_version == settings.PRIVACY_NOTICE_VERSION,
        )
    )
    ip_addr = request.client.host if (request and request.client) else None
    if existing is not None:
        existing.granted = payload.granted
        existing.revoked_at = None if payload.granted else _utcnow()
        row = existing
    else:
        row = PrivacyConsent(
            user_id=user.user_id,
            notice_version=settings.PRIVACY_NOTICE_VERSION,
            purpose=payload.purpose,
            granted=payload.granted,
            ip_address=ip_addr,
            revoked_at=None if payload.granted else _utcnow(),
        )
        db.add(row)
    db.commit()
    db.refresh(row)
    record_audit(
        db,
        user_id=user.user_id,
        action="PRIVACY_CONSENT_UPDATED",
        resource_id=f"user:{user.user_id}/consent:{row.consent_id}",
        details=f"purpose={row.purpose}, granted={row.granted}, ver={row.notice_version}",
        request=request,
    )
    return row


def list_user_consents(db: Session, *, user_id: int) -> list[PrivacyConsent]:
    return list(
        db.scalars(
            select(PrivacyConsent)
            .where(PrivacyConsent.user_id == user_id)
            .order_by(PrivacyConsent.consent_id.desc())
        ).all()
    )


def submit_dsr(
    db: Session,
    *,
    user: User,
    payload: DSRCreateRequest,
    request: Request | None = None,
) -> DataSubjectRequest:
    row = DataSubjectRequest(
        user_id=user.user_id,
        request_type=payload.request_type,
        details=payload.details.strip() if payload.details else None,
        status="pending",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    record_audit(
        db,
        user_id=user.user_id,
        action="DPDP_DSR_SUBMITTED",
        resource_id=f"dsr:{row.request_id}",
        details=f"type={row.request_type}",
        request=request,
    )
    return row


def process_dsr(
    db: Session,
    *,
    request_id: int,
    admin_user: User,
    payload: DSRProcessRequest,
    request: Request | None = None,
) -> DataSubjectRequest:
    row = db.get(DataSubjectRequest, request_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Data subject request not found.")
    row.status = payload.status
    row.processed_by = admin_user.user_id
    if payload.response_summary is not None:
        row.response_summary = payload.response_summary.strip()
    if payload.status in {"completed", "rejected"}:
        row.completed_at = _utcnow()
    db.commit()
    db.refresh(row)
    record_audit(
        db,
        user_id=admin_user.user_id,
        action="DPDP_DSR_PROCESSED",
        resource_id=f"dsr:{row.request_id}",
        details=f"status={row.status}",
        request=request,
    )
    return row


def export_personal_data_bundle(db: Session, *, user: User, request: Request | None = None) -> dict[str, Any]:
    """Assemble DPDP data access export strictly for the authenticated user."""
    consents = list_user_consents(db, user_id=user.user_id)
    cases = db.scalars(select(Case).where(Case.owner_id == user.user_id)).all()
    consults = db.scalars(select(Consultation).where(Consultation.public_user_id == user.user_id)).all()
    record_audit(
        db,
        user_id=user.user_id,
        action="DPDP_PERSONAL_DATA_EXPORTED",
        resource_id=f"user:{user.user_id}",
        details=f"cases={len(cases)}, consultations={len(consults)}",
        request=request,
    )
    return {
        "user_id": user.user_id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "status": user.status,
        "consents": [{"purpose": c.purpose, "granted": c.granted, "version": c.notice_version} for c in consents],
        "owned_case_count": len(cases),
        "consultation_count": len(consults),
        "exported_at": _utcnow().isoformat(),
    }


def log_breach_incident(
    db: Session,
    *,
    admin_user: User,
    payload: BreachCreateRequest,
    request: Request | None = None,
) -> DataBreachIncident:
    row = DataBreachIncident(
        severity=payload.severity,
        summary=payload.summary.strip(),
        affected_scope=payload.affected_scope.strip(),
        containment_actions=payload.containment_actions.strip() if payload.containment_actions else None,
        authority_notified=payload.authority_notified,
        status="investigating",
        reported_by=admin_user.user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    record_audit(
        db,
        user_id=admin_user.user_id,
        action="SECURITY_BREACH_LOGGED",
        resource_id=f"breach:{row.incident_id}",
        details=f"severity={row.severity}, scope={row.affected_scope}",
        request=request,
    )
    return row


def rotate_encrypted_records(db: Session, *, admin_user: User, request: Request | None = None) -> dict[str, int]:
    """Re-encrypt stored encrypted texts in PostgreSQL/SQLite under the active primary Fernet key."""
    rotated = 0
    for d in db.scalars(select(Document)).all():
        if d.extracted_text:
            d.extracted_text = rotate_encrypted_text(d.extracted_text)
            rotated += 1
    for n in db.scalars(select(Note)).all():
        if n.note_text:
            n.note_text = rotate_encrypted_text(n.note_text)
            rotated += 1
    for dr in db.scalars(select(AIDraft)).all():
        if dr.draft_content:
            dr.draft_content = rotate_encrypted_text(dr.draft_content) or ""
            rotated += 1
    for dv in db.scalars(select(DraftVersion)).all():
        if dv.draft_content:
            dv.draft_content = rotate_encrypted_text(dv.draft_content) or ""
            rotated += 1
    for m in db.scalars(select(ConsultationMessage)).all():
        if m.encrypted_body:
            m.encrypted_body = rotate_encrypted_text(m.encrypted_body) or ""
            rotated += 1
    db.commit()
    record_audit(
        db,
        user_id=admin_user.user_id,
        action="ENCRYPTION_KEYS_ROTATED",
        resource_id="encryption_rotation",
        details=f"rotated_fields={rotated}",
        request=request,
    )
    return {"rotated_records": rotated}


def run_retention_cleanup(db: Session, *, admin_user: User, dry_run: bool = True, request: Request | None = None) -> dict[str, Any]:
    """Identify or purge expired read notifications beyond DATA_RETENTION_DAYS."""
    settings = get_settings()
    cutoff = _utcnow() - timedelta(days=max(30, settings.DATA_RETENTION_DAYS))
    expired_notifs = db.scalars(
        select(Notification).where(Notification.is_read.is_(True), Notification.created_at < cutoff)
    ).all()
    count = len(expired_notifs)
    if not dry_run and count > 0:
        for row in expired_notifs:
            db.delete(row)
        db.commit()
    record_audit(
        db,
        user_id=admin_user.user_id,
        action="DATA_RETENTION_RUN",
        resource_id="retention_policy",
        details=f"dry_run={dry_run}, eligible_notifications={count}",
        request=request,
    )
    return {"dry_run": dry_run, "retention_days": settings.DATA_RETENTION_DAYS, "expired_notifications": count}


def get_security_monitoring_summary(db: Session) -> dict[str, Any]:
    """Centralized monitoring metrics derived strictly from redacted AuditLog entries."""
    logs = db.scalars(select(AuditLog).order_by(AuditLog.log_id.desc()).limit(500)).all()
    counts = {
        "login_failed": 0,
        "suspicious_logins": 0,
        "access_denied": 0,
        "csrf_failed": 0,
        "token_replay_detected": 0,
        "ai_runs_and_retrievals": 0,
    }
    for row in logs:
        act = row.action
        if act == "LOGIN_FAILED":
            counts["login_failed"] += 1
        elif act == "SUSPICIOUS_LOGIN_DETECTED":
            counts["suspicious_logins"] += 1
        elif "DENIED" in act:
            counts["access_denied"] += 1
        elif act == "CSRF_VALIDATION_FAILED":
            counts["csrf_failed"] += 1
        elif act == "REFRESH_TOKEN_REPLAY_DETECTED":
            counts["token_replay_detected"] += 1
        elif act.startswith("AI_") or act.startswith("ORCHESTRATION_"):
            counts["ai_runs_and_retrievals"] += 1
    counts["recent_alerts"] = [
        {"log_id": r.log_id, "action": r.action, "user_id": r.user_id, "timestamp": r.timestamp}
        for r in logs[:15]
        if any(k in r.action for k in ("FAILED", "DENIED", "SUSPICIOUS", "REPLAY", "BREACH"))
    ]
    return counts
