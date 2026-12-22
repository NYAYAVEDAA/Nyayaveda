"""Business logic for Module 16: New Lawyer Onboarding, AI Doc Check, Senior OTP & Account Linking."""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import secrets
import uuid

from fastapi import HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.encryption import encrypt_bytes, secure_delete_file
from app.core.permissions import Role
from app.core.rate_limit import check_rate_limit
from app.core.security import hash_otp, verify_otp
from app.core.upload_security import validate_uploaded_file
from app.db.models import Firm, FirmMember, LawyerOnboarding, LawyerProfile, User
from app.schemas.firm import FirmPermissions
from app.schemas.onboarding_multilingual import (
    AdminOnboardingDecisionRequest,
    OnboardingCreateRequest,
    OnboardingResponse,
    SeniorOTPVerifyRequest,
)
from app.services.ocr_service import extract_text_from_document
from app.services.otp_delivery import deliver_otp_to_senior

ALLOWED_ONBOARDING_EXTS = {".pdf", ".jpg", ".jpeg", ".png", ".docx", ".txt"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def to_onboarding_response(
    rec: LawyerOnboarding,
    *,
    dev_otp_preview: str | None = None,
) -> OnboardingResponse:
    return OnboardingResponse(
        onboarding_id=rec.onboarding_id,
        user_id=rec.user_id,
        applicant_name=rec.new_lawyer.name,
        applicant_email=rec.new_lawyer.email,
        enrollment_no=rec.enrollment_no,
        bar_council=rec.bar_council,
        specialization=rec.specialization,
        location=rec.location,
        senior_user_id=rec.senior_user_id,
        senior_name=rec.senior_user.name if rec.senior_user else None,
        senior_lawyer_id=rec.senior_lawyer_id,
        otp_status=rec.otp_status,
        has_document=bool(rec.document_path),
        document_name=rec.document_name,
        ai_verification_status=rec.ai_verification_status,
        ai_verification_notes=rec.ai_verification_notes,
        approval_status=rec.approval_status,
        linked_status=rec.linked_status,
        dev_otp_preview=dev_otp_preview,
        created_at=rec.created_at,
    )


def _load_onboarding_or_404(db: Session, onboarding_id: int) -> LawyerOnboarding:
    rec = db.scalar(
        select(LawyerOnboarding)
        .options(
            joinedload(LawyerOnboarding.new_lawyer),
            joinedload(LawyerOnboarding.senior_user),
        )
        .where(LawyerOnboarding.onboarding_id == onboarding_id)
    )
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Onboarding record not found.")
    return rec


def _find_verified_senior(db: Session, identifier: str) -> tuple[User, LawyerProfile]:
    ident = identifier.strip()
    profile = db.scalar(
        select(LawyerProfile)
        .options(joinedload(LawyerProfile.user))
        .where(LawyerProfile.enrollment_no == ident.upper())
    )
    if profile is None:
        user = db.scalar(select(User).where(User.email == ident.lower()))
        if user is not None:
            profile = db.scalar(
                select(LawyerProfile)
                .options(joinedload(LawyerProfile.user))
                .where(LawyerProfile.user_id == user.user_id)
            )
    if profile is None or profile.user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No registered Senior Lawyer found matching that email or enrollment number.",
        )
    if profile.verification_status != "verified" or profile.user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The selected Senior Lawyer must be verified and active before sponsoring onboarding.",
        )
    if profile.user.user_id == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid senior user.")
    return profile.user, profile


def create_onboarding_request(
    db: Session,
    *,
    applicant: User,
    payload: OnboardingCreateRequest,
    request: Request | None = None,
) -> tuple[LawyerOnboarding, str]:
    settings = get_settings()
    check_rate_limit(
        f"otp_request:{applicant.user_id}",
        max_requests=settings.OTP_REQUEST_RATE_LIMIT_PER_HOUR,
        window_seconds=3600,
        detail="Too many onboarding OTP requests. Please wait before requesting another code.",
    )

    senior_user, senior_profile = _find_verified_senior(db, payload.senior_identifier)
    if senior_user.user_id == applicant.user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot sponsor your own onboarding request.",
        )

    normalized_enrollment = payload.enrollment_no.strip().upper()
    existing_linked = db.scalar(
        select(LawyerOnboarding).where(
            LawyerOnboarding.user_id == applicant.user_id,
            LawyerOnboarding.linked_status == "linked",
        )
    )
    if existing_linked is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your lawyer account is already verified and linked.",
        )

    existing_pending = db.scalar(
        select(LawyerOnboarding).where(
            LawyerOnboarding.user_id == applicant.user_id,
            LawyerOnboarding.approval_status == "pending",
        )
    )
    if existing_pending is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have a pending onboarding request.",
        )

    # Invalidate any residual non-approved OTPs for this applicant before issuing a new one
    for stale in db.scalars(
        select(LawyerOnboarding).where(
            LawyerOnboarding.user_id == applicant.user_id,
            LawyerOnboarding.otp_hash.is_not(None),
        )
    ).all():
        stale.otp_hash = None
        if stale.otp_status == "pending_otp":
            stale.otp_status = "superseded"

    otp_plain = f"{secrets.randbelow(900000) + 100000}"
    rec = LawyerOnboarding(
        user_id=applicant.user_id,
        enrollment_no=normalized_enrollment,
        bar_council=payload.bar_council.strip(),
        specialization=payload.specialization.strip(),
        location=payload.location.strip(),
        senior_user_id=senior_user.user_id,
        senior_lawyer_id=senior_profile.enrollment_no,
        otp_hash=None,
        otp_expires_at=_utcnow() + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
        otp_attempts=0,
        otp_locked_until=None,
        otp_status="pending_otp",
        ai_verification_status="pending",
        approval_status="pending",
        linked_status="unlinked",
    )
    db.add(rec)
    db.flush()
    rec.otp_hash = hash_otp(otp_plain, onboarding_id=rec.onboarding_id)
    db.commit()

    loaded = _load_onboarding_or_404(db, rec.onboarding_id)
    channel = deliver_otp_to_senior(
        onboarding_id=loaded.onboarding_id,
        senior_email=senior_user.email,
        senior_name=senior_user.name,
        applicant_name=applicant.name,
        applicant_enrollment_no=normalized_enrollment,
        otp_plain=otp_plain,
        expires_minutes=settings.OTP_EXPIRE_MINUTES,
    )
    record_audit(
        db,
        user_id=applicant.user_id,
        action="ONBOARDING_REQUESTED",
        resource_id=loaded.onboarding_id,
        details=f"enrollment={normalized_enrollment}, senior={senior_profile.enrollment_no}, channel={channel}",
        request=request,
    )
    return loaded, otp_plain


async def upload_onboarding_document(
    db: Session,
    *,
    onboarding_id: int,
    applicant: User,
    file: UploadFile,
    request: Request | None = None,
) -> LawyerOnboarding:
    rec = _load_onboarding_or_404(db, onboarding_id)
    if rec.user_id != applicant.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the onboarding applicant can upload their document.",
        )

    settings = get_settings()
    content = await file.read()
    original_name, ext = validate_uploaded_file(
        filename=file.filename or "onboarding_doc.pdf",
        content=content,
        allowed_extensions=ALLOWED_ONBOARDING_EXTS,
        max_size_mb=settings.MAX_UPLOAD_SIZE_MB,
    )
    if rec.document_path:
        secure_delete_file(rec.document_path)

    dest = settings.verification_storage_path / f"onboarding_{rec.onboarding_id}_{uuid.uuid4().hex[:10]}{ext}"
    dest.write_bytes(encrypt_bytes(content))

    # AI / OCR verification check: never auto-verify solely based on byte length
    try:
        ocr = extract_text_from_document(original_name, content)
        extracted_lower = ocr.text.lower()
        enrollment_hit = rec.enrollment_no.lower() in extracted_lower
        keyword_hit = any(
            kw in extracted_lower for kw in ("bar council", "advocate", "enrollment", "sanad", "certificate")
        )
        if enrollment_hit or keyword_hit:
            rec.ai_verification_status = "ai_verified"
            rec.ai_verification_notes = (
                f"AI/OCR check ({ocr.ocr_engine}) matched professional credentials."
            )
        elif ocr.status == "ocr_completed":
            rec.ai_verification_status = "pending_manual_review"
            rec.ai_verification_notes = (
                "Document readable, but enrollment number / Bar Council terms were not detected; manual verification required."
            )
        else:
            rec.ai_verification_status = "pending_manual_review"
            rec.ai_verification_notes = (
                f"OCR could not extract verifiable credential text ({ocr.ocr_engine}); manual verification required."
            )
    except Exception:
        rec.ai_verification_status = "pending_manual_review"
        rec.ai_verification_notes = "Automatic document scan failed; manual verification required."

    rec.document_name = original_name
    rec.document_path = str(dest)
    db.commit()

    loaded = _load_onboarding_or_404(db, rec.onboarding_id)
    record_audit(
        db,
        user_id=applicant.user_id,
        action="ONBOARDING_DOC_UPLOADED",
        resource_id=loaded.onboarding_id,
        details=f"ai_status={loaded.ai_verification_status}",
        request=request,
    )
    return loaded


def _complete_onboarding_linking(
    db: Session,
    *,
    rec: LawyerOnboarding,
    verifier_user_id: int,
    notes: str,
) -> None:
    """Create/verify LawyerProfile and link junior into the Senior Lawyer's active Firm."""
    profile = db.scalar(select(LawyerProfile).where(LawyerProfile.user_id == rec.user_id))
    if profile is None:
        # Ensure unique enrollment_no doesn't collide with another user
        conflict = db.scalar(
            select(LawyerProfile).where(
                LawyerProfile.enrollment_no == rec.enrollment_no,
                LawyerProfile.user_id != rec.user_id,
            )
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Enrollment number is already linked to another lawyer profile.",
            )
        profile = LawyerProfile(
            user_id=rec.user_id,
            bar_council=rec.bar_council,
            enrollment_no=rec.enrollment_no,
            specialization=rec.specialization,
            jurisdiction=rec.bar_council,
            location=rec.location,
            experience_years=0,
            verification_doc_name=rec.document_name,
            verification_doc_path=rec.document_path,
            verification_status="verified",
            verification_notes=notes,
            verified_by=verifier_user_id,
            verification_date=date.today(),
        )
        db.add(profile)
    else:
        profile.verification_status = "verified"
        profile.verification_notes = notes
        profile.verified_by = verifier_user_id
        profile.verification_date = date.today()

    # Link into Senior Lawyer's active firm if one exists
    if rec.senior_user_id is not None:
        senior_firm = db.scalar(
            select(Firm)
            .where(Firm.owner_user_id == rec.senior_user_id, Firm.status == "active")
            .order_by(Firm.firm_id.asc())
        )
        if senior_firm is not None:
            existing_member = db.scalar(
                select(FirmMember).where(
                    FirmMember.firm_id == senior_firm.firm_id,
                    FirmMember.user_id == rec.user_id,
                )
            )
            if existing_member is None:
                default_perms = FirmPermissions(
                    can_create_cases=True,
                    can_manage_team=False,
                    can_approve_drafts=False,
                    can_view_all_cases=False,
                )
                db.add(
                    FirmMember(
                        firm_id=senior_firm.firm_id,
                        user_id=rec.user_id,
                        role_in_firm="junior_advocate",
                        permissions_json=default_perms.model_dump_json(),
                        status="active",
                    )
                )
            else:
                existing_member.status = "active"

    rec.approval_status = "approved"
    rec.linked_status = "linked"


def senior_verify_onboarding_otp(
    db: Session,
    *,
    onboarding_id: int,
    senior_user: User,
    payload: SeniorOTPVerifyRequest,
    request: Request | None = None,
) -> LawyerOnboarding:
    settings = get_settings()
    rec = _load_onboarding_or_404(db, onboarding_id)
    if rec.senior_user_id != senior_user.user_id and senior_user.role != Role.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the designated Senior Lawyer can verify this onboarding OTP.",
        )

    check_rate_limit(
        f"otp_verify:{onboarding_id}:{senior_user.user_id}",
        max_requests=max(settings.OTP_MAX_ATTEMPTS * 2, 10),
        window_seconds=3600,
        detail="Too many OTP verification requests. Please try again later.",
    )

    if rec.approval_status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Onboarding request is already {rec.approval_status}.",
        )

    now = _utcnow()
    if rec.otp_locked_until is not None:
        locked_until = rec.otp_locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if now < locked_until:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="OTP verification is temporarily locked due to too many failed attempts.",
            )

    if rec.otp_status != "pending_otp" or not rec.otp_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP has already been used or invalidated.",
        )

    if rec.otp_expires_at is not None:
        exp = rec.otp_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if now > exp:
            rec.otp_status = "expired"
            rec.otp_hash = None
            db.commit()
            record_audit(
                db,
                user_id=senior_user.user_id,
                action="ONBOARDING_OTP_EXPIRED",
                resource_id=rec.onboarding_id,
                details="otp_verification_expired",
                request=request,
            )
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP has expired.")

    if not verify_otp(payload.otp.strip(), rec.otp_hash, onboarding_id=rec.onboarding_id):
        rec.otp_attempts = (rec.otp_attempts or 0) + 1
        if rec.otp_attempts >= settings.OTP_MAX_ATTEMPTS:
            rec.otp_locked_until = now + timedelta(minutes=settings.OTP_LOCKOUT_MINUTES)
            rec.otp_status = "locked"
            rec.otp_hash = None
            db.commit()
            record_audit(
                db,
                user_id=senior_user.user_id,
                action="ONBOARDING_OTP_LOCKED",
                resource_id=rec.onboarding_id,
                details=f"attempts={rec.otp_attempts}",
                request=request,
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Maximum OTP attempts exceeded. Verification is temporarily locked.",
            )
        db.commit()
        record_audit(
            db,
            user_id=senior_user.user_id,
            action="ONBOARDING_OTP_FAILED",
            resource_id=rec.onboarding_id,
            details=f"attempt={rec.otp_attempts}/{settings.OTP_MAX_ATTEMPTS}",
            request=request,
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification OTP.")

    if payload.approve and not rec.document_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Applicant must upload a Bar Council verification document before OTP approval.",
        )

    # Single-use OTP invalidation
    rec.otp_status = "otp_verified"
    rec.otp_hash = None
    rec.verified_at = now
    if payload.approve:
        _complete_onboarding_linking(
            db,
            rec=rec,
            verifier_user_id=senior_user.user_id,
            notes=f"Verified via Senior Lawyer OTP ({rec.senior_lawyer_id}).",
        )
    else:
        rec.approval_status = "rejected"
        rec.linked_status = "unlinked"

    db.commit()
    loaded = _load_onboarding_or_404(db, rec.onboarding_id)
    record_audit(
        db,
        user_id=senior_user.user_id,
        action="ONBOARDING_OTP_VERIFIED",
        resource_id=loaded.onboarding_id,
        details=f"approval={loaded.approval_status}, linked={loaded.linked_status}",
        request=request,
    )
    return loaded


def resend_onboarding_otp(
    db: Session,
    *,
    onboarding_id: int,
    actor: User,
    request: Request | None = None,
) -> LawyerOnboarding:
    """Issue a new OTP for a pending onboarding request and invalidate the prior OTP."""
    settings = get_settings()
    rec = _load_onboarding_or_404(db, onboarding_id)
    if rec.user_id != actor.user_id and actor.role != Role.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the onboarding applicant or an admin can request an OTP resend.",
        )
    if rec.approval_status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Onboarding request is already {rec.approval_status}.",
        )
    if rec.senior_user is None or rec.senior_user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Designated Senior Lawyer account is not active.",
        )

    now = _utcnow()
    if rec.otp_locked_until is not None:
        locked_until = rec.otp_locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if now < locked_until:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="OTP verification is temporarily locked. Please wait before requesting a new code.",
            )

    check_rate_limit(
        f"otp_resend:{actor.user_id}",
        max_requests=settings.OTP_REQUEST_RATE_LIMIT_PER_HOUR,
        window_seconds=3600,
        detail="Too many OTP resend requests. Please wait before requesting another code.",
    )
    check_rate_limit(
        f"otp_request:{rec.user_id}",
        max_requests=settings.OTP_REQUEST_RATE_LIMIT_PER_HOUR,
        window_seconds=3600,
        detail="Too many onboarding OTP requests. Please wait before requesting another code.",
    )

    # Invalidate previous OTP immediately before generating replacement
    rec.otp_hash = None
    otp_plain = f"{secrets.randbelow(900000) + 100000}"
    rec.otp_hash = hash_otp(otp_plain, onboarding_id=rec.onboarding_id)
    rec.otp_expires_at = now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)
    rec.otp_attempts = 0
    rec.otp_locked_until = None
    rec.otp_status = "pending_otp"
    db.commit()

    loaded = _load_onboarding_or_404(db, rec.onboarding_id)
    channel = deliver_otp_to_senior(
        onboarding_id=loaded.onboarding_id,
        senior_email=rec.senior_user.email,
        senior_name=rec.senior_user.name,
        applicant_name=loaded.new_lawyer.name,
        applicant_enrollment_no=loaded.enrollment_no,
        otp_plain=otp_plain,
        expires_minutes=settings.OTP_EXPIRE_MINUTES,
    )
    record_audit(
        db,
        user_id=actor.user_id,
        action="ONBOARDING_OTP_RESENT",
        resource_id=loaded.onboarding_id,
        details=f"senior={loaded.senior_lawyer_id}, channel={channel}",
        request=request,
    )
    return loaded


def admin_decide_onboarding(
    db: Session,
    *,
    onboarding_id: int,
    admin_user: User,
    payload: AdminOnboardingDecisionRequest,
    request: Request | None = None,
) -> LawyerOnboarding:
    rec = _load_onboarding_or_404(db, onboarding_id)
    rec.otp_hash = None
    rec.verified_at = _utcnow()
    if payload.approval_status == "approved":
        if not rec.document_path:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot approve onboarding without an uploaded verification document.",
            )
        _complete_onboarding_linking(
            db,
            rec=rec,
            verifier_user_id=admin_user.user_id,
            notes=payload.notes or "Approved by Admin onboarding review.",
        )
    else:
        rec.approval_status = "rejected"
        rec.linked_status = "unlinked"

    db.commit()
    loaded = _load_onboarding_or_404(db, rec.onboarding_id)
    record_audit(
        db,
        user_id=admin_user.user_id,
        action="ADMIN_ONBOARDING_DECIDED",
        resource_id=loaded.onboarding_id,
        details=f"approval={loaded.approval_status}",
        request=request,
    )
    return loaded
