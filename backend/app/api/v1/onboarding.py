"""API routes for Module 16: New Lawyer Onboarding & Senior OTP Verification."""

from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.permissions import Role, require_roles
from app.db.models import LawyerOnboarding, User
from app.db.session import get_db
from app.schemas.onboarding_multilingual import (
    OnboardingCreateRequest,
    OnboardingResponse,
    SeniorOTPVerifyRequest,
)
from app.services.onboarding_service import (
    create_onboarding_request,
    resend_onboarding_otp,
    senior_verify_onboarding_otp,
    to_onboarding_response,
    upload_onboarding_document,
)
from app.services.otp_delivery import get_last_dispatched_otp_for_test

router = APIRouter(prefix="/onboarding", tags=["Module 16: New Lawyer Onboarding & Verification"])


@router.post("/request", response_model=OnboardingResponse, status_code=status.HTTP_201_CREATED)
def submit_onboarding(
    payload: OnboardingCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.JUNIOR, Role.ADVOCATE)),
    db: Session = Depends(get_db),
):
    rec, _otp_plain = create_onboarding_request(
        db, applicant=current_user, payload=payload, request=request
    )
    # OTP is delivered exclusively to the registered Senior Lawyer's verification channel; never return to applicant.
    return to_onboarding_response(rec, dev_otp_preview=None)


@router.post("/{onboarding_id}/document", response_model=OnboardingResponse)
async def upload_onboarding_doc(
    onboarding_id: int,
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(Role.JUNIOR, Role.ADVOCATE)),
    db: Session = Depends(get_db),
):
    rec = await upload_onboarding_document(
        db, onboarding_id=onboarding_id, applicant=current_user, file=file, request=request
    )
    return to_onboarding_response(rec)


@router.get("/my", response_model=list[OnboardingResponse])
def get_my_onboarding_requests(
    current_user: User = Depends(require_roles(Role.JUNIOR, Role.ADVOCATE)),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(LawyerOnboarding)
        .options(
            joinedload(LawyerOnboarding.new_lawyer),
            joinedload(LawyerOnboarding.senior_user),
        )
        .where(LawyerOnboarding.user_id == current_user.user_id)
        .order_by(LawyerOnboarding.onboarding_id.desc())
    ).all()
    return [to_onboarding_response(r) for r in rows]


@router.get("/senior/requests", response_model=list[OnboardingResponse])
def get_senior_onboarding_requests(
    current_user: User = Depends(require_roles(Role.SENIOR, Role.ADVOCATE, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    allow_preview = settings.ENVIRONMENT == "development" and settings.ALLOW_DEV_OTP_PREVIEW
    rows = db.scalars(
        select(LawyerOnboarding)
        .options(
            joinedload(LawyerOnboarding.new_lawyer),
            joinedload(LawyerOnboarding.senior_user),
        )
        .where(LawyerOnboarding.senior_user_id == current_user.user_id)
        .order_by(LawyerOnboarding.onboarding_id.desc())
    ).all()
    return [
        to_onboarding_response(
            r,
            dev_otp_preview=(
                get_last_dispatched_otp_for_test(
                    onboarding_id=r.onboarding_id, senior_email=current_user.email
                )
                if allow_preview and r.otp_status == "pending_otp"
                else None
            ),
        )
        for r in rows
    ]


@router.post("/{onboarding_id}/resend-otp", response_model=OnboardingResponse)
def resend_onboarding_otp_endpoint(
    onboarding_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.JUNIOR, Role.ADVOCATE, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    rec = resend_onboarding_otp(
        db,
        onboarding_id=onboarding_id,
        actor=current_user,
        request=request,
    )
    return to_onboarding_response(rec, dev_otp_preview=None)


@router.post("/{onboarding_id}/senior-verify-otp", response_model=OnboardingResponse)
def verify_onboarding_otp(
    onboarding_id: int,
    payload: SeniorOTPVerifyRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.SENIOR, Role.ADVOCATE, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    rec = senior_verify_onboarding_otp(
        db,
        onboarding_id=onboarding_id,
        senior_user=current_user,
        payload=payload,
        request=request,
    )
    return to_onboarding_response(rec)
