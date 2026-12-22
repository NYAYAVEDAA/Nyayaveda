"""Pydantic schemas for Phase 5: Multi-Agent AI Orchestration, Planning, Validation & Approval."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

OrchestrationStatus = Literal[
    "pending",
    "planning",
    "running",
    "waiting_for_review",
    "completed",
    "partially_completed",
    "failed",
    "cancelled",
]

TaskStatus = Literal[
    "pending",
    "running",
    "completed",
    "failed",
    "skipped",
    "waiting_for_approval",
    "cancelled",
]


class AgentRegistryEntryResponse(BaseModel):
    agent_key: str
    agent_name: str
    description: str
    supported_tasks: list[str]
    dependencies: list[str]
    required_roles: list[str]
    requires_human_approval_gate: bool
    timeout_seconds: float
    max_retries: int


class PlannedTask(BaseModel):
    task_id: str
    agent_key: str
    agent_name: str
    purpose: str
    depends_on: list[str] = Field(default_factory=list)
    status: TaskStatus = "pending"
    attempts: int = 0
    run_id: int | None = None
    draft_id: int | None = None
    duration_ms: int | None = None
    error: str | None = None


class SharedCaseContext(BaseModel):
    case_id: int
    user_id: int
    authorized_doc_ids: list[int] = Field(default_factory=list)
    authorized_doc_names: list[str] = Field(default_factory=list)
    rag_citations: list[dict[str, Any]] = Field(default_factory=list)
    extracted_facts: list[Any] = Field(default_factory=list)
    chronology: list[Any] = Field(default_factory=list)
    legal_issues: list[Any] = Field(default_factory=list)
    evidence_findings: list[Any] = Field(default_factory=list)
    contradictions: list[Any] = Field(default_factory=list)
    research_findings: dict[str, Any] | None = None
    reviewed_run_ids: list[int] = Field(default_factory=list)
    draft_id: int | None = None


class OutputValidationReport(BaseModel):
    is_valid: bool = True
    missing_outputs: list[str] = Field(default_factory=list)
    unsupported_claims: list[str] = Field(default_factory=list)
    conflicting_findings: list[str] = Field(default_factory=list)
    document_refs_verified: bool = True
    page_refs_verified: bool = True
    uncertainty_notes: list[str] = Field(default_factory=list)
    verified_findings: list[str] = Field(default_factory=list)
    unverified_findings: list[str] = Field(default_factory=list)


class OrchestrateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_text: str = Field(min_length=4, max_length=2000)
    document_type: str = Field(default="Bail Application", max_length=120)
    language: str = Field(default="English", max_length=80)
    require_approval_before_draft: bool = True


class OrchestrationApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]
    review_notes: str | None = Field(default=None, max_length=2000)
    execute_pending_draft: bool = True


class OrchestrationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    orchestration_id: int
    case_id: int
    requested_by: int | None = None
    user_request: str
    detected_intent: str
    status: OrchestrationStatus
    review_status: str
    approved_by: int | None = None
    approved_at: datetime | None = None
    review_notes: str | None = None
    error_summary: str | None = None
    execution_plan: list[PlannedTask] = Field(default_factory=list)
    shared_context: SharedCaseContext | None = None
    validation_report: OutputValidationReport | None = None
    consolidated_output: dict[str, Any] | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
