"""Phase 9 Service: Lawyer Availability Windows, Blackout Dates, Timezone Slots & Conflict Detection."""

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.permissions import LAWYER_ROLES, Role
from app.db.models import Consultation, LawyerAvailability, LawyerBlackoutDate, LawyerProfile, User
from app.schemas.consultation import AvailabilityCreateRequest, AvailabilitySlotItem, BlackoutDateCreateRequest


def _as_utc(dt: datetime) -> datetime:
    return dt.astimezone(timezone.utc) if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _get_zone(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name or "Asia/Kolkata")
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid timezone '{tz_name}'.") from exc


def _resolve_lawyer_profile(db: Session, lawyer_user: User) -> LawyerProfile:
    lp = db.scalar(select(LawyerProfile).where(LawyerProfile.user_id == lawyer_user.user_id))
    if lp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lawyer profile required before managing consultation availability.",
        )
    return lp


def add_availability_window(
    db: Session,
    *,
    lawyer_user: User,
    payload: AvailabilityCreateRequest,
    request: Request | None = None,
) -> LawyerAvailability:
    if lawyer_user.role not in LAWYER_ROLES and lawyer_user.role != Role.ADMIN.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only verified lawyers can set availability.")
    _get_zone(payload.timezone)

    sh, sm = map(int, payload.start_time.split(":"))
    eh, em = map(int, payload.end_time.split(":"))
    if (sh, sm) >= (eh, em) or sh > 23 or eh > 23 or sm > 59 or em > 59:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid start/end time window.")

    lp = _resolve_lawyer_profile(db, lawyer_user)
    existing = db.scalar(
        select(LawyerAvailability).where(
            LawyerAvailability.lawyer_id == lp.lawyer_id,
            LawyerAvailability.day_of_week == payload.day_of_week,
            LawyerAvailability.start_time == payload.start_time,
            LawyerAvailability.end_time == payload.end_time,
        )
    )
    if existing is not None:
        existing.slot_duration_minutes = payload.slot_duration_minutes
        existing.timezone = payload.timezone
        existing.is_active = True
        row = existing
    else:
        row = LawyerAvailability(
            lawyer_id=lp.lawyer_id,
            day_of_week=payload.day_of_week,
            start_time=payload.start_time,
            end_time=payload.end_time,
            slot_duration_minutes=payload.slot_duration_minutes,
            timezone=payload.timezone,
            is_active=True,
        )
        db.add(row)
    db.commit()
    db.refresh(row)

    record_audit(
        db,
        user_id=lawyer_user.user_id,
        action="LAWYER_AVAILABILITY_UPDATED",
        resource_id=f"lawyer:{lp.lawyer_id}/avail:{row.availability_id}",
        details=f"dow={row.day_of_week}, {row.start_time}-{row.end_time}, tz={row.timezone}",
        request=request,
    )
    return row


def add_blackout_date(
    db: Session,
    *,
    lawyer_user: User,
    payload: BlackoutDateCreateRequest,
    request: Request | None = None,
) -> LawyerBlackoutDate:
    lp = _resolve_lawyer_profile(db, lawyer_user)
    existing = db.scalar(
        select(LawyerBlackoutDate).where(
            LawyerBlackoutDate.lawyer_id == lp.lawyer_id,
            LawyerBlackoutDate.unavailable_date == payload.unavailable_date,
        )
    )
    if existing is not None:
        existing.reason = payload.reason
        row = existing
    else:
        row = LawyerBlackoutDate(
            lawyer_id=lp.lawyer_id,
            unavailable_date=payload.unavailable_date,
            reason=payload.reason.strip() if payload.reason else None,
        )
        db.add(row)
    db.commit()
    db.refresh(row)
    record_audit(
        db,
        user_id=lawyer_user.user_id,
        action="LAWYER_BLACKOUT_ADDED",
        resource_id=f"lawyer:{lp.lawyer_id}/blackout:{row.unavailable_date}",
        details=row.reason or "Unavailable date marked",
        request=request,
    )
    return row


def list_lawyer_availability(db: Session, *, lawyer_id: int) -> tuple[list[LawyerAvailability], list[LawyerBlackoutDate]]:
    avails = list(
        db.scalars(
            select(LawyerAvailability)
            .where(LawyerAvailability.lawyer_id == lawyer_id, LawyerAvailability.is_active.is_(True))
            .order_by(LawyerAvailability.day_of_week.asc(), LawyerAvailability.start_time.asc())
        ).all()
    )
    blackouts = list(
        db.scalars(
            select(LawyerBlackoutDate)
            .where(LawyerBlackoutDate.lawyer_id == lawyer_id)
            .order_by(LawyerBlackoutDate.unavailable_date.asc())
        ).all()
    )
    return avails, blackouts


def assert_no_appointment_conflict(
    db: Session,
    *,
    lawyer_id: int,
    slot_start: datetime,
    duration_minutes: int = 30,
    exclude_consultation_id: int | None = None,
    enforce_schedule_when_present: bool = True,
) -> None:
    """Verify no blackout date, outside-schedule slot, or overlapping confirmed/scheduled booking exists."""
    start_utc = _as_utc(slot_start)
    end_utc = start_utc + timedelta(minutes=max(15, duration_minutes))

    avails, blackouts = list_lawyer_availability(db, lawyer_id=lawyer_id)
    tz_name = avails[0].timezone if avails else "Asia/Kolkata"
    tz = _get_zone(tz_name)
    local_start = start_utc.astimezone(tz)
    local_end = end_utc.astimezone(tz)
    local_date_str = local_start.strftime("%Y-%m-%d")

    if any(b.unavailable_date == local_date_str for b in blackouts):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Lawyer is unavailable on blackout date {local_date_str}.",
        )

    if enforce_schedule_when_present and avails:
        dow = local_start.weekday()
        day_windows = [a for a in avails if a.day_of_week == dow]
        if not day_windows:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Lawyer has no configured availability on this day of the week.",
            )
        fits_window = False
        ls_time = local_start.time().replace(tzinfo=None)
        le_time = local_end.time().replace(tzinfo=None)
        for w in day_windows:
            sh, sm = map(int, w.start_time.split(":"))
            eh, em = map(int, w.end_time.split(":"))
            if ls_time >= time(sh, sm) and le_time <= time(eh, em) and local_start.date() == local_end.date():
                fits_window = True
                break
        if not fits_window:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Requested time falls outside the lawyer's configured consultation hours.",
            )

    existing_bookings = db.scalars(
        select(Consultation).where(
            Consultation.lawyer_id == lawyer_id,
            Consultation.status.in_(["accepted", "scheduled"]),
            Consultation.consultation_date.is_not(None),
        )
    ).all()
    for booking in existing_bookings:
        if exclude_consultation_id is not None and booking.consultation_id == exclude_consultation_id:
            continue
        b_start = _as_utc(booking.consultation_date)
        b_end = b_start + timedelta(minutes=max(15, getattr(booking, "duration_minutes", 30) or 30))
        if start_utc < b_end and end_utc > b_start:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Double booking conflict with existing Consultation #{booking.consultation_id}.",
            )


def compute_available_slots(db: Session, *, lawyer_id: int, target_date: str) -> dict:
    try:
        day_date = datetime.strptime(target_date, "%Y-%m-%d").date()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="target_date must be YYYY-MM-DD.") from exc

    avails, blackouts = list_lawyer_availability(db, lawyer_id=lawyer_id)
    tz_name = avails[0].timezone if avails else "Asia/Kolkata"
    if any(b.unavailable_date == target_date for b in blackouts):
        return {"lawyer_id": lawyer_id, "target_date": target_date, "timezone": tz_name, "is_blackout": True, "slots": []}

    tz = _get_zone(tz_name)
    dow = day_date.weekday()
    windows = [a for a in avails if a.day_of_week == dow]
    slots: list[AvailabilitySlotItem] = []

    for w in windows:
        sh, sm = map(int, w.start_time.split(":"))
        eh, em = map(int, w.end_time.split(":"))
        cursor = datetime.combine(day_date, time(sh, sm), tzinfo=tz)
        end_dt = datetime.combine(day_date, time(eh, em), tzinfo=tz)
        dur = max(15, w.slot_duration_minutes)
        while cursor + timedelta(minutes=dur) <= end_dt:
            slot_end = cursor + timedelta(minutes=dur)
            try:
                assert_no_appointment_conflict(
                    db,
                    lawyer_id=lawyer_id,
                    slot_start=cursor.astimezone(timezone.utc),
                    duration_minutes=dur,
                    enforce_schedule_when_present=False,
                )
                slots.append(
                    AvailabilitySlotItem(
                        start_utc=cursor.astimezone(timezone.utc),
                        end_utc=slot_end.astimezone(timezone.utc),
                        local_label=f"{cursor.strftime('%H:%M')} - {slot_end.strftime('%H:%M')} ({tz_name})",
                        timezone=tz_name,
                    )
                )
            except HTTPException:
                pass
            cursor = slot_end

    return {"lawyer_id": lawyer_id, "target_date": target_date, "timezone": tz_name, "is_blackout": False, "slots": slots}
