"""API routes for Phase 5: Central Multi-Agent AI Orchestration."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.agents.orchestrator import (
    approve_orchestration,
    cancel_orchestration,
    get_orchestration_detail,
    list_case_orchestrations,
    retry_failed_orchestration,
    start_orchestration,
)
from app.agents.registry import list_registered_agents
from app.core.permissions import Role, require_roles
from app.db.models import User
from app.db.session import get_db
from app.schemas.orchestration import (
    AgentRegistryEntryResponse,
    OrchestrateRequest,
    OrchestrationApproveRequest,
    OrchestrationRunResponse,
)

router = APIRouter(prefix="/orchestrator", tags=["Phase 5: Multi-Agent AI Orchestrator"])


@router.get("/registry", response_model=list[AgentRegistryEntryResponse])
def get_agent_registry(
    _current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
):
    """List registered specialized legal AI agents and their dependencies/policies."""
    return list_registered_agents()


@router.post("/cases/{case_id}/run", response_model=OrchestrationRunResponse, status_code=status.HTTP_201_CREATED)
def orchestrate_case_workflow(
    case_id: int,
    payload: OrchestrateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Plan, coordinate, execute, and validate multi-agent case intelligence workflow."""
    return start_orchestration(db, case_id=case_id, user=current_user, payload=payload, request=request)


@router.get("/cases/{case_id}/runs", response_model=list[OrchestrationRunResponse])
def list_orchestration_history(
    case_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """List ACL-filtered orchestration execution history for a case."""
    return list_case_orchestrations(db, case_id=case_id, user=current_user)


@router.get("/{orchestration_id}", response_model=OrchestrationRunResponse)
def get_orchestration_status(
    orchestration_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return get_orchestration_detail(db, orchestration_id=orchestration_id, user=current_user)


@router.post("/{orchestration_id}/approve", response_model=OrchestrationRunResponse)
def approve_or_reject_orchestration(
    orchestration_id: int,
    payload: OrchestrationApproveRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Approve or reject orchestrated findings and optionally execute pending legal draft."""
    return approve_orchestration(
        db,
        orchestration_id=orchestration_id,
        reviewer=current_user,
        payload=payload,
        request=request,
    )


@router.post("/{orchestration_id}/retry", response_model=OrchestrationRunResponse)
def retry_orchestration(
    orchestration_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Retry only failed tasks from a partially completed or failed orchestration."""
    return retry_failed_orchestration(db, orchestration_id=orchestration_id, user=current_user, request=request)


@router.post("/{orchestration_id}/cancel", response_model=OrchestrationRunResponse)
def cancel_orchestration_endpoint(
    orchestration_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Safely cancel an orchestration run."""
    return cancel_orchestration(db, orchestration_id=orchestration_id, user=current_user, request=request)
