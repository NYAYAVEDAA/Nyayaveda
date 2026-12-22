"""API routes for Phase 11: Performance Metrics, Job Queue Monitoring & Dispatch."""

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.metrics import get_metrics_snapshot
from app.core.permissions import Role, require_roles
from app.db.models import BackgroundJob, User
from app.db.session import get_db
from app.services.job_queue_service import enqueue_job, process_pending_jobs
from app.services.llm_router import check_models_health, get_router_telemetry_snapshot

router = APIRouter(prefix="/system", tags=["Phase 11: Observability & Background Jobs"])


class EnqueueJobRequest(BaseModel):
    job_type: str = Field(min_length=3, max_length=80)
    dedup_key: str | None = Field(default=None, max_length=180)
    max_attempts: int = Field(default=3, ge=1, le=10)
    payload: dict = Field(default_factory=dict)


@router.get("/metrics")
def system_metrics(
    _admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    queued = len(db.scalars(select(BackgroundJob.job_id).where(BackgroundJob.status == "queued")).all())
    failed = len(db.scalars(select(BackgroundJob.job_id).where(BackgroundJob.status == "failed")).all())
    snap = get_metrics_snapshot()
    snap["background_jobs"] = {"queued": queued, "failed": failed}
    snap["model_routing"] = get_router_telemetry_snapshot(limit=30)
    return snap


@router.get("/models/health")
def system_models_health(
    live: bool = Query(default=False, description="When true, execute lightweight synthetic inference probes."),
    _admin_user: User = Depends(require_roles(Role.ADMIN)),
):
    """Inspect configured multi-model eligibility, cooldowns, and optional live availability."""
    return check_models_health(live_probe=live)


@router.post("/jobs", status_code=status.HTTP_201_CREATED)
def create_background_job(
    payload: EnqueueJobRequest,
    admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    job = enqueue_job(
        db,
        job_type=payload.job_type,
        payload=payload.payload,
        dedup_key=payload.dedup_key,
        actor_id=admin_user.user_id,
        max_attempts=payload.max_attempts,
    )
    return {
        "job_id": job.job_id,
        "job_type": job.job_type,
        "status": job.status,
        "dedup_key": job.dedup_key,
        "attempts": job.attempts,
    }


@router.post("/jobs/process")
def run_background_jobs(
    limit: int = Query(default=20, ge=1, le=100),
    admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return process_pending_jobs(db, limit=limit, actor_id=admin_user.user_id)


@router.get("/jobs")
def list_background_jobs(
    _admin_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(BackgroundJob).order_by(BackgroundJob.job_id.desc()).limit(50)).all()
    return [
        {
            "job_id": r.job_id,
            "job_type": r.job_type,
            "status": r.status,
            "attempts": r.attempts,
            "max_attempts": r.max_attempts,
            "last_error": r.last_error,
            "result_summary": r.result_summary,
            "created_at": r.created_at,
        }
        for r in rows
    ]
