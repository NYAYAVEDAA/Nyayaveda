"""API routes for Modules 8–11: Multi-Agent Case Intelligence Orchestration."""

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.case_understanding_agent import execute_case_understanding
from app.agents.evidence_mapper_agent import execute_evidence_mapping
from app.agents.gap_contradiction_agent import execute_gap_and_similarity_analysis
from app.agents.legal_research_agent import execute_legal_research
from app.agents.llm_helper import is_user_authorized_for_run, review_ai_run, to_agent_run_detail
from app.core.permissions import Role, require_roles
from app.db.models import AIRun, User
from app.db.session import get_db
from app.schemas.case_understanding import AIRunResponse
from app.schemas.intelligence import AIRunReviewRequest, AgentRunDetailResponse, AgentRunRequest
from app.services.case_service import assert_case_access, load_case_or_404

router = APIRouter(prefix="/agents", tags=["Modules 8-11: Multi-Agent Case Intelligence"])


@router.post(
    "/cases/{case_id}/understand",
    response_model=AIRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_case_understanding_agent(
    case_id: int,
    request: Request,
    payload: AgentRunRequest | None = None,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return execute_case_understanding(
        db,
        case_id=case_id,
        user=current_user,
        focus_instructions=payload.focus_instructions if payload else None,
        request=request,
    )


@router.post(
    "/cases/{case_id}/research",
    response_model=AgentRunDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_legal_research_agent(
    case_id: int,
    request: Request,
    payload: AgentRunRequest | None = None,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return execute_legal_research(
        db,
        case_id=case_id,
        user=current_user,
        focus_instructions=payload.focus_instructions if payload else None,
        request=request,
    )


@router.post(
    "/cases/{case_id}/evidence-map",
    response_model=AgentRunDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_evidence_mapper_agent(
    case_id: int,
    request: Request,
    payload: AgentRunRequest | None = None,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return execute_evidence_mapping(
        db,
        case_id=case_id,
        user=current_user,
        focus_instructions=payload.focus_instructions if payload else None,
        request=request,
    )


@router.post(
    "/cases/{case_id}/gap-analysis",
    response_model=AgentRunDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_gap_contradiction_agent(
    case_id: int,
    request: Request,
    payload: AgentRunRequest | None = None,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return execute_gap_and_similarity_analysis(
        db,
        case_id=case_id,
        user=current_user,
        focus_instructions=payload.focus_instructions if payload else None,
        request=request,
    )


@router.post(
    "/cases/{case_id}/run-pipeline",
    response_model=list[AgentRunDetailResponse],
    status_code=status.HTTP_201_CREATED,
)
def run_full_case_intelligence_pipeline(
    case_id: int,
    request: Request,
    payload: AgentRunRequest | None = None,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Orchestrate Modules 8 -> 9 -> 10 -> 11 sequentially over authorized case documents."""
    focus = payload.focus_instructions if payload else None
    r8 = execute_case_understanding(
        db, case_id=case_id, user=current_user, focus_instructions=focus, request=request
    )
    r9 = execute_legal_research(
        db, case_id=case_id, user=current_user, focus_instructions=focus, request=request
    )
    r10 = execute_evidence_mapping(
        db, case_id=case_id, user=current_user, focus_instructions=focus, request=request
    )
    r11 = execute_gap_and_similarity_analysis(
        db, case_id=case_id, user=current_user, focus_instructions=focus, request=request
    )
    # Return full generic detail payloads
    r8_detail = AgentRunDetailResponse(
        run_id=r8.run_id,
        case_id=r8.case_id,
        triggered_by=r8.triggered_by,
        agent=r8.agent,
        agent_name=r8.agent_name,
        output_summary=r8.output_summary,
        status=r8.status,
        created_at=r8.created_at,
        parsed_output=r8.parsed_output.model_dump() if r8.parsed_output else None,
    )
    return [r8_detail, r9, r10, r11]


@router.get("/cases/{case_id}/runs", response_model=list[AgentRunDetailResponse])
def get_case_ai_runs(
    case_id: int,
    agent: str | None = Query(default=None),
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    case = assert_case_access(db, load_case_or_404(db, case_id), current_user)
    stmt = select(AIRun).where(AIRun.case_id == case.case_id).order_by(AIRun.run_id.desc())
    if agent:
        stmt = stmt.where(AIRun.agent == agent)
    runs = db.scalars(stmt).all()
    return [
        to_agent_run_detail(r)
        for r in runs
        if is_user_authorized_for_run(db, r, case, current_user)
    ]


@router.post("/runs/{run_id}/review", response_model=AgentRunDetailResponse)
def review_agent_run(
    run_id: int,
    payload: AIRunReviewRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Human-in-the-loop lawyer verification or correction of an AI run output."""
    return review_ai_run(
        db,
        run_id=run_id,
        reviewer=current_user,
        review_status=payload.review_status,
        corrected_output=payload.corrected_output,
        review_notes=payload.review_notes,
        request=request,
    )
