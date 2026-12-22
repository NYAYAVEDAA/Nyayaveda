"""API routes for Module 2: Lawyer Registration & Professional Verification."""

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import Role, require_roles
from app.db.models import LawyerProfile, User
from app.db.session import get_db
from app.schemas.lawyer import (
    LawyerProfileResponse,
    LawyerProfileUpsertRequest,
    LawyerWithUserResponse,
)
from app.services.lawyer_service import (
    list_verified_lawyers,
    save_verification_document,
    to_lawyer_response,
    upsert_lawyer_profile,
)

router = APIRouter(prefix="/lawyers", tags=["Module 2: Lawyer Registration & Verification"])


@router.get("/profile/me", response_model=LawyerProfileResponse)
def get_my_lawyer_profile(
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR)),
    db: Session = Depends(get_db),
):
    profile = db.scalar(select(LawyerProfile).where(LawyerProfile.user_id == current_user.user_id))
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lawyer profile has not been created yet.",
        )
    return to_lawyer_response(profile)


@router.put("/profile", response_model=LawyerProfileResponse)
def create_or_update_lawyer_profile(
    payload: LawyerProfileUpsertRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR)),
    db: Session = Depends(get_db),
):
    profile = upsert_lawyer_profile(db, user=current_user, payload=payload, request=request)
    return to_lawyer_response(profile)


@router.post("/profile/document", response_model=LawyerProfileResponse)
async def upload_verification_document(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR)),
    db: Session = Depends(get_db),
):
    profile = await save_verification_document(db, user=current_user, file=file, request=request)
    return to_lawyer_response(profile)


@router.get("/verified", response_model=list[LawyerWithUserResponse])
def get_verified_lawyers(
    specialization: str | None = Query(default=None),
    location: str | None = Query(default=None),
    jurisdiction: str | None = Query(default=None),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """Public directory returning only Admin-verified, active lawyers."""
    return list_verified_lawyers(
        db,
        specialization=specialization,
        location=location,
        jurisdiction=jurisdiction,
        q=q,
    )
