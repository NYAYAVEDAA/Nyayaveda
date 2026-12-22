"""API routes for Module 6: Case Management."""

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.permissions import Role, require_roles
from app.db.models import User
from app.db.session import get_db
from app.schemas.case import (
    CaseCreateRequest,
    CaseMemberAddRequest,
    CaseMemberUpdateRequest,
    CaseResponse,
    CaseUpdateRequest,
)
from app.services.case_service import (
    assert_case_access,
    assign_case_member,
    create_case,
    list_accessible_cases,
    load_case_or_404,
    to_case_response,
    update_case,
    update_case_member,
)

router = APIRouter(prefix="/cases", tags=["Module 6: Case Management"])


@router.post("", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
def create_new_case(
    payload: CaseCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    case = create_case(db, owner=current_user, payload=payload, request=request)
    return to_case_response(case)


@router.get("", response_model=list[CaseResponse])
def list_my_cases(
    status_filter: str | None = Query(default=None, alias="status"),
    firm_id: int | None = Query(default=None),
    limit: int | None = Query(default=None, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    cases = list_accessible_cases(db, user=current_user, status_filter=status_filter, firm_id=firm_id)
    sliced = cases[offset : offset + limit] if limit is not None else cases[offset:]
    return [to_case_response(c) for c in sliced]


@router.get("/{case_id}", response_model=CaseResponse)
def get_case_detail(
    case_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    case = assert_case_access(db, load_case_or_404(db, case_id), current_user)
    return to_case_response(case)


@router.patch("/{case_id}", response_model=CaseResponse)
def patch_case(
    case_id: int,
    payload: CaseUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    case = update_case(db, actor=current_user, case_id=case_id, payload=payload, request=request)
    return to_case_response(case)


@router.post("/{case_id}/members", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
def add_member_to_case(
    case_id: int,
    payload: CaseMemberAddRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    case = assign_case_member(db, actor=current_user, case_id=case_id, payload=payload, request=request)
    return to_case_response(case)


@router.patch("/{case_id}/members/{case_member_id}", response_model=CaseResponse)
def patch_case_member(
    case_id: int,
    case_member_id: int,
    payload: CaseMemberUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    case = update_case_member(
        db,
        actor=current_user,
        case_id=case_id,
        case_member_id=case_member_id,
        payload=payload,
        request=request,
    )
    return to_case_response(case)
