"""Business logic for Module 2: Lawyer Registration, Document Upload & Verification."""

from datetime import date
from pathlib import Path
import uuid

from fastapi import HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.encryption import encrypt_bytes, secure_delete_file
from app.core.upload_security import validate_uploaded_file
from app.db.models import LawyerProfile, User
from app.schemas.lawyer import (
    LawyerProfileResponse,
    LawyerProfileUpsertRequest,
    LawyerVerificationDecisionRequest,
    LawyerWithUserResponse,
)

ALLOWED_DOC_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}


def to_lawyer_response(profile: LawyerProfile) -> LawyerProfileResponse:
    return LawyerProfileResponse(
        lawyer_id=profile.lawyer_id,
        user_id=profile.user_id,
        bar_council=profile.bar_council,
        enrollment_no=profile.enrollment_no,
        specialization=profile.specialization,
        jurisdiction=profile.jurisdiction,
        location=profile.location,
        experience_years=profile.experience_years,
        languages=profile.languages,
        consultation_modes=profile.consultation_modes,
        bio=profile.bio,
        verification_doc_name=profile.verification_doc_name,
        has_verification_doc=bool(profile.verification_doc_path),
        verification_status=profile.verification_status,
        verification_notes=profile.verification_notes,
        verified_by=profile.verified_by,
        verification_date=profile.verification_date,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def to_lawyer_with_user_response(profile: LawyerProfile) -> LawyerWithUserResponse:
    base = to_lawyer_response(profile)
    return LawyerWithUserResponse(
        **base.model_dump(),
        user_name=profile.user.name,
        user_email=profile.user.email,
        user_phone=profile.user.phone,
        user_role=profile.user.role,
        user_status=profile.user.status,
    )


def upsert_lawyer_profile(
    db: Session,
    *,
    user: User,
    payload: LawyerProfileUpsertRequest,
    request: Request | None = None,
) -> LawyerProfile:
    normalized_enrollment = payload.enrollment_no.strip().upper()

    duplicate = db.scalar(
        select(LawyerProfile).where(
            LawyerProfile.enrollment_no == normalized_enrollment,
            LawyerProfile.user_id != user.user_id,
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This Bar Council enrollment number is already registered.",
        )

    profile = db.scalar(select(LawyerProfile).where(LawyerProfile.user_id == user.user_id))
    is_new = profile is None

    if profile is None:
        profile = LawyerProfile(
            user_id=user.user_id,
            bar_council=payload.bar_council.strip(),
            enrollment_no=normalized_enrollment,
            specialization=payload.specialization.strip(),
            jurisdiction=payload.jurisdiction.strip(),
            location=payload.location.strip(),
            experience_years=payload.experience_years,
            languages=payload.languages.strip(),
            consultation_modes=payload.consultation_modes.strip(),
            bio=payload.bio.strip() if payload.bio else None,
            verification_status="pending",
        )
        db.add(profile)
    else:
        credentials_changed = (
            profile.bar_council != payload.bar_council.strip()
            or profile.enrollment_no != normalized_enrollment
        )
        profile.bar_council = payload.bar_council.strip()
        profile.enrollment_no = normalized_enrollment
        profile.specialization = payload.specialization.strip()
        profile.jurisdiction = payload.jurisdiction.strip()
        profile.location = payload.location.strip()
        profile.experience_years = payload.experience_years
        profile.languages = payload.languages.strip()
        profile.consultation_modes = payload.consultation_modes.strip()
        profile.bio = payload.bio.strip() if payload.bio else None
        if credentials_changed and profile.verification_status == "verified":
            # Prevent credential spoofing after verification
            profile.verification_status = "pending"
            profile.verified_by = None
            profile.verification_date = None

    db.commit()
    db.refresh(profile)

    record_audit(
        db,
        user_id=user.user_id,
        action="LAWYER_PROFILE_CREATED" if is_new else "LAWYER_PROFILE_UPDATED",
        resource_id=profile.lawyer_id,
        details=f"enrollment_no={profile.enrollment_no}, status={profile.verification_status}",
        request=request,
    )
    return profile


async def save_verification_document(
    db: Session,
    *,
    user: User,
    file: UploadFile,
    request: Request | None = None,
) -> LawyerProfile:
    profile = db.scalar(select(LawyerProfile).where(LawyerProfile.user_id == user.user_id))
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Please complete your lawyer profile details before uploading a verification document.",
        )

    settings = get_settings()
    content = await file.read()
    original_name, ext = validate_uploaded_file(
        filename=file.filename or "document",
        content=content,
        allowed_extensions=ALLOWED_DOC_EXTENSIONS,
        max_size_mb=settings.MAX_UPLOAD_SIZE_MB,
    )

    # Securely remove old file if re-uploading
    if profile.verification_doc_path:
        secure_delete_file(profile.verification_doc_path)

    stored_filename = f"lawyer_{profile.lawyer_id}_{uuid.uuid4().hex[:12]}{ext}"
    dest_path = settings.verification_storage_path / stored_filename
    dest_path.write_bytes(encrypt_bytes(content))

    profile.verification_doc_name = original_name
    profile.verification_doc_path = str(dest_path)
    if profile.verification_status in {"pending", "rejected"}:
        profile.verification_status = "under_review"

    db.commit()
    db.refresh(profile)

    record_audit(
        db,
        user_id=user.user_id,
        action="LAWYER_DOC_UPLOADED",
        resource_id=profile.lawyer_id,
        details=f"file={original_name}, status={profile.verification_status}",
        request=request,
    )
    return profile


def list_verified_lawyers(
    db: Session,
    *,
    specialization: str | None = None,
    location: str | None = None,
    jurisdiction: str | None = None,
    q: str | None = None,
) -> list[LawyerWithUserResponse]:
    stmt = (
        select(LawyerProfile)
        .options(joinedload(LawyerProfile.user))
        .join(User, LawyerProfile.user_id == User.user_id)
        .where(
            LawyerProfile.verification_status == "verified",
            User.status == "active",
        )
        .order_by(LawyerProfile.experience_years.desc(), LawyerProfile.lawyer_id.desc())
    )

    if specialization:
        stmt = stmt.where(LawyerProfile.specialization.ilike(f"%{specialization.strip()}%"))
    if location:
        stmt = stmt.where(LawyerProfile.location.ilike(f"%{location.strip()}%"))
    if jurisdiction:
        stmt = stmt.where(LawyerProfile.jurisdiction.ilike(f"%{jurisdiction.strip()}%"))
    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(
            User.name.ilike(term)
            | LawyerProfile.specialization.ilike(term)
            | LawyerProfile.location.ilike(term)
            | LawyerProfile.bar_council.ilike(term)
        )

    profiles = db.scalars(stmt).all()
    return [to_lawyer_with_user_response(p) for p in profiles]


def admin_decide_lawyer_verification(
    db: Session,
    *,
    admin_user: User,
    lawyer_id: int,
    payload: LawyerVerificationDecisionRequest,
    request: Request | None = None,
) -> LawyerProfile:
    profile = db.scalar(
        select(LawyerProfile)
        .options(joinedload(LawyerProfile.user))
        .where(LawyerProfile.lawyer_id == lawyer_id)
    )
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lawyer profile not found.")

    if payload.verification_status == "verified" and not profile.verification_doc_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot verify a lawyer without an uploaded verification document.",
        )

    profile.verification_status = payload.verification_status
    profile.verification_notes = payload.verification_notes
    if payload.verification_status == "verified":
        profile.verified_by = admin_user.user_id
        profile.verification_date = date.today()
    elif payload.verification_status == "rejected":
        profile.verified_by = admin_user.user_id
        profile.verification_date = None

    db.commit()
    db.refresh(profile)

    record_audit(
        db,
        user_id=admin_user.user_id,
        action="LAWYER_VERIFICATION_UPDATED",
        resource_id=profile.lawyer_id,
        details=f"status={profile.verification_status}, notes={payload.verification_notes or ''}",
        request=request,
    )
    return profile
