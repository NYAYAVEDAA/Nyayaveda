"""API routes for Module 10: Evidence Register CRUD."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.permissions import Role, require_roles
from app.db.models import User
from app.db.session import get_db
from app.schemas.intelligence import (
    EvidenceItemCreateRequest,
    EvidenceItemResponse,
    EvidenceItemUpdateRequest,
)
from app.services.evidence_service import (
    create_evidence_item,
    list_case_evidence,
    to_evidence_response,
    update_evidence_item,
)

router = APIRouter(prefix="/evidence", tags=["Module 10: Evidence Mapping & Register"])


@router.post("/case/{case_id}", response_model=EvidenceItemResponse, status_code=status.HTTP_201_CREATED)
def add_evidence_item(
    case_id: int,
    payload: EvidenceItemCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    item = create_evidence_item(db, case_id=case_id, user=current_user, payload=payload, request=request)
    return to_evidence_response(item)


@router.get("/case/{case_id}", response_model=list[EvidenceItemResponse])
def get_case_evidence(
    case_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    items = list_case_evidence(db, case_id=case_id, user=current_user)
    return [to_evidence_response(i) for i in items]


@router.patch("/{evidence_id}", response_model=EvidenceItemResponse)
def patch_evidence_item(
    evidence_id: int,
    payload: EvidenceItemUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    item = update_evidence_item(db, evidence_id=evidence_id, user=current_user, payload=payload, request=request)
    return to_evidence_response(item)
