"""Formal Agent Registry for NYAYAVEDA Phase 5 Orchestration."""

from dataclasses import dataclass
from typing import Any, Callable

from pydantic import BaseModel

from app.agents import (
    case_understanding_agent,
    evidence_mapper_agent,
    gap_contradiction_agent,
    legal_drafting_agent,
    legal_research_agent,
)
from app.core.config import get_settings
from app.core.permissions import LAWYER_ROLES, Role
from app.schemas.case_understanding import CaseUnderstandingOutput, CaseUnderstandingRunRequest
from app.schemas.intelligence import (
    AgentRunRequest,
    EvidenceMappingOutput,
    GapContradictionOutput,
    LegalResearchOutput,
)
from app.schemas.orchestration import AgentRegistryEntryResponse
from app.schemas.rag_draft_report import AIDraftResponse, DraftGenerateRequest


@dataclass(frozen=True)
class AgentDefinition:
    agent_key: str
    agent_name: str
    description: str
    supported_tasks: tuple[str, ...]
    input_schema: type[BaseModel]
    output_schema: type[BaseModel]
    dependencies: tuple[str, ...]
    required_roles: frozenset[str]
    requires_human_approval_gate: bool
    executor: Callable[..., dict[str, Any]]


def _exec_case_understanding(db, *, case_id: int, user, focus_instructions: str | None, **_kw) -> dict[str, Any]:
    res = case_understanding_agent.execute_case_understanding(
        db, case_id=case_id, user=user, focus_instructions=focus_instructions
    )
    return {
        "run_id": res.run_id,
        "draft_id": None,
        "parsed_output": res.parsed_output.model_dump() if res.parsed_output else {},
        "review_status": res.review_status,
    }


def _exec_evidence_mapping(db, *, case_id: int, user, focus_instructions: str | None, **_kw) -> dict[str, Any]:
    res = evidence_mapper_agent.execute_evidence_mapping(
        db, case_id=case_id, user=user, focus_instructions=focus_instructions
    )
    return {
        "run_id": res.run_id,
        "draft_id": None,
        "parsed_output": res.parsed_output or {},
        "review_status": res.review_status,
    }


def _exec_gap_contradiction(db, *, case_id: int, user, focus_instructions: str | None, **_kw) -> dict[str, Any]:
    res = gap_contradiction_agent.execute_gap_and_similarity_analysis(
        db, case_id=case_id, user=user, focus_instructions=focus_instructions
    )
    return {
        "run_id": res.run_id,
        "draft_id": None,
        "parsed_output": res.parsed_output or {},
        "review_status": res.review_status,
    }


def _exec_legal_research(db, *, case_id: int, user, focus_instructions: str | None, **_kw) -> dict[str, Any]:
    res = legal_research_agent.execute_legal_research(
        db, case_id=case_id, user=user, focus_instructions=focus_instructions
    )
    return {
        "run_id": res.run_id,
        "draft_id": None,
        "parsed_output": res.parsed_output or {},
        "review_status": res.review_status,
    }


def _exec_legal_drafting(
    db,
    *,
    case_id: int,
    user,
    focus_instructions: str | None,
    document_type: str = "Bail Application",
    language: str = "English",
    **_kw,
) -> dict[str, Any]:
    valid_types = {
        "Legal Notice",
        "Petition",
        "Counter Affidavit",
        "Affidavit",
        "Bail Application",
        "Police Custody Objections",
        "Civil Application",
        "Written Statement",
        "Memorandum of Understanding",
        "Agreement",
        "Case Summary",
        "Legal Opinion",
        "Reply",
        "Custom Document",
    }
    doc_type = document_type if document_type in valid_types else "Petition"
    payload = DraftGenerateRequest(
        document_type=doc_type,
        language=language or "English",
        instructions=focus_instructions,
    )
    draft = legal_drafting_agent.generate_ai_draft(db, case_id=case_id, user=user, payload=payload)
    resp = legal_drafting_agent.to_draft_response(draft)
    return {
        "run_id": None,
        "draft_id": draft.draft_id,
        "parsed_output": resp.model_dump(mode="json"),
        "review_status": draft.review_status,
    }


_LAWYER_AND_ADMIN = frozenset(LAWYER_ROLES | {Role.ADMIN.value})

AGENT_REGISTRY: dict[str, AgentDefinition] = {
    "case_understanding": AgentDefinition(
        agent_key="case_understanding",
        agent_name="CaseUnderstandingAgent",
        description="Classifies legal documents, extracts parties, facts, chronology, timeline gaps, and legal issues.",
        supported_tasks=(
            "understand_case",
            "extract_facts",
            "extract_parties",
            "build_timeline",
            "identify_issues",
        ),
        input_schema=CaseUnderstandingRunRequest,
        output_schema=CaseUnderstandingOutput,
        dependencies=(),
        required_roles=_LAWYER_AND_ADMIN,
        requires_human_approval_gate=False,
        executor=_exec_case_understanding,
    ),
    "evidence_mapping": AgentDefinition(
        agent_key="evidence_mapping",
        agent_name="EvidenceMapperAgent",
        description="Maps documentary evidence to facts/issues, evaluates strength/stance, and flags review needs.",
        supported_tasks=("map_evidence", "analyze_evidence", "detect_missing_evidence"),
        input_schema=AgentRunRequest,
        output_schema=EvidenceMappingOutput,
        dependencies=("case_understanding",),
        required_roles=_LAWYER_AND_ADMIN,
        requires_human_approval_gate=False,
        executor=_exec_evidence_mapping,
    ),
    "gap_contradiction": AgentDefinition(
        agent_key="gap_contradiction",
        agent_name="GapContradictionAgent",
        description="Detects cross-document contradictions, missing evidence gaps, and comparative case insights.",
        supported_tasks=("detect_contradictions", "gap_analysis", "compare_cases"),
        input_schema=AgentRunRequest,
        output_schema=GapContradictionOutput,
        dependencies=("case_understanding",),
        required_roles=_LAWYER_AND_ADMIN,
        requires_human_approval_gate=False,
        executor=_exec_gap_contradiction,
    ),
    "legal_research": AgentDefinition(
        agent_key="legal_research",
        agent_name="LegalResearchAgent",
        description="Identifies applicable Indian statutes, sections, and relevant precedents grounded in authorized case context.",
        supported_tasks=("legal_research", "find_statutes", "find_precedents"),
        input_schema=AgentRunRequest,
        output_schema=LegalResearchOutput,
        dependencies=("case_understanding",),
        required_roles=_LAWYER_AND_ADMIN,
        requires_human_approval_gate=False,
        executor=_exec_legal_research,
    ),
    "legal_drafting": AgentDefinition(
        agent_key="legal_drafting",
        agent_name="LegalDraftingAgent",
        description="Generates first-draft petitions, bail applications, legal notices, affidavits, or summaries requiring advocate approval.",
        supported_tasks=("draft_document", "prepare_petition", "prepare_notice", "prepare_bail"),
        input_schema=DraftGenerateRequest,
        output_schema=AIDraftResponse,
        dependencies=("case_understanding", "legal_research"),
        required_roles=_LAWYER_AND_ADMIN,
        requires_human_approval_gate=True,
        executor=_exec_legal_drafting,
    ),
}


def get_agent_definition(agent_key: str) -> AgentDefinition:
    if agent_key not in AGENT_REGISTRY:
        raise KeyError(f"Unregistered agent: {agent_key}")
    return AGENT_REGISTRY[agent_key]


def list_registered_agents() -> list[AgentRegistryEntryResponse]:
    settings = get_settings()
    return [
        AgentRegistryEntryResponse(
            agent_key=defn.agent_key,
            agent_name=defn.agent_name,
            description=defn.description,
            supported_tasks=list(defn.supported_tasks),
            dependencies=list(defn.dependencies),
            required_roles=sorted(defn.required_roles),
            requires_human_approval_gate=defn.requires_human_approval_gate,
            timeout_seconds=settings.ORCHESTRATOR_TASK_TIMEOUT_SECONDS,
            max_retries=settings.ORCHESTRATOR_MAX_RETRIES,
        )
        for defn in AGENT_REGISTRY.values()
    ]
