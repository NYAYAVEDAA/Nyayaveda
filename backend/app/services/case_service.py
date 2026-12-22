"""Business logic for Module 6: Case Management & Member ACLs."""

import json

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit
from app.core.permissions import LAWYER_ROLES, Role
from app.db.models import Case, CaseMember, Firm, FirmMember, User
from app.schemas.case import (
    CaseCreateRequest,
    CaseMemberAddRequest,
    CaseMemberResponse,
    CaseMemberUpdateRequest,
    CaseResponse,
    CaseUpdateRequest,
)


def _to_case_member_response(m: CaseMember) -> CaseMemberResponse:
    return CaseMemberResponse(
        case_member_id=m.case_member_id,
        case_id=m.case_id,
        user_id=m.user_id,
        user_name=m.user.name,
        user_email=m.user.email,
        user_role=m.user.role,
        role=m.role,
        access_status=m.access_status,
        assigned_at=m.assigned_at,
    )


def to_case_response(c: Case) -> CaseResponse:
    visible_members = [m for m in c.members if m.access_status != "revoked"]
    visible_members.sort(key=lambda m: m.case_member_id)
    return CaseResponse(
        case_id=c.case_id,
        firm_id=c.firm_id,
        firm_name=c.firm.name if c.firm else None,
        owner_id=c.owner_id,
        owner_name=c.owner.name,
        title=c.title,
        category=c.category,
        description=c.description,
        client_id=c.client_id,
        client_name=c.client_name,
        court_name=c.court_name,
        case_number=c.case_number,
        status=c.status,
        priority=getattr(c, "priority", "medium"),
        closed_at=getattr(c, "closed_at", None),
        archived_at=getattr(c, "archived_at", None),
        created_at=c.created_at,
        updated_at=c.updated_at,
        members=[_to_case_member_response(m) for m in visible_members],
    )


def load_case_or_404(db: Session, case_id: int) -> Case:
    case = db.scalar(
        select(Case)
        .options(
            joinedload(Case.owner),
            joinedload(Case.firm),
            joinedload(Case.members).joinedload(CaseMember.user),
        )
        .where(Case.case_id == case_id)
    )
    if case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")
    return case


def _firm_member_permissions(db: Session, firm_id: int | None, user_id: int) -> dict:
    if firm_id is None:
        return {}
    fm = db.scalar(
        select(FirmMember).where(
            FirmMember.firm_id == firm_id,
            FirmMember.user_id == user_id,
            FirmMember.status == "active",
        )
    )
    if fm is None:
        return {}
    try:
        return json.loads(fm.permissions_json)
    except Exception:
        return {}


def assert_case_access(db: Session, case: Case, user: User, *, require_manage: bool = False) -> Case:
    """Verify user has access to this case (owner, active/restricted member, firm view_all, or admin)."""
    if user.role == Role.ADMIN.value or case.owner_id == user.user_id:
        return case

    membership = next(
        (m for m in case.members if m.user_id == user.user_id and m.access_status != "revoked"),
        None,
    )
    if require_manage:
        if membership is not None and membership.role == "lead_counsel" and membership.access_status == "active":
            return case
        record_audit(
            db,
            user_id=user.user_id,
            action="CASE_ACCESS_DENIED",
            resource_id=case.case_id,
            details="reason=manage_forbidden",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the case owner, lead counsel, or Admin can manage this case.",
        )

    if membership is not None:
        return case

    firm_perms = _firm_member_permissions(db, case.firm_id, user.user_id)
    if firm_perms.get("can_view_all_cases"):
        return case

    record_audit(
        db,
        user_id=user.user_id,
        action="CASE_ACCESS_DENIED",
        resource_id=case.case_id,
        details=f"firm_id={case.firm_id}, reason=unauthorized",
    )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have access to this case.",
    )


def create_case(
    db: Session,
    *,
    owner: User,
    payload: CaseCreateRequest,
    request: Request | None = None,
) -> Case:
    if payload.firm_id is not None:
        firm = db.get(Firm, payload.firm_id)
        if firm is None or firm.status != "active":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active firm not found.")
        if owner.role != Role.ADMIN.value and firm.owner_user_id != owner.user_id:
            perms = _firm_member_permissions(db, firm.firm_id, owner.user_id)
            if not perms or not perms.get("can_create_cases", False):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not have permission to create cases under this firm.",
                )

    case = Case(
        firm_id=payload.firm_id,
        client_id=payload.client_id,
        owner_id=owner.user_id,
        title=payload.title.strip(),
        category=payload.category.strip(),
        description=payload.description.strip() if payload.description else None,
        client_name=payload.client_name.strip() if payload.client_name else None,
        court_name=payload.court_name.strip() if payload.court_name else None,
        case_number=payload.case_number.strip() if payload.case_number else None,
        status=payload.status,
        priority=payload.priority,
    )
    db.add(case)
    db.flush()

    db.add(
        CaseMember(
            case_id=case.case_id,
            user_id=owner.user_id,
            role="lead_counsel",
            access_status="active",
        )
    )
    db.commit()

    record_audit(
        db,
        user_id=owner.user_id,
        action="CASE_CREATED",
        resource_id=case.case_id,
        details=f"title={case.title}, firm_id={case.firm_id}",
        request=request,
    )
    return load_case_or_404(db, case.case_id)


def list_accessible_cases(
    db: Session,
    *,
    user: User,
    status_filter: str | None = None,
    firm_id: int | None = None,
) -> list[Case]:
    stmt = (
        select(Case)
        .options(
            joinedload(Case.owner),
            joinedload(Case.firm),
            joinedload(Case.members).joinedload(CaseMember.user),
        )
        .order_by(Case.updated_at.desc())
    )
    if status_filter:
        stmt = stmt.where(Case.status == status_filter)
    if firm_id is not None:
        stmt = stmt.where(Case.firm_id == firm_id)

    all_cases = list(db.scalars(stmt).unique().all())
    if user.role == Role.ADMIN.value:
        return all_cases

    # Filter to cases the user owns, is an active/restricted member of, or has firm can_view_all_cases
    view_all_firm_ids: set[int] = set()
    firm_rows = db.scalars(
        select(FirmMember).where(FirmMember.user_id == user.user_id, FirmMember.status == "active")
    ).all()
    for fm in firm_rows:
        try:
            if json.loads(fm.permissions_json).get("can_view_all_cases"):
                view_all_firm_ids.add(fm.firm_id)
        except Exception:
            pass

    accessible: list[Case] = []
    for c in all_cases:
        if c.owner_id == user.user_id:
            accessible.append(c)
        elif any(m.user_id == user.user_id and m.access_status != "revoked" for m in c.members):
            accessible.append(c)
        elif c.firm_id and c.firm_id in view_all_firm_ids:
            accessible.append(c)
    return accessible


def update_case(
    db: Session,
    *,
    actor: User,
    case_id: int,
    payload: CaseUpdateRequest,
    request: Request | None = None,
) -> Case:
    case = assert_case_access(db, load_case_or_404(db, case_id), actor, require_manage=True)

    if payload.title is not None:
        case.title = payload.title.strip()
    if payload.category is not None:
        case.category = payload.category.strip()
    if payload.description is not None:
        case.description = payload.description.strip() or None
    if payload.client_name is not None:
        case.client_name = payload.client_name.strip() or None
    if payload.court_name is not None:
        case.court_name = payload.court_name.strip() or None
    if payload.case_number is not None:
        case.case_number = payload.case_number.strip() or None
    if payload.priority is not None:
        case.priority = payload.priority
    if payload.client_id is not None:
        case.client_id = payload.client_id
    if payload.status is not None and payload.status != case.status:
        from app.db.models.workflow import CaseStatusHistory
        db.add(
            CaseStatusHistory(
                case_id=case.case_id,
                from_status=case.status,
                to_status=payload.status,
                reason=payload.status_reason or "Case status updated",
                changed_by=actor.user_id,
            )
        )
        case.status = payload.status

    db.commit()

    record_audit(
        db,
        user_id=actor.user_id,
        action="CASE_UPDATED",
        resource_id=case.case_id,
        details=f"status={case.status}",
        request=request,
    )
    return load_case_or_404(db, case.case_id)


def assign_case_member(
    db: Session,
    *,
    actor: User,
    case_id: int,
    payload: CaseMemberAddRequest,
    request: Request | None = None,
) -> Case:
    case = assert_case_access(db, load_case_or_404(db, case_id), actor, require_manage=True)

    target = db.scalar(select(User).where(User.email == payload.email.strip().lower()))
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target.status != "active" or target.role not in LAWYER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only active Advocate, Senior, or Junior lawyer accounts can be assigned to a case.",
        )

    existing = db.scalar(
        select(CaseMember).where(CaseMember.case_id == case.case_id, CaseMember.user_id == target.user_id)
    )
    if existing is not None:
        if existing.access_status != "revoked":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This lawyer is already assigned to the case.",
            )
        existing.role = payload.role
        existing.access_status = payload.access_status
    else:
        db.add(
            CaseMember(
                case_id=case.case_id,
                user_id=target.user_id,
                role=payload.role,
                access_status=payload.access_status,
            )
        )

    db.commit()

    if target.user_id != actor.user_id:
        from app.services.notification_service import send_workflow_notification
        send_workflow_notification(
            db,
            user_id=target.user_id,
            case_id=case.case_id,
            event_type="case_assigned",
            title=f"Assigned to Case: {case.title}",
            message=f"You have been assigned role '{payload.role}' on Case #{case.case_id}.",
            dedup_key=f"case_member:{case.case_id}:{target.user_id}:{payload.role}:{payload.access_status}",
        )

    record_audit(
        db,
        user_id=actor.user_id,
        action="CASE_MEMBER_ASSIGNED",
        resource_id=f"case:{case.case_id}/user:{target.user_id}",
        details=f"role={payload.role}, access={payload.access_status}",
        request=request,
    )
    return load_case_or_404(db, case.case_id)


def update_case_member(
    db: Session,
    *,
    actor: User,
    case_id: int,
    case_member_id: int,
    payload: CaseMemberUpdateRequest,
    request: Request | None = None,
) -> Case:
    case = assert_case_access(db, load_case_or_404(db, case_id), actor, require_manage=True)
    member = next((m for m in case.members if m.case_member_id == case_member_id), None)
    if member is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case member not found.")
    if member.user_id == case.owner_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The case owner's access cannot be restricted or revoked.",
        )

    if payload.role is not None:
        member.role = payload.role
    if payload.access_status is not None:
        member.access_status = payload.access_status

    db.commit()

    record_audit(
        db,
        user_id=actor.user_id,
        action="CASE_MEMBER_UPDATED",
        resource_id=f"case:{case.case_id}/member:{case_member_id}",
        details=f"role={member.role}, access={member.access_status}",
        request=request,
    )
    return load_case_or_404(db, case.case_id)
