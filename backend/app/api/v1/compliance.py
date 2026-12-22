"""API routes for Phase 10: DPDP Privacy Compliance, Consents, DSR, Breach Register, Key Rotation & Monitoring."""

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import Role, get_current_user, require_roles
from app.db.models import DataBreachIncident, DataSubjectRequest, User
from app.db.session import get_db
from app.schemas.compliance import (
    BreachCreateRequest,
    BreachResponse,
    ConsentCreateRequest,
    ConsentResponse,
    DSRCreateRequest,
    DSRProcessRequest,
    DSRResponse,
    PrivacyNoticeResponse,
)
from app.services.compliance_service import (
    export_personal_data_bundle,
    get_privacy_notice,
    get_security_monitoring_summary,
    list_user_consents,
    log_breach_incident,
    process_dsr,
    record_consent,
    rotate_encrypted_records,
    run_retention_cleanup,
    submit_dsr,
)

router = APIRouter(prefix="/compliance", tags=["Phase 10: Security, Compliance & DPDP Privacy"])


@router.get("/privacy-notice", response_model=PrivacyNoticeResponse)
def privacy_notice():
    """Public DPDP Act 2023, IT Act & Bar Council confidentiality disclosure."""
    return get_privacy_notice()


@router.post("/consent", response_model=ConsentResponse, status_code=status.HTTP_201_CREATED)
def grant_or_revoke_consent(
    payload: ConsentCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return record_consent(db, user=current_user, payload=payload, request=request)


@router.get("/consents", response_model=list[ConsentResponse])
def my_consents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_user_consents(db, user_id=current_user.user_id)


@router.post("/dsr", response_model=DSRResponse, status_code=status.HTTP_201_CREATED)
def create_dsr(
    payload: DSRCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return submit_dsr(db, user=current_user, payload=payload, request=request)


@router.get("/dsr", response_model=list[DSRResponse])
def list_dsr(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(DataSubjectRequest).order_by(DataSubjectRequest.request_id.desc())
    if current_user.role != Role.ADMIN.value:
        stmt = stmt.where(DataSubjectRequest.user_id == current_user.user_id)
    return list(db.scalars(stmt).all())


@router.patch("/dsr/{request_id}", response_model=DSRResponse)
def admin_process_dsr(
    request_id: int,
    payload: DSRProcessRequest,
    request: Request,
    admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return process_dsr(db, request_id=request_id, admin_user=admin_user, payload=payload, request=request)


@router.get("/my-data-export")
def my_personal_data_export(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return export_personal_data_bundle(db, user=current_user, request=request)


@router.post("/breaches", response_model=BreachResponse, status_code=status.HTTP_201_CREATED)
def report_breach(
    payload: BreachCreateRequest,
    request: Request,
    admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return log_breach_incident(db, admin_user=admin_user, payload=payload, request=request)


@router.get("/breaches", response_model=list[BreachResponse])
def list_breaches(
    _admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return list(db.scalars(select(DataBreachIncident).order_by(DataBreachIncident.incident_id.desc())).all())


@router.post("/encryption/rotate")
def rotate_encryption_keys(
    request: Request,
    admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return rotate_encrypted_records(db, admin_user=admin_user, request=request)


@router.post("/retention/run")
def execute_retention(
    dry_run: bool = Query(default=True),
    request: Request = None,
    admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return run_retention_cleanup(db, admin_user=admin_user, dry_run=dry_run, request=request)


@router.get("/security-events")
def security_monitoring_overview(
    _admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return get_security_monitoring_summary(db)
