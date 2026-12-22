"""Phase 8 Services: Court Hearings, Deadlines & Reminders, Task Assignment, Comments & Senior-Junior Progress."""

from datetime import datetime, timedelta, timezone
import json
from typing import Any

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit
from app.core.permissions import Role
from app.db.models import (
    Case,
    CaseDeadline,
    CaseMember,
    CaseTask,
    CaseTaskComment,
    CourtHearing,
    Document,
    User,
)
from app.schemas.workflow import (
    DeadlineCreateRequest,
    DeadlineUpdateRequest,
    HearingCreateRequest,
    HearingResponse,
    HearingUpdateRequest,
    TaskCommentCreateRequest,
    TaskCreateRequest,
    TaskResponse,
    TaskReviewRequest,
    TaskUpdateRequest,
)
from app.services.case_lifecycle_service import record_case_activity
from app.services.case_service import assert_case_access, list_accessible_cases, load_case_or_404
from app.services.document_service import resolve_document_access
from app.services.notification_service import send_workflow_notification


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _safe_int_list(raw: str | None) -> list[int]:
    try:
        return [int(x) for x in json.loads(raw or "[]")]
    except Exception:
        return []


def _safe_str_list(raw: str | None) -> list[str]:
    try:
        return [str(x) for x in json.loads(raw or "[]")]
    except Exception:
        return []


def to_hearing_response(h: CourtHearing, case_title: str | None = None) -> HearingResponse:
    return HearingResponse(
        hearing_id=h.hearing_id,
        case_id=h.case_id,
        case_title=case_title,
        court_name=h.court_name,
        court_location=h.court_location,
        court_case_number=h.court_case_number,
        hearing_date=h.hearing_date,
        date_confirmation_status=h.date_confirmation_status,
        confirmed_by=h.confirmed_by,
        confirmed_at=h.confirmed_at,
        hearing_type=h.hearing_type,
        purpose=h.purpose,
        assigned_advocate_id=h.assigned_advocate_id,
        assigned_advocate_name=h.assigned_advocate.name if h.assigned_advocate else None,
        status=h.status,
        notes=h.notes,
        outcome=h.outcome,
        next_hearing_date=h.next_hearing_date,
        next_hearing_confirmation_status=h.next_hearing_confirmation_status,
        supporting_doc_ids=_safe_int_list(h.supporting_doc_ids_json),
        prep_checklist=_safe_str_list(h.prep_checklist_json),
        reminder_sent=h.reminder_sent,
        created_at=h.created_at,
        updated_at=h.updated_at,
    )


def to_task_response(t: CaseTask) -> TaskResponse:
    return TaskResponse(
        task_id=t.task_id,
        case_id=t.case_id,
        title=t.title,
        description=t.description,
        instructions=t.instructions,
        priority=t.priority,
        status=t.status,
        assigned_to=t.assigned_to,
        assignee_name=t.assignee.name if t.assignee else None,
        created_by=t.created_by,
        creator_name=t.creator.name if t.creator else None,
        reviewed_by=t.reviewed_by,
        review_notes=t.review_notes,
        due_at=t.due_at,
        attached_doc_ids=_safe_int_list(t.attached_doc_ids_json),
        completed_at=t.completed_at,
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


def _validate_attached_docs(db: Session, *, case: Case, doc_ids: list[int], actor: User, assignee_id: int | None = None) -> list[int]:
    if not doc_ids:
        return []
    assignee = db.get(User, assignee_id) if assignee_id else None
    valid: list[int] = []
    for did in dict.fromkeys(doc_ids):
        doc = db.get(Document, did)
        if doc is None or doc.case_id != case.case_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Document #{did} not found in this case.")
        if not resolve_document_access(db, doc, case, actor).can_view:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"You are not authorized to attach Document #{did}.")
        if assignee and not resolve_document_access(db, doc, case, assignee).can_view:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Cannot attach restricted Document #{did} to a task assigned to {assignee.name}.",
            )
        valid.append(did)
    return valid


# ============================
# COURT HEARINGS
# ============================
def create_hearing(
    db: Session,
    *,
    case_id: int,
    actor: User,
    payload: HearingCreateRequest,
    is_ai_suggested: bool = False,
    request: Request | None = None,
) -> CourtHearing:
    case = assert_case_access(db, load_case_or_404(db, case_id), actor)
    doc_ids = _validate_attached_docs(db, case=case, doc_ids=payload.supporting_doc_ids, actor=actor)

    conf_status = "ai_extracted" if is_ai_suggested else payload.date_confirmation_status
    confirmed_by = actor.user_id if conf_status == "confirmed" and not is_ai_suggested else None
    confirmed_at = _utcnow() if confirmed_by is not None else None

    h = CourtHearing(
        case_id=case.case_id,
        court_name=payload.court_name.strip(),
        court_location=payload.court_location.strip() if payload.court_location else None,
        court_case_number=payload.court_case_number.strip() if payload.court_case_number else case.case_number,
        hearing_date=payload.hearing_date,
        date_confirmation_status=conf_status,
        confirmed_by=confirmed_by,
        confirmed_at=confirmed_at,
        hearing_type=payload.hearing_type.strip(),
        purpose=payload.purpose.strip(),
        assigned_advocate_id=payload.assigned_advocate_id or case.owner_id,
        status="scheduled",
        notes=payload.notes.strip() if payload.notes else None,
        supporting_doc_ids_json=json.dumps(doc_ids),
        prep_checklist_json=json.dumps([x.strip() for x in payload.prep_checklist if x.strip()]),
        created_by=actor.user_id,
    )
    db.add(h)
    db.commit()
    db.refresh(h)

    record_case_activity(
        db,
        case_id=case.case_id,
        event_type="hearing_scheduled",
        actor_id=actor.user_id,
        related_record_type="hearing",
        related_record_id=h.hearing_id,
        description=f"Hearing ({conf_status}) logged for {h.hearing_date.date()} at {h.court_name}: {h.purpose[:120]}.",
    )
    record_audit(
        db,
        user_id=actor.user_id,
        action="HEARING_CREATED",
        resource_id=f"case:{case.case_id}/hearing:{h.hearing_id}",
        details=f"status={conf_status}",
        request=request,
    )
    if h.assigned_advocate_id and h.assigned_advocate_id != actor.user_id:
        send_workflow_notification(
            db,
            user_id=h.assigned_advocate_id,
            case_id=case.case_id,
            event_type="hearing_scheduled",
            title=f"Hearing scheduled ({h.date_confirmation_status})",
            message=f"Court hearing for Case #{case.case_id} on {h.hearing_date.isoformat()}.",
            dedup_key=f"hearing_new:{h.hearing_id}:{h.assigned_advocate_id}",
        )
    return db.scalar(select(CourtHearing).options(joinedload(CourtHearing.assigned_advocate)).where(CourtHearing.hearing_id == h.hearing_id))


def list_case_hearings(db: Session, *, case_id: int, user: User) -> list[CourtHearing]:
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    return list(
        db.scalars(
            select(CourtHearing)
            .options(joinedload(CourtHearing.assigned_advocate))
            .where(CourtHearing.case_id == case.case_id, CourtHearing.is_deleted.is_(False))
            .order_by(CourtHearing.hearing_date.asc())
        ).all()
    )


def list_calendar_hearings(db: Session, *, user: User) -> list[tuple[CourtHearing, str]]:
    cases = list_accessible_cases(db, user=user)
    if not cases:
        return []
    title_map = {c.case_id: c.title for c in cases}
    rows = db.scalars(
        select(CourtHearing)
        .options(joinedload(CourtHearing.assigned_advocate))
        .where(CourtHearing.case_id.in_(list(title_map.keys())), CourtHearing.is_deleted.is_(False))
        .order_by(CourtHearing.hearing_date.asc())
    ).all()
    return [(h, title_map.get(h.case_id, "")) for h in rows]


def update_hearing(
    db: Session,
    *,
    hearing_id: int,
    actor: User,
    payload: HearingUpdateRequest,
    request: Request | None = None,
) -> CourtHearing:
    h = db.get(CourtHearing, hearing_id)
    if h is None or h.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hearing not found.")
    case = assert_case_access(db, load_case_or_404(db, h.case_id), actor)

    rescheduled = False
    old_date = h.hearing_date
    if payload.hearing_date is not None and payload.hearing_date != h.hearing_date:
        h.hearing_date = payload.hearing_date
        h.status = payload.status or "rescheduled"
        h.reminder_sent = False
        rescheduled = True
    if payload.date_confirmation_status is not None:
        h.date_confirmation_status = payload.date_confirmation_status
        if payload.date_confirmation_status == "confirmed":
            h.confirmed_by = actor.user_id
            h.confirmed_at = _utcnow()
        else:
            h.confirmed_by = None
            h.confirmed_at = None
    if payload.status is not None and not rescheduled:
        h.status = payload.status
    if payload.court_name is not None:
        h.court_name = payload.court_name.strip()
    if payload.court_location is not None:
        h.court_location = payload.court_location.strip() or None
    if payload.assigned_advocate_id is not None:
        h.assigned_advocate_id = payload.assigned_advocate_id
    if payload.notes is not None:
        h.notes = payload.notes.strip() or None
    if payload.outcome is not None:
        h.outcome = payload.outcome.strip() or None
    if payload.next_hearing_date is not None:
        h.next_hearing_date = payload.next_hearing_date
        h.next_hearing_confirmation_status = payload.next_hearing_confirmation_status or "proposed"
    if payload.prep_checklist is not None:
        h.prep_checklist_json = json.dumps([x.strip() for x in payload.prep_checklist if x.strip()])

    db.commit()
    record_case_activity(
        db,
        case_id=case.case_id,
        event_type="hearing_rescheduled" if rescheduled else "hearing_updated",
        actor_id=actor.user_id,
        related_record_type="hearing",
        related_record_id=h.hearing_id,
        description=(
            f"Hearing #{h.hearing_id} rescheduled from {old_date.date()} to {h.hearing_date.date()} ({payload.reschedule_reason or 'court roster'})."
            if rescheduled
            else f"Hearing #{h.hearing_id} updated (status={h.status})."
        ),
    )
    record_audit(
        db,
        user_id=actor.user_id,
        action="HEARING_UPDATED",
        resource_id=f"case:{case.case_id}/hearing:{h.hearing_id}",
        details=f"status={h.status}, rescheduled={rescheduled}",
        request=request,
    )
    return db.scalar(select(CourtHearing).options(joinedload(CourtHearing.assigned_advocate)).where(CourtHearing.hearing_id == h.hearing_id))


def confirm_hearing_date(db: Session, *, hearing_id: int, actor: User, request: Request | None = None) -> CourtHearing:
    h = db.get(CourtHearing, hearing_id)
    if h is None or h.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hearing not found.")
    case = assert_case_access(db, load_case_or_404(db, h.case_id), actor, require_manage=True)
    h.date_confirmation_status = "confirmed"
    h.confirmed_by = actor.user_id
    h.confirmed_at = _utcnow()
    db.commit()
    record_audit(
        db,
        user_id=actor.user_id,
        action="HEARING_DATE_CONFIRMED",
        resource_id=f"case:{case.case_id}/hearing:{h.hearing_id}",
        details=f"hearing_date={h.hearing_date.isoformat()}",
        request=request,
    )
    return db.scalar(select(CourtHearing).options(joinedload(CourtHearing.assigned_advocate)).where(CourtHearing.hearing_id == h.hearing_id))


# ============================
# DEADLINES & REMINDERS
# ============================
def create_deadline(
    db: Session,
    *,
    case_id: int,
    actor: User,
    payload: DeadlineCreateRequest,
    request: Request | None = None,
) -> CaseDeadline:
    case = assert_case_access(db, load_case_or_404(db, case_id), actor)
    needs_conf = bool(payload.requires_lawyer_confirmation or payload.statutory_source)
    dl = CaseDeadline(
        case_id=case.case_id,
        title=payload.title.strip(),
        deadline_type=payload.deadline_type,
        description=payload.description.strip() if payload.description else None,
        due_at=payload.due_at,
        assigned_user_id=payload.assigned_user_id or actor.user_id,
        priority=payload.priority,
        status="pending",
        statutory_source=payload.statutory_source.strip() if payload.statutory_source else None,
        requires_lawyer_confirmation=needs_conf,
        confirmed_by=None if needs_conf else actor.user_id,
        confirmed_at=None if needs_conf else _utcnow(),
        reminder_hours_before=payload.reminder_hours_before,
        escalation_role=payload.escalation_role,
        created_by=actor.user_id,
    )
    db.add(dl)
    db.commit()
    db.refresh(dl)

    record_case_activity(
        db,
        case_id=case.case_id,
        event_type="deadline_created",
        actor_id=actor.user_id,
        related_record_type="deadline",
        related_record_id=dl.deadline_id,
        description=f"Deadline added: {dl.title} (Due: {dl.due_at.date()}).",
    )
    record_audit(
        db,
        user_id=actor.user_id,
        action="DEADLINE_CREATED",
        resource_id=f"case:{case.case_id}/deadline:{dl.deadline_id}",
        details=f"type={dl.deadline_type}, statutory={dl.statutory_source or 'none'}",
        request=request,
    )
    return db.scalar(select(CaseDeadline).options(joinedload(CaseDeadline.assigned_user)).where(CaseDeadline.deadline_id == dl.deadline_id))


def list_case_deadlines(db: Session, *, case_id: int, user: User) -> list[CaseDeadline]:
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    return list(
        db.scalars(
            select(CaseDeadline)
            .options(joinedload(CaseDeadline.assigned_user))
            .where(CaseDeadline.case_id == case.case_id, CaseDeadline.is_deleted.is_(False))
            .order_by(CaseDeadline.due_at.asc())
        ).all()
    )


def update_deadline(db: Session, *, deadline_id: int, actor: User, payload: DeadlineUpdateRequest) -> CaseDeadline:
    dl = db.get(CaseDeadline, deadline_id)
    if dl is None or dl.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deadline not found.")
    assert_case_access(db, load_case_or_404(db, dl.case_id), actor)
    if payload.title is not None:
        dl.title = payload.title.strip()
    if payload.due_at is not None:
        dl.due_at = payload.due_at
    if payload.priority is not None:
        dl.priority = payload.priority
    if payload.assigned_user_id is not None:
        dl.assigned_user_id = payload.assigned_user_id
    if payload.description is not None:
        dl.description = payload.description.strip() or None
    if payload.status is not None:
        dl.status = payload.status
        if payload.status == "completed":
            dl.completed_at = _utcnow()
    db.commit()
    return db.scalar(select(CaseDeadline).options(joinedload(CaseDeadline.assigned_user)).where(CaseDeadline.deadline_id == dl.deadline_id))


def confirm_deadline(db: Session, *, deadline_id: int, actor: User, request: Request | None = None) -> CaseDeadline:
    dl = db.get(CaseDeadline, deadline_id)
    if dl is None or dl.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deadline not found.")
    case = assert_case_access(db, load_case_or_404(db, dl.case_id), actor, require_manage=True)
    dl.confirmed_by = actor.user_id
    dl.confirmed_at = _utcnow()
    dl.requires_lawyer_confirmation = False
    db.commit()
    record_audit(
        db,
        user_id=actor.user_id,
        action="DEADLINE_CONFIRMED",
        resource_id=f"case:{case.case_id}/deadline:{dl.deadline_id}",
        details=f"statutory_source={dl.statutory_source or 'manual'}",
        request=request,
    )
    return db.scalar(select(CaseDeadline).options(joinedload(CaseDeadline.assigned_user)).where(CaseDeadline.deadline_id == dl.deadline_id))


def dispatch_due_reminders(db: Session, *, actor: User, request: Request | None = None) -> dict[str, int]:
    """Scan authorized accessible cases for upcoming hearings, deadlines, and overdue tasks; send deduplicated reminders."""
    accessible = list_accessible_cases(db, user=actor)
    case_ids = [c.case_id for c in accessible]
    if not case_ids:
        return {"hearing_reminders_sent": 0, "deadline_reminders_sent": 0, "overdue_escalations": 0}

    now = _utcnow()
    h_sent = 0
    d_sent = 0
    esc = 0

    hearings = db.scalars(
        select(CourtHearing).where(
            CourtHearing.case_id.in_(case_ids),
            CourtHearing.is_deleted.is_(False),
            CourtHearing.reminder_sent.is_(False),
            CourtHearing.status.in_(["scheduled", "rescheduled"]),
        )
    ).all()
    for h in hearings:
        hd = _as_aware(h.hearing_date)
        if hd and now <= hd <= now + timedelta(hours=72):
            target_uid = h.assigned_advocate_id or actor.user_id
            notif = send_workflow_notification(
                db,
                user_id=target_uid,
                case_id=h.case_id,
                event_type="hearing_reminder",
                title=f"Upcoming Hearing ({h.date_confirmation_status})",
                message=f"Court hearing scheduled on {hd.date()} at {h.court_name}.",
                dedup_key=f"h_rem:{h.hearing_id}:{hd.strftime('%Y%m%d')}:{target_uid}",
            )
            h.reminder_sent = True
            if notif and notif.delivery_status == "sent":
                h_sent += 1

    deadlines = db.scalars(
        select(CaseDeadline).where(
            CaseDeadline.case_id.in_(case_ids),
            CaseDeadline.is_deleted.is_(False),
            CaseDeadline.status.in_(["pending", "overdue"]),
        )
    ).all()
    case_owner_map = {c.case_id: c.owner_id for c in accessible}
    for dl in deadlines:
        due = _as_aware(dl.due_at)
        if not due:
            continue
        if due < now:
            dl.status = "overdue"
            if not dl.escalated:
                dl.escalated = True
                owner_uid = case_owner_map.get(dl.case_id, actor.user_id)
                send_workflow_notification(
                    db,
                    user_id=owner_uid,
                    case_id=dl.case_id,
                    event_type="deadline_overdue",
                    title="Overdue Case Deadline Escalation",
                    message=f"Deadline '{dl.title}' for Case #{dl.case_id} has passed due date.",
                    dedup_key=f"dl_esc:{dl.deadline_id}:{owner_uid}",
                )
                esc += 1
        elif due <= now + timedelta(hours=max(1, dl.reminder_hours_before)):
            if dl.reminder_status == "pending":
                target_uid = dl.assigned_user_id or case_owner_map.get(dl.case_id, actor.user_id)
                notif = send_workflow_notification(
                    db,
                    user_id=target_uid,
                    case_id=dl.case_id,
                    event_type="deadline_reminder",
                    title="Upcoming Case Deadline",
                    message=f"Deadline '{dl.title}' is due by {due.date()}.",
                    dedup_key=f"dl_rem:{dl.deadline_id}:{target_uid}",
                )
                dl.reminder_status = notif.delivery_status if notif else "sent"
                if dl.reminder_status == "sent":
                    d_sent += 1

    db.commit()
    record_audit(
        db,
        user_id=actor.user_id,
        action="WORKFLOW_REMINDERS_DISPATCHED",
        resource_id="workflow_reminders",
        details=f"hearings={h_sent}, deadlines={d_sent}, escalations={esc}",
        request=request,
    )
    return {"hearing_reminders_sent": h_sent, "deadline_reminders_sent": d_sent, "overdue_escalations": esc}


# ============================
# TASK ASSIGNMENT, COMMENTS & SENIOR-JUNIOR REVIEW
# ============================
def _assert_can_manage_tasks(db: Session, case: Case, user: User) -> None:
    assert_case_access(db, case, user, require_manage=True)


def _assert_can_view_task(db: Session, task: CaseTask, case: Case, user: User) -> None:
    if user.role in {Role.SENIOR.value, Role.ADVOCATE.value, Role.ADMIN.value} or case.owner_id == user.user_id:
        return
    if task.assigned_to == user.user_id or task.created_by == user.user_id:
        return
    cm = db.scalar(select(CaseMember).where(CaseMember.case_id == case.case_id, CaseMember.user_id == user.user_id))
    if cm and cm.access_status == "active" and cm.role in {"lead_counsel", "co_counsel"}:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not authorized to access this case task.")


def create_task(
    db: Session,
    *,
    case_id: int,
    actor: User,
    payload: TaskCreateRequest,
    request: Request | None = None,
) -> CaseTask:
    case = assert_case_access(db, load_case_or_404(db, case_id), actor)
    if payload.assigned_to and payload.assigned_to != actor.user_id:
        _assert_can_manage_tasks(db, case, actor)
        target_member = next(
            (m for m in case.members if m.user_id == payload.assigned_to and m.access_status != "revoked"),
            None,
        )
        if target_member is None and payload.assigned_to != case.owner_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Task assignee must be an active member of this case.",
            )

    doc_ids = _validate_attached_docs(
        db, case=case, doc_ids=payload.attached_doc_ids, actor=actor, assignee_id=payload.assigned_to
    )
    init_status = "assigned" if payload.assigned_to else "pending"
    task = CaseTask(
        case_id=case.case_id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        instructions=payload.instructions.strip() if payload.instructions else None,
        priority=payload.priority,
        status=init_status,
        assigned_to=payload.assigned_to,
        created_by=actor.user_id,
        due_at=payload.due_at,
        attached_doc_ids_json=json.dumps(doc_ids),
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    record_case_activity(
        db,
        case_id=case.case_id,
        event_type="task_assigned",
        actor_id=actor.user_id,
        related_record_type="task",
        related_record_id=task.task_id,
        description=f"Task created: {task.title} [{task.priority}].",
    )
    record_audit(
        db,
        user_id=actor.user_id,
        action="CASE_TASK_CREATED",
        resource_id=f"case:{case.case_id}/task:{task.task_id}",
        details=f"assigned_to={task.assigned_to}, status={task.status}",
        request=request,
    )
    if task.assigned_to and task.assigned_to != actor.user_id:
        send_workflow_notification(
            db,
            user_id=task.assigned_to,
            case_id=case.case_id,
            event_type="task_assigned",
            title=f"New Task Assigned: {task.title}",
            message=f"You have been assigned a {task.priority}-priority task on Case #{case.case_id}.",
            dedup_key=f"task_assign:{task.task_id}:{task.assigned_to}",
        )
    return db.scalar(
        select(CaseTask)
        .options(joinedload(CaseTask.assignee), joinedload(CaseTask.creator))
        .where(CaseTask.task_id == task.task_id)
    )


def list_case_tasks(db: Session, *, case_id: int, user: User) -> list[CaseTask]:
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    rows = list(
        db.scalars(
            select(CaseTask)
            .options(joinedload(CaseTask.assignee), joinedload(CaseTask.creator))
            .where(CaseTask.case_id == case.case_id, CaseTask.is_deleted.is_(False))
            .order_by(CaseTask.task_id.desc())
        ).all()
    )
    is_manager = user.role in {Role.SENIOR.value, Role.ADVOCATE.value, Role.ADMIN.value} or case.owner_id == user.user_id
    if is_manager:
        return rows
    return [t for t in rows if t.assigned_to == user.user_id or t.created_by == user.user_id]


def update_task(
    db: Session,
    *,
    task_id: int,
    actor: User,
    payload: TaskUpdateRequest,
    request: Request | None = None,
) -> CaseTask:
    task = db.get(CaseTask, task_id)
    if task is None or task.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    case = assert_case_access(db, load_case_or_404(db, task.case_id), actor)
    _assert_can_view_task(db, task, case, actor)

    if payload.assigned_to is not None or payload.instructions is not None:
        _assert_can_manage_tasks(db, case, actor)

    if payload.title is not None:
        task.title = payload.title.strip()
    if payload.priority is not None:
        task.priority = payload.priority
    if payload.assigned_to is not None:
        task.assigned_to = payload.assigned_to
    if payload.instructions is not None:
        task.instructions = payload.instructions.strip() or None
    if payload.due_at is not None:
        task.due_at = payload.due_at
    if payload.status is not None:
        if payload.status == "cancelled":
            _assert_can_manage_tasks(db, case, actor)
        task.status = payload.status

    db.commit()
    if payload.status == "under_review" and case.owner_id != actor.user_id:
        send_workflow_notification(
            db,
            user_id=case.owner_id,
            case_id=case.case_id,
            event_type="review_requested",
            title=f"Task Ready for Review: {task.title}",
            message=f"Task #{task.task_id} was submitted for Senior Counsel review.",
            dedup_key=f"task_rev:{task.task_id}:{task.updated_at.timestamp()}",
        )
    record_audit(
        db,
        user_id=actor.user_id,
        action="CASE_TASK_UPDATED",
        resource_id=f"case:{case.case_id}/task:{task.task_id}",
        details=f"status={task.status}",
        request=request,
    )
    return db.scalar(
        select(CaseTask)
        .options(joinedload(CaseTask.assignee), joinedload(CaseTask.creator))
        .where(CaseTask.task_id == task.task_id)
    )


def review_task(
    db: Session,
    *,
    task_id: int,
    reviewer: User,
    payload: TaskReviewRequest,
    request: Request | None = None,
) -> CaseTask:
    task = db.get(CaseTask, task_id)
    if task is None or task.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    case = assert_case_access(db, load_case_or_404(db, task.case_id), reviewer)

    cm = db.scalar(select(CaseMember).where(CaseMember.case_id == case.case_id, CaseMember.user_id == reviewer.user_id))
    is_lead = cm is not None and cm.role == "lead_counsel" and cm.access_status == "active"
    if reviewer.role not in {Role.SENIOR.value, Role.ADVOCATE.value, Role.ADMIN.value} and case.owner_id != reviewer.user_id and not is_lead:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a Senior Lawyer, Advocate, Lead Counsel, or Admin can approve or reject tasks.",
        )

    task.status = payload.decision
    task.reviewed_by = reviewer.user_id
    if payload.review_notes is not None:
        task.review_notes = payload.review_notes.strip()
    if payload.decision == "completed":
        task.completed_at = _utcnow()
    db.commit()

    record_case_activity(
        db,
        case_id=case.case_id,
        event_type=f"task_{payload.decision}",
        actor_id=reviewer.user_id,
        related_record_type="task",
        related_record_id=task.task_id,
        description=f"Task '{task.title}' {payload.decision} by {reviewer.name}.",
    )
    record_audit(
        db,
        user_id=reviewer.user_id,
        action="CASE_TASK_REVIEWED",
        resource_id=f"case:{case.case_id}/task:{task.task_id}",
        details=f"decision={payload.decision}",
        request=request,
    )
    if task.assigned_to and task.assigned_to != reviewer.user_id:
        send_workflow_notification(
            db,
            user_id=task.assigned_to,
            case_id=case.case_id,
            event_type="approval_decision",
            title=f"Task {payload.decision.title()}: {task.title}",
            message=f"Reviewer {reviewer.name} marked Task #{task.task_id} as {payload.decision}.",
            dedup_key=f"task_dec:{task.task_id}:{payload.decision}:{task.assigned_to}",
        )
    return db.scalar(
        select(CaseTask)
        .options(joinedload(CaseTask.assignee), joinedload(CaseTask.creator))
        .where(CaseTask.task_id == task.task_id)
    )


def add_task_comment(db: Session, *, task_id: int, actor: User, payload: TaskCommentCreateRequest) -> dict[str, Any]:
    task = db.get(CaseTask, task_id)
    if task is None or task.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    case = assert_case_access(db, load_case_or_404(db, task.case_id), actor)
    _assert_can_view_task(db, task, case, actor)

    row = CaseTaskComment(
        task_id=task.task_id,
        author_id=actor.user_id,
        comment_text=payload.comment_text.strip(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "comment_id": row.comment_id,
        "task_id": row.task_id,
        "author_id": row.author_id,
        "author_name": actor.name,
        "comment_text": row.comment_text,
        "created_at": row.created_at,
    }


def list_task_comments(db: Session, *, task_id: int, user: User) -> list[dict[str, Any]]:
    task = db.get(CaseTask, task_id)
    if task is None or task.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    case = assert_case_access(db, load_case_or_404(db, task.case_id), user)
    _assert_can_view_task(db, task, case, user)
    rows = db.scalars(
        select(CaseTaskComment)
        .options(joinedload(CaseTaskComment.author))
        .where(CaseTaskComment.task_id == task.task_id)
        .order_by(CaseTaskComment.comment_id.asc())
    ).all()
    return [
        {
            "comment_id": r.comment_id,
            "task_id": r.task_id,
            "author_id": r.author_id,
            "author_name": r.author.name if r.author else None,
            "comment_text": r.comment_text,
            "created_at": r.created_at,
        }
        for r in rows
    ]


def get_junior_progress_summary(db: Session, *, case_id: int, user: User) -> list[dict[str, Any]]:
    """Summarize task completion & review stats per junior/team member for Senior Advocates."""
    case = assert_case_access(db, load_case_or_404(db, case_id), user, require_manage=True)
    tasks = db.scalars(
        select(CaseTask).where(CaseTask.case_id == case.case_id, CaseTask.is_deleted.is_(False))
    ).all()
    summary: list[dict[str, Any]] = []
    for m in case.members:
        if m.access_status == "revoked":
            continue
        member_tasks = [t for t in tasks if t.assigned_to == m.user_id]
        summary.append(
            {
                "user_id": m.user_id,
                "user_name": m.user.name,
                "case_role": m.role,
                "access_status": m.access_status,
                "total_tasks": len(member_tasks),
                "completed_tasks": sum(1 for t in member_tasks if t.status == "completed"),
                "under_review_tasks": sum(1 for t in member_tasks if t.status == "under_review"),
                "in_progress_tasks": sum(1 for t in member_tasks if t.status in {"assigned", "in_progress"}),
            }
        )
    return summary
