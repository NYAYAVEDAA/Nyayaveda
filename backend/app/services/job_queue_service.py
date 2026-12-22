"""Phase 11 Reliable Background Job Queue: Deduplication, Retries, Failure Tracking & Graceful Shutdown."""

from datetime import datetime, timedelta, timezone
import json
import logging
from threading import Event
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.db.models import BackgroundJob, User
from app.services.consultation_service import dispatch_consultation_reminders
from app.services.hearing_deadline_task_service import dispatch_due_reminders

logger = logging.getLogger(__name__)
_SHUTDOWN_EVENT = Event()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def request_worker_shutdown() -> None:
    """Signal graceful stop for any in-flight background worker batch."""
    _SHUTDOWN_EVENT.set()


def reset_worker_shutdown() -> None:
    _SHUTDOWN_EVENT.clear()


def enqueue_job(
    db: Session,
    *,
    job_type: str,
    payload: dict[str, Any] | None = None,
    dedup_key: str | None = None,
    actor_id: int | None = None,
    max_attempts: int = 3,
) -> BackgroundJob:
    """Enqueue a deduplicated background job safely."""
    if dedup_key:
        existing = db.scalar(select(BackgroundJob).where(BackgroundJob.dedup_key == dedup_key))
        if existing is not None:
            return existing

    job = BackgroundJob(
        job_type=job_type,
        dedup_key=dedup_key,
        payload_json=json.dumps(payload or {}),
        status="queued",
        max_attempts=max(1, max_attempts),
        created_by=actor_id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def _execute_job_row(db: Session, job: BackgroundJob) -> str:
    payload = json.loads(job.payload_json or "{}")
    actor = db.get(User, job.created_by) if job.created_by else None
    if actor is None:
        actor = db.scalars(select(User).order_by(User.user_id.asc())).first()

    if job.job_type == "dispatch_workflow_reminders":
        if actor is None:
            return "no_actor_skipped"
        res = dispatch_due_reminders(db, actor=actor)
        return json.dumps(res)

    if job.job_type == "dispatch_consultation_reminders":
        if actor is None:
            return "no_actor_skipped"
        res = dispatch_consultation_reminders(db, actor=actor)
        return json.dumps(res)

    if job.job_type == "noop_health_job":
        if payload.get("force_fail"):
            raise RuntimeError("Simulated background job failure")
        return "ok"

    raise ValueError(f"Unsupported background job_type: {job.job_type}")


def process_pending_jobs(db: Session, *, limit: int = 20, actor_id: int | None = None) -> dict[str, int]:
    """Process due queued jobs with retry backoff and graceful shutdown support."""
    reset_worker_shutdown()
    now = _utcnow()
    rows = db.scalars(
        select(BackgroundJob)
        .where(BackgroundJob.status == "queued", BackgroundJob.scheduled_for <= now)
        .order_by(BackgroundJob.job_id.asc())
        .limit(limit)
    ).all()

    completed = 0
    retried = 0
    failed = 0
    for job in rows:
        if _SHUTDOWN_EVENT.is_set():
            break
        # Claim exactly once even when another process read the same queue.
        claim = db.execute(
            update(BackgroundJob)
            .where(BackgroundJob.job_id == job.job_id,
                   BackgroundJob.status == "queued",
                   BackgroundJob.scheduled_for <= now)
            .values(status="running", started_at=_utcnow(),
                    attempts=BackgroundJob.attempts + 1)
            .execution_options(synchronize_session=False)
        )
        if claim.rowcount != 1:
            db.rollback()
            continue
        db.commit()
        db.refresh(job)

        try:
            summary = _execute_job_row(db, job)
            job.status = "completed"
            job.result_summary = summary
            job.last_error = None
            job.completed_at = _utcnow()
            completed += 1
        except Exception as exc:
            db.rollback()
            err = f"{type(exc).__name__}: {str(exc)[:240]}"
            job.last_error = err
            if job.attempts < job.max_attempts:
                job.status = "queued"
                job.scheduled_for = _utcnow() + timedelta(seconds=min(60, 5 * job.attempts))
                retried += 1
            else:
                job.status = "failed"
                job.completed_at = _utcnow()
                failed += 1
                logger.error("Background job %s (%s) permanently failed: %s", job.job_id, job.job_type, err)
        db.commit()

    if actor_id and (completed or retried or failed):
        record_audit(
            db,
            user_id=actor_id,
            action="BACKGROUND_JOBS_PROCESSED",
            resource_id="background_jobs",
            details=f"completed={completed}, retried={retried}, failed={failed}",
        )
    return {"completed": completed, "retried": retried, "failed": failed}
