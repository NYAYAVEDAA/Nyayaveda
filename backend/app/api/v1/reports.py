"""API routes for Module 14: Case Preparation Reporting & DOCX/PDF Export."""

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.permissions import Role, require_roles
from app.db.models import User
from app.db.session import get_db
from app.schemas.rag_draft_report import CaseReportResponse, CaseReportReviewRequest
from app.services.report_service import (
    export_report_bytes,
    generate_case_report,
    list_case_reports,
    review_case_report,
    to_report_response,
)

router = APIRouter(prefix="/reports", tags=["Module 14: Case Preparation & Reporting"])


@router.post("/cases/{case_id}/generate", response_model=CaseReportResponse, status_code=status.HTTP_201_CREATED)
def create_case_report(
    case_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    report = generate_case_report(db, case_id=case_id, user=current_user, request=request)
    return to_report_response(report)


@router.get("/cases/{case_id}", response_model=list[CaseReportResponse])
def get_case_reports(
    case_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return [to_report_response(r) for r in list_case_reports(db, case_id=case_id, user=current_user)]


@router.post("/{report_id}/review", response_model=CaseReportResponse)
def review_report(
    report_id: int,
    payload: CaseReportReviewRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    report = review_case_report(
        db, report_id=report_id, reviewer=current_user, payload=payload, request=request
    )
    return to_report_response(report)


@router.get("/{report_id}/export")
def export_report(
    report_id: int,
    request: Request,
    format: str = Query(default="pdf", pattern="^(pdf|docx)$"),
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    content, media_type, filename = export_report_bytes(
        db, report_id=report_id, user=current_user, export_format=format, request=request
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
