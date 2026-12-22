"""Pydantic schemas for Modules 9, 10, and 11 (Research, Evidence Mapping, Gap/Similarity Analysis)."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


# --- Module 9: Legal & Precedent Research ---
class ApplicableLawItem(BaseModel):
    statute: str
    section: str
    relevance: str


class PrecedentCaseItem(BaseModel):
    case_title: str
    citation: str
    court: str
    legal_principle: str
    applicability: str


class LegalResearchOutput(BaseModel):
    research_summary: str
    applicable_laws: list[ApplicableLawItem] = Field(default_factory=list)
    precedents: list[PrecedentCaseItem] = Field(default_factory=list)
    recommended_arguments: list[str] = Field(default_factory=list)
    verification_disclaimer: str = (
        "AI-assisted legal research must be independently verified against official reporters by a qualified advocate."
    )
    engine_source: Literal["openrouter_llm", "deterministic_nlp"]
    authorized_doc_count: int = 0


# --- Module 10: Evidence Mapping & Case Analysis ---
class EvidenceMatrixEntry(BaseModel):
    title: str
    evidence_type: str
    source_document: str
    document_id: int | None = None
    page_no: int = 1
    linked_fact: str
    linked_issue: str
    strength: Literal["strong", "moderate", "weak", "corroborative"] = "moderate"
    stance: Literal["supporting", "contradictory", "requires_review"] = "supporting"
    admissibility_notes: str
    legal_admissibility_disclaimer: str = (
        "Requires qualified advocate and judicial verification; AI does not determine legal admissibility."
    )


class EvidenceMappingOutput(BaseModel):
    mapping_summary: str
    evidence_matrix: list[EvidenceMatrixEntry] = Field(default_factory=list)
    unmapped_issues: list[str] = Field(default_factory=list)
    supporting_evidence_count: int = 0
    contradictory_evidence_count: int = 0
    missing_evidence: list[str] = Field(default_factory=list)
    review_required_items: list[str] = Field(default_factory=list)
    engine_source: Literal["openrouter_llm", "deterministic_nlp"]
    authorized_doc_count: int = 0


class EvidenceItemCreateRequest(BaseModel):
    document_id: int | None = None
    title: str = Field(min_length=2, max_length=255)
    evidence_type: str = Field(default="Documentary", max_length=100)
    description: str = Field(min_length=5, max_length=3000)
    linked_fact: str | None = Field(default=None, max_length=1000)
    linked_issue: str | None = Field(default=None, max_length=1000)
    strength: Literal["strong", "moderate", "weak", "corroborative"] = "moderate"


class EvidenceItemUpdateRequest(BaseModel):
    status: Literal["pending_review", "verified", "needs_corroboration", "inadmissible"] | None = None
    strength: Literal["strong", "moderate", "weak", "corroborative"] | None = None
    linked_fact: str | None = Field(default=None, max_length=1000)
    linked_issue: str | None = Field(default=None, max_length=1000)


class EvidenceItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    evidence_id: int
    case_id: int
    document_id: int | None = None
    document_name: str | None = None
    created_by: int | None = None
    title: str
    evidence_type: str
    description: str
    linked_fact: str | None = None
    linked_issue: str | None = None
    strength: str
    status: str
    uploaded_at: datetime


# --- Module 11: Similarity, Gap & Contradiction Analysis ---
class SimilarCaseComparison(BaseModel):
    case_reference: str
    title: str
    source: Literal["workspace_case", "precedent_pattern"]
    similarity_score: int = Field(ge=0, le=100)
    similarities: list[str] = Field(default_factory=list)
    differences: list[str] = Field(default_factory=list)
    strategic_takeaway: str


class InformationGapItem(BaseModel):
    gap_area: str
    missing_item: str
    severity: Literal["high", "medium", "low"] = "medium"
    recommended_action: str
    reason: str = ""
    documents_examined: list[str] = Field(default_factory=list)
    review_questions: list[str] = Field(default_factory=list)


class ContradictionItem(BaseModel):
    topic: str
    source_a: str
    page_a: int = 1
    statement_a: str
    source_b: str
    page_b: int = 1
    statement_b: str
    conflict_explanation: str = ""
    confidence: Literal["high", "medium", "low"] = "medium"
    is_genuine_conflict: bool = True
    verification_status: Literal["unverified", "confirmed", "rejected"] = "unverified"
    severity: Literal["high", "medium", "low"] = "medium"
    verification_note: str


class GapContradictionOutput(BaseModel):
    analysis_summary: str
    similar_cases: list[SimilarCaseComparison] = Field(default_factory=list)
    information_gaps: list[InformationGapItem] = Field(default_factory=list)
    contradictions: list[ContradictionItem] = Field(default_factory=list)
    engine_source: Literal["openrouter_llm", "deterministic_nlp"]
    authorized_doc_count: int = 0


# --- Shared Agent Request & Generic Run Response ---
class AgentRunRequest(BaseModel):
    focus_instructions: str | None = Field(default=None, max_length=1000)


class AgentRunDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    run_id: int
    case_id: int
    triggered_by: int | None = None
    agent: str
    agent_name: str
    output_summary: str | None = None
    status: str
    review_status: str = "unverified"
    reviewed_by: int | None = None
    reviewed_at: datetime | None = None
    review_notes: str | None = None
    created_at: datetime
    parsed_output: dict[str, Any] | None = None
    reviewed_output: dict[str, Any] | None = None


class AIRunReviewRequest(BaseModel):
    review_status: Literal["verified", "corrected", "rejected"]
    corrected_output: dict[str, Any] | None = None
    review_notes: str | None = Field(default=None, max_length=2000)
