"""Phase 8 Services: Client-to-Case Relationship Management (CRM) & AI-Assisted Case Workflow."""

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.llm_helper import get_latest_agent_output, retrieve_agent_rag_context
from app.core.audit import record_audit
from app.core.encryption import decrypt_text, encrypt_text
from app.core.permissions import Role
from app.db.models import (
    AIDraft,
    Case,
    CaseClientLink,
    CaseDeadline,
    CaseTask,
    ClientProfile,
    CourtHearing,
    FirmMember,
    User,
)
from app.schemas.workflow import (
    AIWorkflowAssistantResponse,
    CaseClientLinkRequest,
    ClientCreateRequest,
    ConfirmSuggestedTaskRequest,
    SuggestedTaskItem,
    TaskCreateRequest,
)
from app.services.case_lifecycle_service import list_case_timeline, record_case_activity
from app.services.case_service import assert_case_access, list_accessible_cases, load_case_or_404
from app.services.document_service import list_case_documents
from app.services.hearing_deadline_task_service import create_task


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


# ============================
# CLIENT CRM
# ============================
def _assert_client_access(db: Session, client_obj: ClientProfile, user: User) -> ClientProfile:
    if user.role == Role.ADMIN.value or client_obj.owner_id == user.user_id:
        return client_obj
    if client_obj.firm_id is not None:
        fm = db.scalar(
            select(FirmMember).where(
                FirmMember.firm_id == client_obj.firm_id,
                FirmMember.user_id == user.user_id,
                FirmMember.status == "active",
            )
        )
        if fm is not None:
            return client_obj
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access Denied to client record.")


def create_client_profile(
    db: Session,
    *,
    owner: User,
    payload: ClientCreateRequest,
    request: Request | None = None,
) -> dict[str, Any]:
    existing = None
    if payload.email:
        existing = db.scalar(
            select(ClientProfile).where(
                ClientProfile.owner_id == owner.user_id,
                ClientProfile.email == payload.email.strip().lower(),
            )
        )
    if existing is not None:
        return _client_to_dict(db, existing)

    c = ClientProfile(
        firm_id=payload.firm_id,
        owner_id=owner.user_id,
        full_name=payload.full_name.strip(),
        email=payload.email.strip().lower() if payload.email else None,
        phone=payload.phone.strip() if payload.phone else None,
        organization=payload.organization.strip() if payload.organization else None,
        communication_preference=payload.communication_preference,
        encrypted_notes=encrypt_text(payload.notes.strip()) if payload.notes else None,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    record_audit(
        db,
        user_id=owner.user_id,
        action="CLIENT_PROFILE_CREATED",
        resource_id=f"client:{c.client_id}",
        details=f"firm_id={c.firm_id}",
        request=request,
    )
    return _client_to_dict(db, c)


def _client_to_dict(db: Session, c: ClientProfile, *, precomputed_count: int | None = None) -> dict[str, Any]:
    if precomputed_count is not None:
        link_count = precomputed_count
    else:
        link_count = len(db.scalars(select(CaseClientLink).where(CaseClientLink.client_id == c.client_id)).all())
    return {
        "client_id": c.client_id,
        "firm_id": c.firm_id,
        "owner_id": c.owner_id,
        "full_name": c.full_name,
        "email": c.email,
        "phone": c.phone,
        "organization": c.organization,
        "communication_preference": c.communication_preference,
        "notes": decrypt_text(c.encrypted_notes) if c.encrypted_notes else None,
        "linked_case_count": link_count,
        "created_at": c.created_at,
    }


def list_accessible_clients(db: Session, *, user: User) -> list[dict[str, Any]]:
    rows = db.scalars(select(ClientProfile).order_by(ClientProfile.client_id.desc())).all()
    if user.role == Role.ADMIN.value:
        visible = rows
    else:
        firm_ids = set(
            db.scalars(
                select(FirmMember.firm_id).where(FirmMember.user_id == user.user_id, FirmMember.status == "active")
            ).all()
        )
        visible = [r for r in rows if r.owner_id == user.user_id or (r.firm_id and r.firm_id in firm_ids)]

    client_ids = [r.client_id for r in visible]
    counts: dict[int, int] = {}
    if client_ids:
        counts = dict(
            db.execute(
                select(CaseClientLink.client_id, func.count(CaseClientLink.link_id))
                .where(CaseClientLink.client_id.in_(client_ids))
                .group_by(CaseClientLink.client_id)
            ).all()
        )
    return [_client_to_dict(db, r, precomputed_count=counts.get(r.client_id, 0)) for r in visible]


def link_client_to_case(
    db: Session,
    *,
    case_id: int,
    actor: User,
    payload: CaseClientLinkRequest,
    request: Request | None = None,
) -> dict[str, Any]:
    case = assert_case_access(db, load_case_or_404(db, case_id), actor, require_manage=True)
    client_obj = db.get(ClientProfile, payload.client_id)
    if client_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client profile not found.")
    _assert_client_access(db, client_obj, actor)

    existing = db.scalar(
        select(CaseClientLink).where(
            CaseClientLink.case_id == case.case_id,
            CaseClientLink.client_id == client_obj.client_id,
        )
    )
    if existing is None:
        link = CaseClientLink(
            case_id=case.case_id,
            client_id=client_obj.client_id,
            consultation_id=payload.consultation_id,
            contact_name=payload.contact_name.strip() if payload.contact_name else client_obj.full_name,
            contact_email=payload.contact_email.strip().lower() if payload.contact_email else client_obj.email,
            contact_phone=payload.contact_phone.strip() if payload.contact_phone else client_obj.phone,
            communication_preference=payload.communication_preference,
            instructions=encrypt_text(payload.instructions.strip()) if payload.instructions else None,
        )
        db.add(link)
    else:
        link = existing
        link.consultation_id = payload.consultation_id or link.consultation_id
        link.contact_name = payload.contact_name or link.contact_name
        link.contact_email = payload.contact_email or link.contact_email
        link.contact_phone = payload.contact_phone or link.contact_phone
        link.communication_preference = payload.communication_preference
        if payload.instructions is not None:
            link.instructions = encrypt_text(payload.instructions.strip())

    case.client_id = client_obj.client_id
    if not case.client_name:
        case.client_name = client_obj.full_name
    db.commit()
    db.refresh(link)

    record_case_activity(
        db,
        case_id=case.case_id,
        event_type="client_linked",
        actor_id=actor.user_id,
        related_record_type="client",
        related_record_id=client_obj.client_id,
        description=f"Client '{client_obj.full_name}' linked to case with preference '{link.communication_preference}'.",
        visibility="management_only",
    )
    record_audit(
        db,
        user_id=actor.user_id,
        action="CLIENT_LINKED_TO_CASE",
        resource_id=f"case:{case.case_id}/client:{client_obj.client_id}",
        details=f"link_id={link.link_id}",
        request=request,
    )
    return {
        "link_id": link.link_id,
        "case_id": link.case_id,
        "client_id": link.client_id,
        "client_name": client_obj.full_name,
        "consultation_id": link.consultation_id,
        "contact_name": link.contact_name,
        "contact_email": link.contact_email,
        "contact_phone": link.contact_phone,
        "communication_preference": link.communication_preference,
        "instructions": decrypt_text(link.instructions) if link.instructions else None,
        "created_at": link.created_at,
    }


def list_client_cases(db: Session, *, client_id: int, user: User) -> list[dict[str, Any]]:
    client_obj = db.get(ClientProfile, client_id)
    if client_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client profile not found.")
    _assert_client_access(db, client_obj, user)

    links = db.scalars(select(CaseClientLink).where(CaseClientLink.client_id == client_id)).all()
    linked_case_ids = {l.case_id for l in links}
    accessible = list_accessible_cases(db, user=user)
    return [
        {
            "case_id": c.case_id,
            "title": c.title,
            "category": c.category,
            "status": c.status,
            "priority": getattr(c, "priority", "medium"),
            "court_name": c.court_name,
            "case_number": c.case_number,
        }
        for c in accessible
        if c.case_id in linked_case_ids or c.client_id == client_id
    ]


# ============================
# AI-ASSISTED CASE WORKFLOW
# ============================
def run_ai_case_workflow_assistant(
    db: Session,
    *,
    case_id: int,
    user: User,
    request: Request | None = None,
) -> AIWorkflowAssistantResponse:
    """Compile case readiness, hearing prep, missing docs, pending tasks, deadlines & confirm-gated suggestions."""
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    auth_docs = [d for d, _ in list_case_documents(db, case_id=case.case_id, user=user)]
    _rag_txt, rag_cits = retrieve_agent_rag_context(
        db, case_id=case.case_id, user=user, query=f"hearing readiness missing facts deadlines {case.title}", top_k=5
    )

    m8 = get_latest_agent_output(db, case_id=case.case_id, agent_key="case_understanding", user=user)
    m10 = get_latest_agent_output(db, case_id=case.case_id, agent_key="evidence_mapping", user=user)
    m11 = get_latest_agent_output(db, case_id=case.case_id, agent_key="gap_contradiction", user=user)

    now = _utcnow()
    hearings = db.scalars(
        select(CourtHearing).where(CourtHearing.case_id == case.case_id, CourtHearing.is_deleted.is_(False))
    ).all()
    deadlines = db.scalars(
        select(CaseDeadline).where(CaseDeadline.case_id == case.case_id, CaseDeadline.is_deleted.is_(False))
    ).all()
    tasks = db.scalars(
        select(CaseTask).where(CaseTask.case_id == case.case_id, CaseTask.is_deleted.is_(False))
    ).all()
    drafts = db.scalars(select(AIDraft).where(AIDraft.case_id == case.case_id)).all()
    timeline = list_case_timeline(db, case_id=case.case_id, user=user)

    upcoming_hearings = [h for h in hearings if (_as_aware(h.hearing_date) or now) >= now and h.status in {"scheduled", "rescheduled"}]
    open_tasks = [t for t in tasks if t.status not in {"completed", "cancelled"}]
    overdue_tasks = [t for t in open_tasks if t.due_at and (_as_aware(t.due_at) or now) < now]
    pending_deadlines = [d for d in deadlines if d.status in {"pending", "overdue"}]

    missing_docs: list[str] = []
    if not auth_docs:
        missing_docs.append("No authorized primary documents uploaded yet (e.g., FIR, Plaint, Agreement, Notice).")
    if m11:
        for gap in (m11.get("information_gaps") or [])[:5]:
            if isinstance(gap, dict):
                missing_docs.append(f"{gap.get('missing_item')}: {gap.get('recommendation')}")
    if m8:
        for mi in (m8.get("missing_information") or [])[:4]:
            if isinstance(mi, dict):
                missing_docs.append(f"{mi.get('missing_item')}: {mi.get('reason')}")

    checklist: list[str] = [
        f"Verify {len(auth_docs)} authorized case document(s) & annexure pagination prior to hearing.",
    ]
    if upcoming_hearings:
        h = upcoming_hearings[0]
        checklist.append(
            f"Upcoming {h.hearing_type} hearing on {h.hearing_date.date()} ({h.date_confirmation_status.upper()}) — purpose: {h.purpose[:100]}."
        )
        if h.date_confirmation_status != "confirmed":
            checklist.append("Confirm unverified/AI-extracted hearing date against official Court Cause List.")
    else:
        checklist.append("No confirmed upcoming hearing logged; verify Court Cause List.")
    if any(d.review_status != "approved" for d in drafts):
        checklist.append("Complete Senior Counsel review & approval of pending AI legal draft(s).")
    if m10 and (m10.get("review_required_items") or []):
        checklist.append("Inspect flagged evidence admissibility / authentication requirements (e.g. BSA Sec. 63).")

    suggestions: list[SuggestedTaskItem] = []
    for md in missing_docs[:2]:
        suggestions.append(
            SuggestedTaskItem(
                title=f"Obtain missing record: {md.split(':')[0][:80]}",
                priority="high",
                rationale=md,
                source_reference="GapContradictionAgent / CaseUnderstandingAgent",
                requires_human_confirmation=True,
            )
        )
    if drafts and all(d.review_status != "approved" for d in drafts):
        suggestions.append(
            SuggestedTaskItem(
                title=f"Review and approve draft: {drafts[0].title[:70]}",
                priority="high",
                rationale="An AI-generated legal draft awaits qualified advocate verification before export.",
                source_reference=f"AIDraft #{drafts[0].draft_id}",
                requires_human_confirmation=True,
            )
        )
    if any(dl.requires_lawyer_confirmation and dl.confirmed_by is None for dl in pending_deadlines):
        suggestions.append(
            SuggestedTaskItem(
                title="Verify statutory deadline date against primary Act/Rules",
                priority="urgent",
                rationale="One or more statutory deadlines require formal lawyer confirmation.",
                source_reference="CaseDeadline Register",
                requires_human_confirmation=True,
            )
        )

    approved_drafts = sum(1 for d in drafts if d.review_status == "approved")
    readiness = (
        "ready_for_hearing"
        if auth_docs and not overdue_tasks and approved_drafts > 0 and not missing_docs
        else ("attention_required" if overdue_tasks or not auth_docs else "in_preparation")
    )

    progress_summary = (
        f"Case '{case.title}' is in '{case.status}' status with {len(auth_docs)} authorized document(s), "
        f"{len(drafts)} draft(s) ({approved_drafts} approved), {len(open_tasks)} open task(s), and {len(pending_deadlines)} active deadline(s)."
    )
    pending_tasks_summary = f"{len(open_tasks)} open task(s) total, {len(overdue_tasks)} overdue."
    deadlines_summary = f"{len(pending_deadlines)} pending/overdue deadline(s)."
    activity_summary = f"{len(timeline)} recorded activity milestone(s); latest: {timeline[0]['description'] if timeline else 'None'}."
    src_refs = [f"{c['source_name']} (p.{c['page_no']})" for c in rag_cits[:4]] + [d.file_name for d in auth_docs[:4]]

    record_audit(
        db,
        user_id=user.user_id,
        action="AI_WORKFLOW_ASSISTANT_RUN",
        resource_id=f"case:{case.case_id}",
        details=f"readiness={readiness}, suggestions={len(suggestions)}",
        request=request,
    )
    return AIWorkflowAssistantResponse(
        case_id=case.case_id,
        readiness_status=readiness,
        case_progress_summary=progress_summary,
        hearing_prep_checklist=checklist,
        missing_documents=missing_docs,
        pending_tasks_summary=pending_tasks_summary,
        upcoming_deadlines_summary=deadlines_summary,
        activity_summary=activity_summary,
        suggested_followup_tasks=suggestions,
        source_references=list(dict.fromkeys(src_refs)),
    )


def confirm_suggested_task(
    db: Session,
    *,
    case_id: int,
    actor: User,
    payload: ConfirmSuggestedTaskRequest,
    request: Request | None = None,
):
    """Explicit human confirmation converting an AI workflow recommendation into an official CaseTask."""
    return create_task(
        db,
        case_id=case_id,
        actor=actor,
        payload=TaskCreateRequest(
            title=payload.title,
            description="Confirmed by counsel from AI Case Workflow recommendation.",
            instructions=payload.instructions,
            priority=payload.priority,
            assigned_to=payload.assigned_to,
            due_at=payload.due_at,
        ),
        request=request,
    )
