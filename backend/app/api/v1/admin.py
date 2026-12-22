"""Admin API routes for Module 1 (Users/RBAC/Audit) & Module 2 (Lawyer Verification)."""

import csv
from datetime import datetime, timedelta, timezone
from io import StringIO
import mimetypes
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.agents.llm_helper import to_agent_run_detail
from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.encryption import decrypt_bytes, safe_resolve_storage_path, secure_delete_file
from app.core.permissions import Role, require_roles
from app.db.models import AIRun, AuditLog, CaseReport, Document, LawyerOnboarding, LawyerProfile, User
from app.db.session import get_db
from app.schemas.auth import AdminUserUpdateRequest, AuditLogResponse, UserResponse
from app.schemas.intelligence import AgentRunDetailResponse
from app.schemas.lawyer import LawyerVerificationDecisionRequest, LawyerWithUserResponse
from app.schemas.onboarding_multilingual import AdminOnboardingDecisionRequest, OnboardingResponse
from app.services.auth_service import admin_update_user
from app.services.lawyer_service import (
    admin_decide_lawyer_verification,
    to_lawyer_with_user_response,
)
from app.services.onboarding_service import admin_decide_onboarding, to_onboarding_response

router = APIRouter(
    prefix="/admin",
    tags=["Admin: Verification, RBAC & Audit Logs"],
    dependencies=[Depends(require_roles(Role.ADMIN))],
)


@router.get("/users", response_model=list[UserResponse])
def list_users(
    role: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(User).order_by(User.user_id.desc())
    if role:
        stmt = stmt.where(User.role == role)
    if status_filter:
        stmt = stmt.where(User.status == status_filter)
    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(User.name.ilike(term) | User.email.ilike(term))
    return db.scalars(stmt).all()


@router.patch("/users/{user_id}/role-status", response_model=UserResponse)
def update_user_role_or_status(
    user_id: int,
    payload: AdminUserUpdateRequest,
    request: Request,
    admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return admin_update_user(
        db,
        admin_user=admin_user,
        target_user_id=user_id,
        payload=payload,
        request=request,
    )


@router.get("/lawyers", response_model=list[LawyerWithUserResponse])
def list_lawyer_applications(
    verification_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = (
        select(LawyerProfile)
        .options(joinedload(LawyerProfile.user))
        .order_by(LawyerProfile.created_at.desc())
    )
    if verification_status:
        stmt = stmt.where(LawyerProfile.verification_status == verification_status)
    profiles = db.scalars(stmt).all()
    return [to_lawyer_with_user_response(p) for p in profiles]


@router.get("/lawyers/{lawyer_id}/document")
def download_lawyer_verification_document(
    lawyer_id: int,
    request: Request,
    admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    profile = db.get(LawyerProfile, lawyer_id)
    if profile is None or not profile.verification_doc_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Verification document not found.",
        )
    doc_path = safe_resolve_storage_path(profile.verification_doc_path)
    if not doc_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored document file is missing on server.",
        )
    raw_bytes = decrypt_bytes(doc_path.read_bytes())
    safe_name = Path(profile.verification_doc_name or doc_path.name).name.replace('"', "")
    media_type = mimetypes.guess_type(safe_name)[0] or "application/octet-stream"
    record_audit(
        db,
        user_id=admin_user.user_id,
        action="VERIFICATION_DOC_DOWNLOADED",
        resource_id=profile.lawyer_id,
        details=f"file={safe_name}",
        request=request,
    )
    return Response(
        content=raw_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )


@router.patch("/lawyers/{lawyer_id}/verify", response_model=LawyerWithUserResponse)
def verify_lawyer(
    lawyer_id: int,
    payload: LawyerVerificationDecisionRequest,
    request: Request,
    admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    profile = admin_decide_lawyer_verification(
        db,
        admin_user=admin_user,
        lawyer_id=lawyer_id,
        payload=payload,
        request=request,
    )
    return to_lawyer_with_user_response(profile)


@router.get("/audit-logs", response_model=list[AuditLogResponse])
def list_audit_logs(
    action: str | None = Query(default=None),
    user_id: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog).order_by(AuditLog.log_id.desc()).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if user_id is not None:
        stmt = stmt.where(AuditLog.user_id == user_id)
    return db.scalars(stmt).all()


@router.get("/audit-logs/export")
def export_audit_logs_csv(
    db: Session = Depends(get_db),
):
    """Export audit trail as CSV for security compliance (Module 15)."""
    logs = db.scalars(select(AuditLog).order_by(AuditLog.log_id.desc()).limit(1000)).all()
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(["log_id", "timestamp", "user_id", "action", "resource_id", "details", "ip_address"])
    for l in logs:
        writer.writerow([l.log_id, l.timestamp.isoformat(), l.user_id, l.action, l.resource_id, l.details, l.ip_address])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="nyaya_veda_audit_logs.csv"'},
    )


@router.get("/ai-runs", response_model=list[AgentRunDetailResponse])
def monitor_ai_runs(
    agent: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Monitor AI agent runs across all cases (Activity Diagram: Monitor AI Runs)."""
    stmt = select(AIRun).order_by(AIRun.run_id.desc()).limit(limit)
    if agent:
        stmt = stmt.where(AIRun.agent == agent)
    return [to_agent_run_detail(r) for r in db.scalars(stmt).all()]


@router.get("/onboarding", response_model=list[OnboardingResponse])
def list_all_onboarding_requests(
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(LawyerOnboarding)
        .options(
            joinedload(LawyerOnboarding.new_lawyer),
            joinedload(LawyerOnboarding.senior_user),
        )
        .order_by(LawyerOnboarding.onboarding_id.desc())
    ).all()
    return [to_onboarding_response(r) for r in rows]


@router.patch("/onboarding/{onboarding_id}/decide", response_model=OnboardingResponse)
def decide_onboarding(
    onboarding_id: int,
    payload: AdminOnboardingDecisionRequest,
    request: Request,
    admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    rec = admin_decide_onboarding(
        db,
        onboarding_id=onboarding_id,
        admin_user=admin_user,
        payload=payload,
        request=request,
    )
    return to_onboarding_response(rec)


@router.post("/retention/purge")
def purge_expired_data(
    request: Request,
    retention_days: int | None = Query(default=None, ge=1, le=3650),
    admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Purge expired onboarding OTPs and stale confidential artifacts per retention policy."""
    settings = get_settings()
    days = retention_days if retention_days is not None else settings.DATA_RETENTION_DAYS
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)

    expired_otps = 0
    for rec in db.scalars(
        select(LawyerOnboarding).where(LawyerOnboarding.otp_status == "pending_otp")
    ).all():
        if rec.otp_expires_at is not None:
            exp = rec.otp_expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if now > exp:
                rec.otp_status = "expired"
                rec.otp_hash = None
                expired_otps += 1

    purged_rejected_docs = 0
    for rec in db.scalars(
        select(LawyerOnboarding).where(
            LawyerOnboarding.approval_status == "rejected",
            LawyerOnboarding.created_at < cutoff,
            LawyerOnboarding.document_path.is_not(None),
        )
    ).all():
        secure_delete_file(rec.document_path)
        rec.document_path = None
        purged_rejected_docs += 1

    purged_reports = 0
    for rep in db.scalars(select(CaseReport).where(CaseReport.created_at < cutoff)).all():
        db.delete(rep)
        purged_reports += 1

    db.commit()
    record_audit(
        db,
        user_id=admin_user.user_id,
        action="DATA_RETENTION_PURGED",
        details=(
            f"retention_days={days}, expired_otps={expired_otps}, "
            f"purged_rejected_docs={purged_rejected_docs}, purged_reports={purged_reports}"
        ),
        request=request,
    )
    return {
        "retention_days": days,
        "expired_otps_cleared": expired_otps,
        "purged_rejected_onboarding_docs": purged_rejected_docs,
        "purged_old_reports": purged_reports,
    }
