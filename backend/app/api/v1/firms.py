"""API routes for Module 5: Firm & Team Management."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.permissions import Role, require_roles
from app.db.models import User
from app.db.session import get_db
from app.schemas.firm import (
    FirmCreateRequest,
    FirmMemberAddRequest,
    FirmMemberUpdateRequest,
    FirmResponse,
    FirmUpdateRequest,
)
from app.services.firm_service import (
    add_firm_member,
    create_firm,
    list_my_firms,
    remove_firm_member,
    revoke_firm_invitation,
    to_firm_response,
    update_firm,
    update_firm_member,
)

router = APIRouter(prefix="/firms", tags=["Module 5: Firm & Team Management"])


@router.post("", response_model=FirmResponse, status_code=status.HTTP_201_CREATED)
def create_law_firm(
    payload: FirmCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.SENIOR, Role.ADVOCATE, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    firm = create_firm(db, owner=current_user, payload=payload, request=request)
    return to_firm_response(firm)


@router.get("/my", response_model=list[FirmResponse])
def get_my_firms(
    current_user: User = Depends(require_roles(Role.SENIOR, Role.ADVOCATE, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    firms = list_my_firms(db, user=current_user)
    return [to_firm_response(f) for f in firms]


@router.patch("/{firm_id}", response_model=FirmResponse)
def patch_firm(
    firm_id: int,
    payload: FirmUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.SENIOR, Role.ADVOCATE, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    firm = update_firm(db, actor=current_user, firm_id=firm_id, payload=payload, request=request)
    return to_firm_response(firm)


@router.post("/{firm_id}/members", response_model=FirmResponse, status_code=status.HTTP_201_CREATED)
def add_member_to_firm(
    firm_id: int,
    payload: FirmMemberAddRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.SENIOR, Role.ADVOCATE, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    firm = add_firm_member(db, actor=current_user, firm_id=firm_id, payload=payload, request=request)
    return to_firm_response(firm)


@router.patch("/{firm_id}/members/{team_id}", response_model=FirmResponse)
def patch_firm_member(
    firm_id: int,
    team_id: int,
    payload: FirmMemberUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.SENIOR, Role.ADVOCATE, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    firm = update_firm_member(
        db,
        actor=current_user,
        firm_id=firm_id,
        team_id=team_id,
        payload=payload,
        request=request,
    )
    return to_firm_response(firm)


@router.delete("/{firm_id}/members/{team_id}", response_model=FirmResponse)
def delete_firm_member(
    firm_id: int,
    team_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.SENIOR, Role.ADVOCATE, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    firm = remove_firm_member(
        db,
        actor=current_user,
        firm_id=firm_id,
        team_id=team_id,
        request=request,
    )
    return to_firm_response(firm)


@router.delete("/{firm_id}/invitations/{invitation_id}", response_model=FirmResponse)
def delete_firm_invitation(
    firm_id: int,
    invitation_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.SENIOR, Role.ADVOCATE, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    firm = revoke_firm_invitation(
        db,
        actor=current_user,
        firm_id=firm_id,
        invitation_id=invitation_id,
        request=request,
    )
    return to_firm_response(firm)
