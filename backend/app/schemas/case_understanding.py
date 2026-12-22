"""Pydantic schemas for Module 8 & Phase 4: Case Understanding, Facts, Timeline & Document Intelligence."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ExtractedParty(BaseModel):
    name: str
    role: str


class TimelineEvent(BaseModel):
    date: str
    iso_date: str | None = None
    event: str
    event_category: str = "general"
    source_document: str = "Case Record"
    page_no: int = 1
    status: Literal["consistent", "date_conflict", "unverified"] = "unverified"


class TimelineGapItem(BaseModel):
    before_date: str
    after_date: str
    gap_days: int
    description: str


class ExtractedFact(BaseModel):
    statement: str
    fact_type: Literal[
        "documented_fact",
        "party_claim",
        "allegation",
        "disputed_fact",
        "supporting_statement",
    ] = "documented_fact"
    party: str | None = None
    source_document: str = "Case Record"
    page_no: int = 1


class MissingInfoItem(BaseModel):
    missing_item: str
    reason: str
    documents_examined: list[str] = Field(default_factory=list)


class DocumentIntelligenceSummary(BaseModel):
    document_id: int
    file_name: str
    detected_type: str
    document_title: str | None = None
    language: str
    ocr_uncertain: bool = False
    entities: dict[str, Any] = Field(default_factory=dict)


class LegalIssueItem(BaseModel):
    issue: str
    legal_domain: str
    priority: Literal["high", "medium", "low"] = "medium"


class CaseUnderstandingOutput(BaseModel):
    executive_summary: str
    parties: list[ExtractedParty] = Field(default_factory=list)
    timeline: list[TimelineEvent] = Field(default_factory=list)
    timeline_gaps: list[TimelineGapItem] = Field(default_factory=list)
    key_facts: list[str] = Field(default_factory=list)
    structured_facts: list[ExtractedFact] = Field(default_factory=list)
    structured_entities: dict[str, Any] = Field(default_factory=dict)
    document_profiles: list[DocumentIntelligenceSummary] = Field(default_factory=list)
    missing_information: list[MissingInfoItem] = Field(default_factory=list)
    legal_issues: list[LegalIssueItem] = Field(default_factory=list)
    legal_questions: list[str] = Field(default_factory=list)
    review_status: Literal["unverified", "verified", "corrected", "rejected"] = "unverified"
    engine_source: Literal["openrouter_llm", "deterministic_nlp"]
    authorized_doc_count: int = 0
    authorized_doc_names: list[str] = Field(default_factory=list)


class CaseUnderstandingRunRequest(BaseModel):
    focus_instructions: str | None = Field(default=None, max_length=1000)


class AIRunResponse(BaseModel):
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
    parsed_output: CaseUnderstandingOutput | None = None
    reviewed_output: dict[str, Any] | None = None
