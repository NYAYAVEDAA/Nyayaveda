"""Business logic for Module 4 & Phase 9: Consultation Management, Scheduling, Rescheduling, Assignment & Notifications."""

from datetime import datetime, timedelta, timezone
import json

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit
from app.core.permissions import LAWYER_ROLES, Role
from app.core.rate_limit import check_rate_limit
from app.db.models import Consultation, ConsultationHistory, FirmMember, LawyerProfile, Notification, User
from app.schemas.consultation import (
    ConsultationAssignRequest,
    ConsultationCreateRequest,
    ConsultationFeedbackRequest,
    ConsultationRescheduleRequest,
    ConsultationRespondRequest,
    ConsultationResponse,
)
from app.services.availability_service import assert_no_appointment_conflict
from app.services.case_service import assert_case_access, load_case_or_404
from app.services.notification_service import send_workflow_notification

ALLOWED_LAWYER_TRANSITIONS: dict[str, set[str]] = {
    "requested": {"accepted", "scheduled", "rejected"},
    "accepted": {"scheduled", "completed", "rejected"},
    "scheduled": {"completed", "rejected"},
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc) if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _load_consultation(db: Session, consultation_id: int) -> Consultation:
    consultation = db.scalar(
        select(Consultation)
        .options(
            joinedload(Consultation.public_user),
            joinedload(Consultation.lawyer_profile).joinedload(LawyerProfile.user),
            joinedload(Consultation.assigned_lawyer),
        )
        .where(Consultation.consultation_id == consultation_id)
    )
    if consultation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consultation not found.")
    return consultation


def _is_participant(db: Session, c: Consultation, user: User) -> bool:
    if user.role == Role.ADMIN.value:
        return True
    if c.public_user_id == user.user_id:
        return True
    if c.lawyer_profile.user_id == user.user_id or c.assigned_lawyer_id == user.user_id:
        return True
    return False


def assert_consultation_access(db: Session, consultation_id: int, user: User) -> Consultation:
    c = _load_consultation(db, consultation_id)
    if not _is_participant(db, c, user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: you are not an authorized participant of this consultation.",
        )
    return c


def _record_history(
    db: Session,
    *,
    consultation_id: int,
    action: str,
    from_status: str,
    to_status: str,
    actor_id: int | None,
    notes: str | None = None,
    scheduled_date: datetime | None = None,
) -> ConsultationHistory:
    row = ConsultationHistory(
        consultation_id=consultation_id,
        action=action,
        from_status=from_status,
        to_status=to_status,
        actor_id=actor_id,
        notes=notes[:1000] if notes else None,
        scheduled_date=scheduled_date,
    )
    db.add(row)
    return row


def to_consultation_response(c: Consultation) -> ConsultationResponse:
    ai_sum = None
    if getattr(c, "ai_summary_json", None):
        try:
            ai_sum = json.loads(c.ai_summary_json)
        except Exception:
            ai_sum = None
    return ConsultationResponse(
        consultation_id=c.consultation_id,
        public_user_id=c.public_user_id,
        public_user_name=c.public_user.name,
        public_user_email=c.public_user.email,
        lawyer_id=c.lawyer_id,
        lawyer_name=c.lawyer_profile.user.name,
        lawyer_specialization=c.lawyer_profile.specialization,
        lawyer_location=c.lawyer_profile.location,
        case_id=c.case_id,
        assigned_lawyer_id=c.assigned_lawyer_id,
        assigned_lawyer_name=c.assigned_lawyer.name if c.assigned_lawyer else c.lawyer_profile.user.name,
        consultation_date=c.consultation_date,
        duration_minutes=getattr(c, "duration_minutes", 30) or 30,
        timezone=getattr(c, "timezone", "Asia/Kolkata") or "Asia/Kolkata",
        mode=c.mode,
        detected_domain=c.detected_domain,
        details=c.details,
        status=c.status,
        cancellation_reason=getattr(c, "cancellation_reason", None),
        reschedule_count=getattr(c, "reschedule_count", 0) or 0,
        ai_summary=ai_sum,
        lawyer_response_note=c.lawyer_response_note,
        feedback=c.feedback,
        rating=c.rating,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


def create_consultation(
    db: Session,
    *,
    user: User,
    payload: ConsultationCreateRequest,
    request: Request | None = None,
) -> Consultation:
    check_rate_limit(
        f"consult_req:{user.user_id}",
        max_requests=15,
        window_seconds=300,
        detail="Too many consultation requests in a short window. Please retry shortly.",
    )

    lawyer = db.scalar(
        select(LawyerProfile)
        .options(joinedload(LawyerProfile.user))
        .where(LawyerProfile.lawyer_id == payload.lawyer_id)
    )
    if lawyer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lawyer profile not found.")
    if lawyer.verification_status != "verified" or lawyer.user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Consultations can only be requested with verified, active lawyers.",
        )
    if lawyer.user_id == user.user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot request a consultation with yourself.",
        )

    if payload.case_id is not None:
        assert_case_access(db, load_case_or_404(db, payload.case_id), user)

    if payload.consultation_date is not None:
        assert_no_appointment_conflict(
            db,
            lawyer_id=lawyer.lawyer_id,
            slot_start=payload.consultation_date,
            duration_minutes=payload.duration_minutes,
            enforce_schedule_when_present=True,
        )

    consultation = Consultation(
        public_user_id=user.user_id,
        lawyer_id=lawyer.lawyer_id,
        assigned_lawyer_id=lawyer.user_id,
        case_id=payload.case_id,
        consultation_date=payload.consultation_date,
        duration_minutes=payload.duration_minutes,
        timezone=payload.timezone,
        mode=payload.mode,
        detected_domain=payload.detected_domain.strip() if payload.detected_domain else None,
        details=payload.details.strip(),
        status="requested",
    )
    db.add(consultation)
    db.flush()

    _record_history(
        db,
        consultation_id=consultation.consultation_id,
        action="requested",
        from_status="none",
        to_status="requested",
        actor_id=user.user_id,
        notes=f"Mode={consultation.mode}",
        scheduled_date=consultation.consultation_date,
    )
    db.commit()

    record_audit(
        db,
        user_id=user.user_id,
        action="CONSULTATION_REQUESTED",
        resource_id=consultation.consultation_id,
        details=f"lawyer_id={lawyer.lawyer_id}, mode={consultation.mode}",
        request=request,
    )
    send_workflow_notification(
        db,
        user_id=lawyer.user_id,
        case_id=consultation.case_id,
        event_type="consultation_requested",
        title="New Client Consultation Request",
        message=f"Consultation #{consultation.consultation_id} requested ({consultation.mode}).",
        dedup_key=f"c_req:{consultation.consultation_id}:{lawyer.user_id}",
    )
    return _load_consultation(db, consultation.consultation_id)


def list_user_consultations(
    db: Session,
    *,
    user: User,
    scope: str = "auto",
    status_filter: str | None = None,
) -> list[Consultation]:
    lawyer_profile = db.scalar(select(LawyerProfile).where(LawyerProfile.user_id == user.user_id))

    stmt = select(Consultation).options(
        joinedload(Consultation.public_user),
        joinedload(Consultation.lawyer_profile).joinedload(LawyerProfile.user),
        joinedload(Consultation.assigned_lawyer),
    )

    if scope == "incoming" and lawyer_profile is not None:
        stmt = stmt.where(
            (Consultation.lawyer_id == lawyer_profile.lawyer_id) | (Consultation.assigned_lawyer_id == user.user_id)
        )
    elif scope == "outgoing":
        stmt = stmt.where(Consultation.public_user_id == user.user_id)
    elif lawyer_profile is not None:
        stmt = stmt.where(
            (Consultation.lawyer_id == lawyer_profile.lawyer_id)
            | (Consultation.assigned_lawyer_id == user.user_id)
            | (Consultation.public_user_id == user.user_id)
        )
    else:
        stmt = stmt.where(
            (Consultation.public_user_id == user.user_id) | (Consultation.assigned_lawyer_id == user.user_id)
        )

    if status_filter:
        stmt = stmt.where(Consultation.status == status_filter)

    stmt = stmt.order_by(Consultation.created_at.desc())
    return list(db.scalars(stmt).all())


def get_consultation_detail(db: Session, *, consultation_id: int, user: User) -> Consultation:
    return assert_consultation_access(db, consultation_id, user)


def respond_to_consultation(
    db: Session,
    *,
    lawyer_user: User,
    consultation_id: int,
    payload: ConsultationRespondRequest,
    request: Request | None = None,
) -> Consultation:
    consultation = _load_consultation(db, consultation_id)
    if lawyer_user.user_id not in {consultation.lawyer_profile.user_id, consultation.assigned_lawyer_id} and lawyer_user.role != Role.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the assigned lawyer can respond to this consultation.",
        )

    allowed_next = ALLOWED_LAWYER_TRANSITIONS.get(consultation.status, set())
    if payload.status not in allowed_next:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot transition consultation from '{consultation.status}' to '{payload.status}'.",
        )

    target_date = payload.consultation_date or consultation.consultation_date
    target_duration = payload.duration_minutes or getattr(consultation, "duration_minutes", 30) or 30
    if payload.status in {"accepted", "scheduled"} and target_date is not None:
        assert_no_appointment_conflict(
            db,
            lawyer_id=consultation.lawyer_id,
            slot_start=target_date,
            duration_minutes=target_duration,
            exclude_consultation_id=consultation.consultation_id,
            enforce_schedule_when_present=True,
        )

    old_status = consultation.status
    consultation.status = payload.status
    if payload.consultation_date is not None:
        consultation.consultation_date = payload.consultation_date
    if payload.duration_minutes is not None:
        consultation.duration_minutes = payload.duration_minutes
    if payload.lawyer_response_note is not None:
        consultation.lawyer_response_note = payload.lawyer_response_note.strip()

    _record_history(
        db,
        consultation_id=consultation.consultation_id,
        action=f"status_{payload.status}",
        from_status=old_status,
        to_status=payload.status,
        actor_id=lawyer_user.user_id,
        notes=consultation.lawyer_response_note,
        scheduled_date=consultation.consultation_date,
    )
    db.commit()

    record_audit(
        db,
        user_id=lawyer_user.user_id,
        action="CONSULTATION_STATUS_UPDATED",
        resource_id=consultation.consultation_id,
        details=f"status={consultation.status}",
        request=request,
    )
    ev_type = (
        "consultation_accepted"
        if payload.status == "accepted"
        else ("consultation_rejected" if payload.status == "rejected" else "consultation_scheduled")
    )
    send_workflow_notification(
        db,
        user_id=consultation.public_user_id,
        case_id=consultation.case_id,
        event_type=ev_type,
        title=f"Consultation {payload.status.title()}",
        message=f"Consultation #{consultation.consultation_id} is now '{payload.status}'.",
        dedup_key=f"c_resp:{consultation.consultation_id}:{old_status}->{payload.status}",
    )
    return _load_consultation(db, consultation.consultation_id)


def reschedule_consultation(
    db: Session,
    *,
    user: User,
    consultation_id: int,
    payload: ConsultationRescheduleRequest,
    request: Request | None = None,
) -> Consultation:
    consultation = assert_consultation_access(db, consultation_id, user)
    if consultation.status not in {"requested", "accepted", "scheduled"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot reschedule consultation with status '{consultation.status}'.",
        )

    duration = payload.duration_minutes or consultation.duration_minutes or 30
    assert_no_appointment_conflict(
        db,
        lawyer_id=consultation.lawyer_id,
        slot_start=payload.consultation_date,
        duration_minutes=duration,
        exclude_consultation_id=consultation.consultation_id,
        enforce_schedule_when_present=True,
    )

    old_status = consultation.status
    consultation.consultation_date = payload.consultation_date
    consultation.duration_minutes = duration
    if payload.timezone:
        consultation.timezone = payload.timezone
    if old_status == "accepted":
        consultation.status = "scheduled"
    consultation.reschedule_count = (consultation.reschedule_count or 0) + 1

    _record_history(
        db,
        consultation_id=consultation.consultation_id,
        action="rescheduled",
        from_status=old_status,
        to_status=consultation.status,
        actor_id=user.user_id,
        notes=payload.reason or "Rescheduled",
        scheduled_date=consultation.consultation_date,
    )
    db.commit()

    record_audit(
        db,
        user_id=user.user_id,
        action="CONSULTATION_RESCHEDULED",
        resource_id=consultation.consultation_id,
        details=f"count={consultation.reschedule_count}",
        request=request,
    )
    other_uid = (
        consultation.lawyer_profile.user_id
        if user.user_id == consultation.public_user_id
        else consultation.public_user_id
    )
    send_workflow_notification(
        db,
        user_id=other_uid,
        case_id=consultation.case_id,
        event_type="consultation_rescheduled",
        title="Consultation Rescheduled",
        message=f"Consultation #{consultation.consultation_id} moved to {consultation.consultation_date.isoformat()}.",
        dedup_key=f"c_resched:{consultation.consultation_id}:{consultation.reschedule_count}:{other_uid}",
    )
    return _load_consultation(db, consultation.consultation_id)


def assign_authorized_lawyer(
    db: Session,
    *,
    actor: User,
    consultation_id: int,
    payload: ConsultationAssignRequest,
    request: Request | None = None,
) -> Consultation:
    consultation = _load_consultation(db, consultation_id)
    if actor.role != Role.ADMIN.value and actor.user_id != consultation.lawyer_profile.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the primary lawyer or Admin can reassign a consultation.",
        )

    target = db.get(User, payload.assigned_lawyer_user_id)
    if target is None or target.status != "active" or target.role not in LAWYER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Target user must be an active Advocate, Senior, or Junior lawyer.",
        )
    if actor.role != Role.ADMIN.value and target.user_id != actor.user_id:
        # Check firm membership or senior supervision link if reassigning to junior/peer
        actor_firms = set(
            db.scalars(select(FirmMember.firm_id).where(FirmMember.user_id == actor.user_id, FirmMember.status == "active")).all()
        )
        target_firms = set(
            db.scalars(select(FirmMember.firm_id).where(FirmMember.user_id == target.user_id, FirmMember.status == "active")).all()
        )
        if not (actor_firms & target_firms):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Reassigned advocate must belong to the same active law firm.",
            )

    consultation.assigned_lawyer_id = target.user_id
    _record_history(
        db,
        consultation_id=consultation.consultation_id,
        action="lawyer_assigned",
        from_status=consultation.status,
        to_status=consultation.status,
        actor_id=actor.user_id,
        notes=payload.reason or f"Assigned to {target.name}",
        scheduled_date=consultation.consultation_date,
    )
    db.commit()
    record_audit(
        db,
        user_id=actor.user_id,
        action="CONSULTATION_ASSIGNED",
        resource_id=f"consultation:{consultation.consultation_id}/user:{target.user_id}",
        details=payload.reason or "Authorized firm assignment",
        request=request,
    )
    send_workflow_notification(
        db,
        user_id=target.user_id,
        case_id=consultation.case_id,
        event_type="consultation_requested",
        title="Consultation Assigned to You",
        message=f"Consultation #{consultation.consultation_id} has been assigned to you.",
        dedup_key=f"c_assign:{consultation.consultation_id}:{target.user_id}",
    )
    return _load_consultation(db, consultation.consultation_id)


def cancel_consultation(
    db: Session,
    *,
    user: User,
    consultation_id: int,
    reason: str | None = None,
    request: Request | None = None,
) -> Consultation:
    consultation = _load_consultation(db, consultation_id)
    if user.user_id not in {
        consultation.public_user_id,
        consultation.lawyer_profile.user_id,
        consultation.assigned_lawyer_id,
    } and user.role != Role.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the requester, assigned lawyer, or Admin can cancel this consultation.",
        )
    if consultation.status not in {"requested", "accepted", "scheduled"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel a consultation with status '{consultation.status}'.",
        )

    old_status = consultation.status
    consultation.status = "cancelled"
    consultation.cancellation_reason = (reason or "Cancelled by participant").strip()
    _record_history(
        db,
        consultation_id=consultation.consultation_id,
        action="cancelled",
        from_status=old_status,
        to_status="cancelled",
        actor_id=user.user_id,
        notes=consultation.cancellation_reason,
    )
    db.commit()

    record_audit(
        db,
        user_id=user.user_id,
        action="CONSULTATION_CANCELLED",
        resource_id=consultation.consultation_id,
        details=f"reason={consultation.cancellation_reason}",
        request=request,
    )
    other_uid = (
        consultation.lawyer_profile.user_id
        if user.user_id == consultation.public_user_id
        else consultation.public_user_id
    )
    send_workflow_notification(
        db,
        user_id=other_uid,
        case_id=consultation.case_id,
        event_type="consultation_cancelled",
        title="Consultation Cancelled",
        message=f"Consultation #{consultation.consultation_id} has been cancelled.",
        dedup_key=f"c_cancel:{consultation.consultation_id}:{other_uid}",
    )
    return _load_consultation(db, consultation.consultation_id)


def list_consultation_history(db: Session, *, consultation_id: int, user: User) -> list[dict]:
    assert_consultation_access(db, consultation_id, user)
    rows = db.scalars(
        select(ConsultationHistory)
        .options(joinedload(ConsultationHistory.actor))
        .where(ConsultationHistory.consultation_id == consultation_id)
        .order_by(ConsultationHistory.history_id.desc())
    ).all()
    return [
        {
            "history_id": r.history_id,
            "consultation_id": r.consultation_id,
            "action": r.action,
            "from_status": r.from_status,
            "to_status": r.to_status,
            "actor_id": r.actor_id,
            "actor_name": r.actor.name if r.actor else None,
            "notes": r.notes,
            "scheduled_date": r.scheduled_date,
            "created_at": r.created_at,
        }
        for r in rows
    ]


def dispatch_consultation_reminders(db: Session, *, actor: User) -> dict[str, int]:
    now = _utcnow()
    rows = list_user_consultations(db, user=actor, scope="auto", status_filter="scheduled")
    sent = 0
    for c in rows:
        cd = _as_utc(c.consultation_date)
        if cd and now <= cd <= now + timedelta(hours=24):
            for uid in {c.public_user_id, c.assigned_lawyer_id or c.lawyer_profile.user_id}:
                dkey = f"c_rem:{c.consultation_id}:{cd.strftime('%Y%m%d%H')}:{uid}"
                if db.scalar(select(Notification).where(Notification.dedup_key == dkey)) is not None:
                    continue
                notif = send_workflow_notification(
                    db,
                    user_id=uid,
                    case_id=c.case_id,
                    event_type="consultation_reminder",
                    title="Upcoming Legal Consultation Reminder",
                    message=f"Consultation #{c.consultation_id} is scheduled for {cd.isoformat()}.",
                    dedup_key=dkey,
                )
                if notif and notif.delivery_status == "sent":
                    sent += 1
    return {"consultation_reminders_sent": sent}


def submit_consultation_feedback(
    db: Session,
    *,
    user: User,
    consultation_id: int,
    payload: ConsultationFeedbackRequest,
    request: Request | None = None,
) -> Consultation:
    consultation = _load_consultation(db, consultation_id)
    if consultation.public_user_id != user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the requesting user can leave feedback.",
        )
    if consultation.status not in {"accepted", "scheduled", "completed"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Feedback can only be submitted for accepted, scheduled, or completed consultations.",
        )

    consultation.rating = payload.rating
    consultation.feedback = payload.feedback.strip()
    db.commit()
    db.refresh(consultation)

    record_audit(
        db,
        user_id=user.user_id,
        action="CONSULTATION_FEEDBACK_SUBMITTED",
        resource_id=consultation.consultation_id,
        details=f"rating={payload.rating}",
        request=request,
    )
    return _load_consultation(db, consultation.consultation_id)
