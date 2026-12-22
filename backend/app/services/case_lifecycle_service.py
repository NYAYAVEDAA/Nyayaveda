"""Phase 8 Case Lifecycle Management, Activity Timeline & Centralized Permission-Aware Dashboard."""

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit
from app.core.permissions import Role
from app.db.models import (
    AIDraft,
    AIRun,
    Case,
    CaseActivity,
    CaseDeadline,
    CaseMember,
    CaseReport,
    CaseStatusHistory,
    CaseTask,
    CourtHearing,
    Document,
    DocumentPermission,
    User,
)
from app.services.case_service import assert_case_access, list_accessible_cases, load_case_or_404
from app.services.document_service import list_case_documents
from app.services.notification_service import send_workflow_notification

# Configurable transitions preserving backward compatibility (`open`/`in_progress`/`review`) + Phase 8 states
ALLOWED_CASE_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"intake", "active", "open", "archived"},
    "intake": {"active", "awaiting_hearing", "open", "closed", "archived"},
    "open": {"intake", "active", "in_progress", "awaiting_hearing", "review", "pending_judgment", "disposed", "closed", "archived"},
    "active": {"awaiting_hearing", "pending_judgment", "in_progress", "review", "disposed", "closed", "archived"},
    "in_progress": {"active", "awaiting_hearing", "review", "pending_judgment", "disposed", "closed", "archived"},
    "awaiting_hearing": {"active", "pending_judgment", "disposed", "closed", "archived"},
    "review": {"active", "awaiting_hearing", "pending_judgment", "disposed", "closed", "archived"},
    "pending_judgment": {"awaiting_hearing", "disposed", "closed", "archived"},
    "disposed": {"closed", "archived", "active"},  # reopening allowed via authorized endpoint
    "closed": {"active", "open", "archived"},        # reopen or archive
    "archived": {"active", "open"},                  # authorized unarchive/reopen
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def record_case_activity(
    db: Session,
    *,
    case_id: int,
    event_type: str,
    actor_id: int | None,
    description: str,
    related_record_type: str | None = None,
    related_record_id: str | int | None = None,
    visibility: str = "all_members",
) -> CaseActivity:
    row = CaseActivity(
        case_id=case_id,
        event_type=event_type,
        actor_id=actor_id,
        related_record_type=related_record_type,
        related_record_id=str(related_record_id) if related_record_id is not None else None,
        description=description[:2000],
        visibility=visibility,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def transition_case_status(
    db: Session,
    *,
    case_id: int,
    actor: User,
    to_status: str,
    reason: str | None = None,
    is_automated_ai: bool = False,
    request: Request | None = None,
) -> Case:
    if is_automated_ai:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Automated AI workflows cannot alter official case status without human authorization.",
        )

    case = assert_case_access(db, load_case_or_404(db, case_id), actor, require_manage=True)
    current = case.status
    if current == to_status:
        return case

    allowed = ALLOWED_CASE_TRANSITIONS.get(current, set())
    if to_status not in allowed and actor.role != Role.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid case lifecycle transition from '{current}' to '{to_status}'.",
        )

    now = _utcnow()
    case.status = to_status
    if to_status == "closed":
        case.closed_at = now
    elif to_status == "archived":
        case.archived_at = now
    elif to_status in {"active", "open", "intake"} and current in {"closed", "archived", "disposed"}:
        case.closed_at = None
        case.archived_at = None

    hist = CaseStatusHistory(
        case_id=case.case_id,
        from_status=current,
        to_status=to_status,
        reason=(reason or "Authorized status update").strip(),
        changed_by=actor.user_id,
    )
    db.add(hist)
    db.commit()

    record_case_activity(
        db,
        case_id=case.case_id,
        event_type="case_status_changed",
        actor_id=actor.user_id,
        related_record_type="case",
        related_record_id=case.case_id,
        description=f"Case status transitioned from '{current}' to '{to_status}' ({reason or 'counsel update'}).",
        visibility="all_members",
    )
    record_audit(
        db,
        user_id=actor.user_id,
        action="CASE_STATUS_TRANSITION",
        resource_id=f"case:{case.case_id}",
        details=f"from={current}, to={to_status}, reason={reason or ''}",
        request=request,
    )

    for m in case.members:
        if m.access_status != "revoked" and m.user_id != actor.user_id:
            send_workflow_notification(
                db,
                user_id=m.user_id,
                case_id=case.case_id,
                event_type="case_status_changed",
                title=f"Case status updated to {to_status}",
                message=f"Case #{case.case_id} status transitioned from {current} to {to_status}.",
                dedup_key=f"status:{case.case_id}:{hist.history_id}:{m.user_id}",
            )

    return load_case_or_404(db, case.case_id)


def get_case_status_history(db: Session, *, case_id: int, user: User) -> list[dict[str, Any]]:
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    rows = db.scalars(
        select(CaseStatusHistory)
        .options(joinedload(CaseStatusHistory.actor))
        .where(CaseStatusHistory.case_id == case.case_id)
        .order_by(CaseStatusHistory.history_id.desc())
    ).all()
    return [
        {
            "history_id": r.history_id,
            "case_id": r.case_id,
            "from_status": r.from_status,
            "to_status": r.to_status,
            "reason": r.reason,
            "changed_by": r.changed_by,
            "actor_name": r.actor.name if r.actor else None,
            "changed_at": r.changed_at,
        }
        for r in rows
    ]


def list_case_timeline(db: Session, *, case_id: int, user: User) -> list[dict[str, Any]]:
    """Aggregate case activity events plus authorized docs/AI/drafts cleanly filtered by ACL."""
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    is_manager = (
        user.role in {Role.SENIOR.value, Role.ADVOCATE.value, Role.ADMIN.value}
        or case.owner_id == user.user_id
    )
    if not is_manager:
        cm = db.scalar(select(CaseMember).where(CaseMember.case_id == case.case_id, CaseMember.user_id == user.user_id))
        if cm and cm.role == "lead_counsel" and cm.access_status == "active":
            is_manager = True

    events: list[dict[str, Any]] = []
    act_rows = db.scalars(
        select(CaseActivity)
        .options(joinedload(CaseActivity.actor))
        .where(CaseActivity.case_id == case.case_id)
        .order_by(CaseActivity.created_at.desc())
    ).all()
    for a in act_rows:
        if a.visibility == "management_only" and not is_manager:
            continue
        events.append(
            {
                "activity_id": a.activity_id,
                "case_id": a.case_id,
                "event_type": a.event_type,
                "actor_id": a.actor_id,
                "actor_name": a.actor.name if a.actor else "System",
                "related_record_type": a.related_record_type,
                "related_record_id": a.related_record_id,
                "description": a.description,
                "visibility": a.visibility,
                "created_at": a.created_at,
            }
        )

    # Synthesize authorized case creation & document/AI/draft milestones if not already captured
    seen_keys = {(e.get("event_type"), e.get("related_record_id")) for e in events}
    if ("case_created", str(case.case_id)) not in seen_keys:
        events.append(
            {
                "activity_id": 0,
                "case_id": case.case_id,
                "event_type": "case_created",
                "actor_id": case.owner_id,
                "actor_name": case.owner.name if case.owner else "Owner",
                "related_record_type": "case",
                "related_record_id": str(case.case_id),
                "description": f"Case created: {case.title} ({case.category}).",
                "visibility": "all_members",
                "created_at": case.created_at,
            }
        )

    for doc, _perms in list_case_documents(db, case_id=case.case_id, user=user):
        if ("document_uploaded", str(doc.document_id)) not in seen_keys:
            events.append(
                {
                    "activity_id": -doc.document_id,
                    "case_id": case.case_id,
                    "event_type": "document_uploaded",
                    "actor_id": doc.owner_id,
                    "actor_name": None,
                    "related_record_type": "document",
                    "related_record_id": str(doc.document_id),
                    "description": f"Authorized document uploaded: {doc.file_name} ({doc.type}).",
                    "visibility": "all_members",
                    "created_at": doc.uploaded_at,
                }
            )

    for run in db.scalars(select(AIRun).where(AIRun.case_id == case.case_id)).all():
        if ("ai_analysis", str(run.run_id)) not in seen_keys:
            events.append(
                {
                    "activity_id": -10000 - run.run_id,
                    "case_id": case.case_id,
                    "event_type": "ai_analysis",
                    "actor_id": run.triggered_by,
                    "actor_name": None,
                    "related_record_type": "ai_run",
                    "related_record_id": str(run.run_id),
                    "description": f"{run.agent_name} completed ({run.review_status}).",
                    "visibility": "all_members",
                    "created_at": run.created_at,
                }
            )

    for dr in db.scalars(select(AIDraft).where(AIDraft.case_id == case.case_id)).all():
        if ("draft_generated", str(dr.draft_id)) not in seen_keys:
            events.append(
                {
                    "activity_id": -20000 - dr.draft_id,
                    "case_id": case.case_id,
                    "event_type": "draft_generated",
                    "actor_id": dr.created_by,
                    "actor_name": None,
                    "related_record_type": "ai_draft",
                    "related_record_id": str(dr.draft_id),
                    "description": f"Draft v{dr.current_version or 1}: {dr.title} [{dr.review_status}].",
                    "visibility": "all_members",
                    "created_at": dr.updated_at,
                }
            )

    events.sort(key=lambda x: _as_aware(x["created_at"]) or _utcnow(), reverse=True)
    return events


def get_case_dashboard(
    db: Session,
    *,
    user: User,
    status_filter: str | None = None,
    category: str | None = None,
    court: str | None = None,
    assigned_lawyer_id: int | None = None,
    client_name: str | None = None,
    priority: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> dict[str, Any]:
    """Build centralized case management dashboard strictly over user-accessible cases."""
    cases = list_accessible_cases(db, user=user, status_filter=status_filter)

    filtered: list[Case] = []
    df = _as_aware(date_from)
    dt = _as_aware(date_to)
    for c in cases:
        if getattr(c, "is_deleted", False):
            continue
        if category and category.lower() not in c.category.lower():
            continue
        if court and (not c.court_name or court.lower() not in c.court_name.lower()):
            continue
        if client_name and (not c.client_name or client_name.lower() not in c.client_name.lower()):
            continue
        if priority and (getattr(c, "priority", "medium") != priority):
            continue
        if assigned_lawyer_id is not None:
            member_ids = {m.user_id for m in c.members if m.access_status != "revoked"} | {c.owner_id}
            if assigned_lawyer_id not in member_ids:
                continue
        c_created = _as_aware(c.created_at)
        if df and c_created and c_created < df:
            continue
        if dt and c_created and c_created > dt:
            continue
        filtered.append(c)

    case_ids = [c.case_id for c in filtered]
    case_title_map = {c.case_id: c.title for c in filtered}
    active_states = {"open", "active", "in_progress", "awaiting_hearing"}
    pending_states = {"draft", "intake", "review", "pending_judgment"}
    closed_states = {"disposed", "closed", "archived"}

    now = _utcnow()
    upcoming_hearings: list[CourtHearing] = []
    overdue_tasks: list[CaseTask] = []
    recent_docs: list[dict[str, Any]] = []
    recent_drafts: list[dict[str, Any]] = []
    recent_reports: list[dict[str, Any]] = []
    pending_approvals_count = 0

    if case_ids:
        all_hearings = db.scalars(
            select(CourtHearing)
            .options(joinedload(CourtHearing.assigned_advocate))
            .where(
                CourtHearing.case_id.in_(case_ids),
                CourtHearing.is_deleted.is_(False),
                CourtHearing.status.in_(["scheduled", "rescheduled"]),
            )
            .order_by(CourtHearing.hearing_date.asc())
        ).all()
        for h in all_hearings:
            hd = _as_aware(h.hearing_date)
            if hd and hd >= now:
                upcoming_hearings.append(h)

        all_tasks = db.scalars(
            select(CaseTask)
            .options(joinedload(CaseTask.assignee), joinedload(CaseTask.creator))
            .where(
                CaseTask.case_id.in_(case_ids),
                CaseTask.is_deleted.is_(False),
            )
        ).all()
        for t in all_tasks:
            due = _as_aware(t.due_at)
            if due and due < now and t.status not in {"completed", "cancelled"}:
                overdue_tasks.append(t)
            if t.status == "under_review":
                pending_approvals_count += 1

        # Recent authorized documents batched across accessible cases (prevents N+1 per-case queries)
        candidate_docs = db.scalars(
            select(Document)
            .where(Document.case_id.in_(case_ids))
            .order_by(Document.uploaded_at.desc())
            .limit(40)
        ).all()
        if candidate_docs:
            explicit_perms = {
                dp.document_id: dp.can_view
                for dp in db.scalars(
                    select(DocumentPermission).where(
                        DocumentPermission.document_id.in_([d.document_id for d in candidate_docs]),
                        DocumentPermission.user_id == user.user_id,
                    )
                ).all()
            }
            case_obj_map = {c.case_id: c for c in filtered}
            for d in candidate_docs:
                c_obj = case_obj_map.get(d.case_id)
                if not c_obj:
                    continue
                can_v = False
                if user.role == Role.ADMIN.value or c_obj.owner_id == user.user_id or d.owner_id == user.user_id:
                    can_v = True
                elif d.document_id in explicit_perms:
                    can_v = explicit_perms[d.document_id]
                else:
                    cm = next((m for m in c_obj.members if m.user_id == user.user_id), None)
                    can_v = cm is not None and cm.access_status == "active"
                if can_v:
                    recent_docs.append(
                        {
                            "document_id": d.document_id,
                            "case_id": d.case_id,
                            "case_title": case_title_map.get(d.case_id, ""),
                            "file_name": d.file_name,
                            "doc_type": d.type,
                            "uploaded_at": d.uploaded_at,
                        }
                    )

        dr_rows = db.scalars(
            select(AIDraft).where(AIDraft.case_id.in_(case_ids)).order_by(AIDraft.updated_at.desc()).limit(10)
        ).all()
        for dr in dr_rows:
            if dr.review_status in {"draft_generated", "in_review"}:
                pending_approvals_count += 1
            recent_drafts.append(
                {
                    "draft_id": dr.draft_id,
                    "case_id": dr.case_id,
                    "case_title": case_title_map.get(dr.case_id, ""),
                    "title": dr.title,
                    "document_type": dr.document_type,
                    "review_status": dr.review_status,
                    "updated_at": dr.updated_at,
                }
            )

        rep_rows = db.scalars(
            select(CaseReport).where(CaseReport.case_id.in_(case_ids)).order_by(CaseReport.updated_at.desc()).limit(8)
        ).all()
        from app.services.report_service import _can_access_report
        case_by_id = {c.case_id: c for c in filtered}
        for rp in rep_rows:
            if not _can_access_report(db, rp, case_by_id[rp.case_id], user):
                continue
            recent_reports.append(
                {
                    "report_id": rp.report_id,
                    "case_id": rp.case_id,
                    "case_title": case_title_map.get(rp.case_id, ""),
                    "report_status": rp.report_status,
                    "updated_at": rp.updated_at,
                }
            )

    return {
        "total_cases": len(filtered),
        "active_cases": sum(1 for c in filtered if c.status in active_states),
        "pending_cases": sum(1 for c in filtered if c.status in pending_states),
        "closed_cases": sum(1 for c in filtered if c.status in closed_states),
        "upcoming_hearings_count": len(upcoming_hearings),
        "overdue_tasks_count": len(overdue_tasks),
        "pending_approvals_count": pending_approvals_count,
        "cases": [
            {
                "case_id": c.case_id,
                "title": c.title,
                "category": c.category,
                "status": c.status,
                "priority": getattr(c, "priority", "medium"),
                "client_name": c.client_name,
                "court_name": c.court_name,
                "case_number": c.case_number,
                "updated_at": c.updated_at,
            }
            for c in sorted(filtered, key=lambda row: row.updated_at, reverse=True)[:25]
        ],
        "upcoming_hearings": upcoming_hearings[:12],
        "overdue_tasks": overdue_tasks[:12],
        "recent_documents": recent_docs[:10],
        "recent_drafts": recent_drafts[:8],
        "recent_reports": recent_reports[:8],
    }
