"""Business logic for Module 5: Firm & Team Management."""

import json
import logging

from fastapi import HTTPException, Request, status
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.permissions import LAWYER_ROLES, Role
from app.core.url_security import validate_external_url
from app.db.models import Case, CaseMember, Firm, FirmInvitation, FirmMember, User
from app.schemas.firm import (
    FirmCreateRequest,
    FirmInvitationResponse,
    FirmMemberAddRequest,
    FirmMemberResponse,
    FirmMemberUpdateRequest,
    FirmPermissions,
    FirmResponse,
    FirmUpdateRequest,
)

logger = logging.getLogger(__name__)


def _parse_permissions(raw: str) -> FirmPermissions:
    try:
        return FirmPermissions(**json.loads(raw))
    except Exception:
        return FirmPermissions()


def _to_member_response(member: FirmMember) -> FirmMemberResponse:
    return FirmMemberResponse(
        team_id=member.team_id,
        firm_id=member.firm_id,
        user_id=member.user_id,
        user_name=member.user.name,
        user_email=member.user.email,
        user_role=member.user.role,
        role_in_firm=member.role_in_firm,
        permissions=_parse_permissions(member.permissions_json),
        status=member.status,
        assigned_at=member.assigned_at,
    )


def _to_invitation_response(inv: FirmInvitation) -> FirmInvitationResponse:
    return FirmInvitationResponse(
        invitation_id=inv.invitation_id,
        firm_id=inv.firm_id,
        email=inv.email,
        role_in_firm=inv.role_in_firm,
        permissions=_parse_permissions(inv.permissions_json),
        status=inv.status,
        created_at=inv.created_at,
    )


def _send_firm_invite_email(*, to_email: str, firm_name: str, inviter_name: str, role_in_firm: str) -> None:
    """Best-effort invitation email via Brevo for unregistered lawyers."""
    settings = get_settings()
    if settings.ENVIRONMENT == "test" or settings.OTP_DELIVERY_CHANNEL != "brevo" or not settings.BREVO_API_KEY:
        return
    try:
        safe_url = validate_external_url(settings.BREVO_API_URL)
        httpx.post(
            safe_url,
            headers={
                "api-key": settings.BREVO_API_KEY,
                "accept": "application/json",
                "content-type": "application/json",
            },
            json={
                "sender": {"name": settings.BREVO_SENDER_NAME, "email": settings.BREVO_SENDER_EMAIL},
                "to": [{"email": to_email}],
                "subject": f"Invitation to join {firm_name} on NYAYAVEDA",
                "textContent": (
                    f"Hello,\n\n"
                    f"{inviter_name} has invited you to join the law firm workspace '{firm_name}' "
                    f"as {role_in_firm.replace('_', ' ')} on NYAYAVEDA.\n\n"
                    f"Register using this exact email address ({to_email}) with a Junior Advocate, Advocate, or Senior Lawyer role "
                    f"to automatically join the firm team.\n"
                ),
            },
            timeout=6.0,
        )
    except Exception:
        logger.warning("Best-effort firm invite email delivery failed for firm=%s", firm_name)


def to_firm_response(firm: Firm) -> FirmResponse:
    active_members = [m for m in firm.members if m.status == "active"]
    active_members.sort(key=lambda m: m.team_id)
    pending_invites = [i for i in (firm.invitations or []) if i.status == "pending"]
    pending_invites.sort(key=lambda i: i.invitation_id)
    return FirmResponse(
        firm_id=firm.firm_id,
        name=firm.name,
        owner_user_id=firm.owner_user_id,
        owner_name=firm.owner.name,
        description=firm.description,
        city=firm.city,
        practice_areas=firm.practice_areas,
        status=firm.status,
        created_at=firm.created_at,
        updated_at=firm.updated_at,
        members=[_to_member_response(m) for m in active_members],
        invitations=[_to_invitation_response(i) for i in pending_invites],
    )


def _load_firm_or_404(db: Session, firm_id: int) -> Firm:
    firm = db.scalar(
        select(Firm)
        .options(
            joinedload(Firm.owner),
            joinedload(Firm.members).joinedload(FirmMember.user),
            joinedload(Firm.invitations),
        )
        .where(Firm.firm_id == firm_id)
    )
    if firm is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Law firm not found.")
    return firm


def _assert_can_manage_team(firm: Firm, actor: User) -> None:
    if actor.role == Role.ADMIN.value or firm.owner_user_id == actor.user_id:
        return
    membership = next(
        (m for m in firm.members if m.user_id == actor.user_id and m.status == "active"),
        None,
    )
    if membership is not None and _parse_permissions(membership.permissions_json).can_manage_team:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to manage this firm's team.",
    )


def create_firm(
    db: Session,
    *,
    owner: User,
    payload: FirmCreateRequest,
    request: Request | None = None,
) -> Firm:
    firm = Firm(
        name=payload.name.strip(),
        owner_user_id=owner.user_id,
        description=payload.description.strip() if payload.description else None,
        city=payload.city.strip() if payload.city else None,
        practice_areas=payload.practice_areas.strip() if payload.practice_areas else None,
        status="active",
    )
    db.add(firm)
    db.flush()

    owner_perms = FirmPermissions(
        can_create_cases=True,
        can_manage_team=True,
        can_approve_drafts=True,
        can_view_all_cases=True,
    )
    db.add(
        FirmMember(
            firm_id=firm.firm_id,
            user_id=owner.user_id,
            role_in_firm="senior_partner",
            permissions_json=owner_perms.model_dump_json(),
            status="active",
        )
    )
    db.commit()

    record_audit(
        db,
        user_id=owner.user_id,
        action="FIRM_CREATED",
        resource_id=firm.firm_id,
        details=f"name={firm.name}",
        request=request,
    )
    return _load_firm_or_404(db, firm.firm_id)


def list_my_firms(db: Session, *, user: User) -> list[Firm]:
    stmt = (
        select(Firm)
        .options(
            joinedload(Firm.owner),
            joinedload(Firm.members).joinedload(FirmMember.user),
            joinedload(Firm.invitations),
        )
        .distinct()
    )
    if user.role != Role.ADMIN.value:
        stmt = stmt.outerjoin(FirmMember, Firm.firm_id == FirmMember.firm_id).where(
            (Firm.owner_user_id == user.user_id)
            | ((FirmMember.user_id == user.user_id) & (FirmMember.status == "active"))
        )
    stmt = stmt.order_by(Firm.created_at.desc())
    return list(db.scalars(stmt).unique().all())


def update_firm(
    db: Session,
    *,
    actor: User,
    firm_id: int,
    payload: FirmUpdateRequest,
    request: Request | None = None,
) -> Firm:
    firm = _load_firm_or_404(db, firm_id)
    if actor.role != Role.ADMIN.value and firm.owner_user_id != actor.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the firm owner or an Admin can update firm settings.",
        )

    if payload.name is not None:
        firm.name = payload.name.strip()
    if payload.description is not None:
        firm.description = payload.description.strip() or None
    if payload.city is not None:
        firm.city = payload.city.strip() or None
    if payload.practice_areas is not None:
        firm.practice_areas = payload.practice_areas.strip() or None
    if payload.status is not None:
        firm.status = payload.status

    db.commit()

    record_audit(
        db,
        user_id=actor.user_id,
        action="FIRM_UPDATED",
        resource_id=firm.firm_id,
        details=f"status={firm.status}",
        request=request,
    )
    return _load_firm_or_404(db, firm.firm_id)


def add_firm_member(
    db: Session,
    *,
    actor: User,
    firm_id: int,
    payload: FirmMemberAddRequest,
    request: Request | None = None,
) -> Firm:
    firm = _load_firm_or_404(db, firm_id)
    _assert_can_manage_team(firm, actor)
    if firm.status != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot add members to an inactive firm.",
        )

    clean_email = payload.email.strip().lower()
    target_user = db.scalar(select(User).where(User.email == clean_email))
    if target_user is None:
        existing_inv = db.scalar(
            select(FirmInvitation).where(
                FirmInvitation.firm_id == firm.firm_id,
                FirmInvitation.email == clean_email,
            )
        )
        if existing_inv is not None:
            if existing_inv.status == "pending":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An invitation is already pending for this email address.",
                )
            existing_inv.status = "pending"
            existing_inv.role_in_firm = payload.role_in_firm
            existing_inv.permissions_json = payload.permissions.model_dump_json()
            existing_inv.invited_by = actor.user_id
            existing_inv.accepted_at = None
        else:
            db.add(
                FirmInvitation(
                    firm_id=firm.firm_id,
                    email=clean_email,
                    role_in_firm=payload.role_in_firm,
                    permissions_json=payload.permissions.model_dump_json(),
                    invited_by=actor.user_id,
                    status="pending",
                )
            )
        db.commit()
        _send_firm_invite_email(
            to_email=clean_email,
            firm_name=firm.name,
            inviter_name=actor.name,
            role_in_firm=payload.role_in_firm,
        )
        record_audit(
            db,
            user_id=actor.user_id,
            action="FIRM_INVITATION_CREATED",
            resource_id=f"firm:{firm.firm_id}/email:{clean_email}",
            details=f"role_in_firm={payload.role_in_firm}",
            request=request,
        )
        return _load_firm_or_404(db, firm.firm_id)
    if target_user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Target user account is not active.",
        )
    if target_user.role not in LAWYER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only Advocate, Senior Lawyer, or Junior Lawyer accounts can join a law firm team.",
        )

    existing = db.scalar(
        select(FirmMember).where(
            FirmMember.firm_id == firm.firm_id,
            FirmMember.user_id == target_user.user_id,
        )
    )
    if existing is not None:
        if existing.status == "active":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This lawyer is already an active member of the firm.",
            )
        existing.status = "active"
        existing.role_in_firm = payload.role_in_firm
        existing.permissions_json = payload.permissions.model_dump_json()
    else:
        db.add(
            FirmMember(
                firm_id=firm.firm_id,
                user_id=target_user.user_id,
                role_in_firm=payload.role_in_firm,
                permissions_json=payload.permissions.model_dump_json(),
                status="active",
            )
        )

    db.commit()

    record_audit(
        db,
        user_id=actor.user_id,
        action="FIRM_MEMBER_ADDED",
        resource_id=f"firm:{firm.firm_id}/user:{target_user.user_id}",
        details=f"role_in_firm={payload.role_in_firm}",
        request=request,
    )
    return _load_firm_or_404(db, firm.firm_id)


def update_firm_member(
    db: Session,
    *,
    actor: User,
    firm_id: int,
    team_id: int,
    payload: FirmMemberUpdateRequest,
    request: Request | None = None,
) -> Firm:
    firm = _load_firm_or_404(db, firm_id)
    _assert_can_manage_team(firm, actor)

    member = next((m for m in firm.members if m.team_id == team_id and m.status == "active"), None)
    if member is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Firm member not found.")
    if member.user_id == firm.owner_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The firm owner's role and permissions cannot be downgraded.",
        )

    if payload.role_in_firm is not None:
        member.role_in_firm = payload.role_in_firm
    if payload.permissions is not None:
        member.permissions_json = payload.permissions.model_dump_json()

    db.commit()

    record_audit(
        db,
        user_id=actor.user_id,
        action="FIRM_MEMBER_UPDATED",
        resource_id=f"firm:{firm.firm_id}/team:{team_id}",
        details=f"role_in_firm={member.role_in_firm}",
        request=request,
    )
    return _load_firm_or_404(db, firm.firm_id)


def remove_firm_member(
    db: Session,
    *,
    actor: User,
    firm_id: int,
    team_id: int,
    request: Request | None = None,
) -> Firm:
    firm = _load_firm_or_404(db, firm_id)
    _assert_can_manage_team(firm, actor)

    member = next((m for m in firm.members if m.team_id == team_id and m.status == "active"), None)
    if member is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Firm member not found.")
    if member.user_id == firm.owner_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The firm owner cannot be removed from their own firm.",
        )

    member.status = "removed"
    # Rejoining the chamber must not resurrect grants from a previous membership.
    from sqlalchemy import delete
    from app.db.models.knowledge import Grant, Reference
    owned = select(Reference.id).where(Reference.owner == member.user_id)
    db.execute(delete(Grant).where(Grant.firm == firm_id,
               (Grant.reader == member.user_id) | Grant.ref.in_(owned)))
    # Immediately revoke active case assignments belonging to this firm for the removed member
    firm_case_ids = list(db.scalars(select(Case.case_id).where(Case.firm_id == firm.firm_id)).all())
    if firm_case_ids:
        for cm in db.scalars(
            select(CaseMember).where(
                CaseMember.case_id.in_(firm_case_ids),
                CaseMember.user_id == member.user_id,
                CaseMember.access_status != "revoked",
            )
        ).all():
            cm.access_status = "revoked"
    db.commit()

    record_audit(
        db,
        user_id=actor.user_id,
        action="FIRM_MEMBER_REMOVED",
        resource_id=f"firm:{firm.firm_id}/user:{member.user_id}",
        details="Member removed from firm",
        request=request,
    )
    return _load_firm_or_404(db, firm.firm_id)


def revoke_firm_invitation(
    db: Session,
    *,
    actor: User,
    firm_id: int,
    invitation_id: int,
    request: Request | None = None,
) -> Firm:
    firm = _load_firm_or_404(db, firm_id)
    _assert_can_manage_team(firm, actor)

    inv = next((i for i in (firm.invitations or []) if i.invitation_id == invitation_id and i.status == "pending"), None)
    if inv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pending firm invitation not found.")
    inv.status = "revoked"
    db.commit()

    record_audit(
        db,
        user_id=actor.user_id,
        action="FIRM_INVITATION_REVOKED",
        resource_id=f"firm:{firm.firm_id}/invite:{invitation_id}",
        details=f"email={inv.email}",
        request=request,
    )
    return _load_firm_or_404(db, firm.firm_id)
