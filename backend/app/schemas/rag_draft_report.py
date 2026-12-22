"""Pydantic schemas for Modules 12 (Notes & RAG), 13 (AI Legal Drafting), and 14 (Case Reports)."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

# --- Module 12: Notes & Permission-Aware RAG ---
NoteVisibility = Literal["private", "shared"]


class NoteAccessFlags(BaseModel):
    can_view: bool = True
    can_edit: bool = False
    can_share: bool = False


class NoteCreateRequest(BaseModel):
    title: str = Field(default="Case Note", min_length=2, max_length=255)
    note_text: str = Field(min_length=3, max_length=50000)
    visibility: NoteVisibility = "private"


class NoteUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    note_text: str | None = Field(default=None, min_length=3, max_length=50000)
    visibility: NoteVisibility | None = None


class NotePermissionSetRequest(BaseModel):
    user_id: int
    can_view: bool = True
    can_edit: bool = False
    can_share: bool = False


class NotePermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    note_permission_id: int
    note_id: int
    user_id: int
    user_name: str
    user_email: EmailStr
    can_view: bool
    can_edit: bool
    can_share: bool
    granted_at: datetime


class NoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    note_id: int
    case_id: int
    owner_id: int
    owner_name: str
    title: str
    note_text: str
    visibility: str
    created_at: datetime
    updated_at: datetime
    my_permissions: NoteAccessFlags


class RAGQueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=3, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=15)


class RAGScopedSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=3, max_length=2000)
    scope: Literal["case", "user", "organization"] = "case"
    case_id: int | None = None
    firm_id: int | None = None
    top_k: int = Field(default=6, ge=1, le=15)


class RAGCitation(BaseModel):
    source_type: Literal["document", "note"]
    source_id: int
    source_name: str
    case_id: int | None = None
    page_no: int = 1
    section_heading: str | None = None
    excerpt: str
    relevance_score: float
    vector_score: float | None = None
    keyword_score: float | None = None


class RAGQueryResponse(BaseModel):
    query: str
    answer: str
    citations: list[RAGCitation] = Field(default_factory=list)
    authorized_sources_count: int
    engine_source: Literal["openrouter_llm", "extractive_rag"]
    uncertainty_notice: str | None = None
    retrieval_mode: str = "hybrid_rrf"


# --- Module 13 & Phase 7 / Phase 2 PLKI: Intelligent Legal Drafting Assistant ---
DraftDocumentType = Literal[
    "Legal Notice",
    "Petition",
    "Counter Affidavit",
    "Affidavit",
    "Bail Application",
    "Regular Bail Petition",
    "Anticipatory Bail Petition",
    "Police Custody Objections",
    "Criminal Petition",
    "Civil Petition",
    "Writ Petition",
    "Appeal Petition",
    "Property Partition Suit",
    "Family Court Petition",
    "Maintenance Petition",
    "Divorce Petition",
    "Child Custody Petition",
    "Interim Application",
    "Consumer Complaint",
    "Injunction Application",
    "Criminal Revision Petition",
    "Discharge Petition",
    "Civil Application",
    "Written Statement",
    "Memorandum of Understanding",
    "Agreement",
    "Case Summary",
    "Legal Opinion",
    "Reply",
    "Custom Document",
]
DraftingMode = Literal[
    "concise",
    "standard_professional",
    "detailed_professional",
    "detailed_advocate",
    "comprehensive_advocate",
    "comprehensive_review",
    "personalized",
]
DraftToolName = Literal[
    "strengthen_argument",
    "expand_paragraph",
    "find_weaknesses",
    "improve_legal_language",
    "check_missing_grounds",
    "generate_counterarguments",
    "validate_citations",
    "explain_draft",
    "regenerate_section",
    "compare_drafts",
]
DraftReviewDecision = Literal["in_review", "changes_requested", "approved", "rejected"]
DraftImproveAction = Literal[
    "improve_clarity",
    "correct_grammar",
    "rewrite_paragraph",
    "improve_structure",
    "simplify_language",
    "expand_with_verified_sources",
    "remove_unsupported_statements",
    "identify_missing_sections",
]


class DraftTemplateResponse(BaseModel):
    template_id: str
    document_type: str
    template_version: str
    jurisdiction: str
    required_sections: list[str]
    optional_sections: list[str]
    required_fields: list[str]
    placeholder_fields: list[str]
    validation_rules: list[str]
    description: str


class DraftSourceReference(BaseModel):
    source_type: str
    source_name: str
    page_no: int = 1
    claim_text: str = ""
    claim_category: Literal[
        "established_fact",
        "record_excerpt",
        "allegation",
        "lawyer_instruction",
        "statutory_proposition",
        "precedent",
    ] = "established_fact"
    verification_status: str = "grounded"


class DraftValidationIssue(BaseModel):
    code: str
    severity: Literal["high", "medium", "low"] = "medium"
    message: str


class DraftValidationReport(BaseModel):
    validation_status: str = "needs_information"
    template_id: str = ""
    template_version: str = "2.0.0"
    jurisdiction: str = "India - General"
    missing_fields: list[str] = Field(default_factory=list)
    missing_sections: list[str] = Field(default_factory=list)
    unresolved_placeholders: list[str] = Field(default_factory=list)
    unverified_citations: list[str] = Field(default_factory=list)
    outdated_provisions: list[str] = Field(default_factory=list)
    citation_checks: list[dict[str, Any]] = Field(default_factory=list)
    contradiction_count: int = 0
    grounded_sources_count: int = 0
    issues: list[DraftValidationIssue] = Field(default_factory=list)
    legal_disclaimer: str = (
        "Automated validation checks completeness and source links only; advocate review is mandatory."
    )


class GroundInput(BaseModel):
    record: str = Field(default="", max_length=300)
    issue: str = Field(default="", max_length=250)
    facts: str = Field(default="", max_length=1200)
    argument: str = Field(default="", max_length=1400)
    consequence: str = Field(default="", max_length=700)


class PetitionBrief(BaseModel):
    layout: Literal["advocate", "structured"] = "advocate"
    client_position: Literal["auto", "first", "second"] = "auto"
    court: str = Field(default="", max_length=300)
    reference: str = Field(default="", max_length=300)
    first_role: str = Field(default="", max_length=300)
    second_role: str = Field(default="", max_length=300)
    filing_for: str = Field(default="", max_length=300)
    heading: str = Field(default="", max_length=300)
    subtitle: str = Field(default="", max_length=300)
    deponent: str = Field(default="", max_length=300)
    verification: str = Field(default="", max_length=3500)
    accused_numbers: str = Field(default="", max_length=300)
    alternatives: str = Field(default="", max_length=3500)
    counsel: str = Field(default="", max_length=300)
    date: str = Field(default="", max_length=300)
    place: str = Field(default="", max_length=300)
    applicant: str = Field(default="", max_length=2500)
    respondent: str = Field(default="", max_length=2500)
    challenged_action: str = Field(default="", max_length=800)
    jurisdiction_basis: str = Field(default="", max_length=1200)
    history: str = Field(default="", max_length=2000)
    grounds: list[GroundInput] = Field(default_factory=list, max_length=20)
    relief: str = Field(default="", max_length=1500)
    interim: str = Field(default="", max_length=750)
    urgency: str = Field(default="", max_length=900)
    bail_status: str = Field(default="", max_length=800)
    undertakings: str = Field(default="", max_length=800)


class KnowledgeOptions(BaseModel):
    use_personal_knowledge: bool = True
    use_previous_cases: bool = True
    use_shared_chamber: bool = True
    use_verified_knowledge: bool = True
    allow_external_research: bool = False
    use_approved_templates: bool = True
    approved_ref_ids: list[int] | None = None
    style_id: int | None = None


class DraftGenerateRequest(BaseModel):
    brief: PetitionBrief = Field(default_factory=PetitionBrief)
    document_type: DraftDocumentType
    language: str = Field(default="English", min_length=2, max_length=80)
    instructions: str | None = Field(default=None, max_length=6000)
    jurisdiction: str | None = Field(default=None, max_length=160)
    custom_sections: list[str] | None = None
    drafting_mode: DraftingMode = "detailed_professional"
    knowledge_options: KnowledgeOptions = Field(default_factory=KnowledgeOptions)


class DraftUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=255)
    draft_content: str = Field(min_length=20, max_length=100000)
    submit_for_review: bool = False
    change_summary: str | None = Field(default=None, max_length=255)


class DraftImproveRequest(BaseModel):
    action: DraftImproveAction
    target_paragraph: str | None = Field(default=None, max_length=5000)
    instructions: str | None = Field(default=None, max_length=1500)


class DraftReviewRequest(BaseModel):
    review_status: DraftReviewDecision
    review_notes: str | None = Field(default=None, max_length=2000)


class DraftVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version_id: int
    draft_id: int
    case_id: int
    document_type: str
    version_number: int
    title: str
    draft_content: str
    created_by: int | None = None
    modified_by: int | None = None
    review_status: str
    approval_status: str
    approved_by: int | None = None
    approved_at: datetime | None = None
    parent_version_id: int | None = None
    change_summary: str
    validation_report: DraftValidationReport | None = None
    source_references: list[DraftSourceReference] = Field(default_factory=list)
    created_at: datetime
    modified_at: datetime


class DraftCompareResponse(BaseModel):
    draft_id: int
    from_version: int
    to_version: int
    added_lines: int
    removed_lines: int
    similarity_ratio: float
    unified_diff: str
    missing_sections_added_or_remaining: list[str] = Field(default_factory=list)


class DraftToolRequest(BaseModel):
    tool: DraftToolName
    selected_text: str | None = Field(default=None, max_length=15000)
    target_section: str | None = Field(default=None, max_length=255)
    instructions: str | None = Field(default=None, max_length=2000)
    language: str = Field(default="English", min_length=2, max_length=80)
    compare_text: str | None = Field(default=None, max_length=100000)


class DraftToolResponse(BaseModel):
    tool: DraftToolName
    original_text: str
    suggested_text: str
    explanation: str
    supporting_sources: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    engine_source: str


class DraftQualityCheck(BaseModel):
    id: str
    label: str
    passed: bool
    severity: Literal["high", "medium", "low"]
    message: str
    jump_token: str = ""


class DraftQualityResponse(BaseModel):
    draft_id: int
    version_number: int
    checks: list[DraftQualityCheck] = Field(default_factory=list)
    passed_count: int
    total_checks: int
    structural_readiness_pct: int
    disclaimer: str


class DraftAutosaveRequest(BaseModel):
    draft_content: str = Field(min_length=1, max_length=100000)
    base_version_number: int = Field(default=1, ge=1)
    expected_revision_seq: int | None = Field(default=None, ge=0)
    change_summary: str = Field(default="Working autosave", max_length=255)
    force_overwrite: bool = False


class DraftAutosaveResponse(BaseModel):
    autosave_id: int
    draft_id: int
    case_id: int
    owner_id: int
    base_version_number: int
    revision_seq: int
    draft_content: str
    change_summary: str
    updated_at: datetime


class AIDraftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    draft_id: int
    case_id: int
    created_by: int | None = None
    creator_name: str | None = None
    document_type: str
    language: str
    jurisdiction: str = "India - General"
    template_version: str = "2.0.0"
    current_version: int = 1
    title: str
    draft_content: str
    verification_flags: list[str] = Field(default_factory=list)
    validation_status: str = "needs_information"
    validation_report: DraftValidationReport | None = None
    source_references: list[DraftSourceReference] = Field(default_factory=list)
    clarification_questions: list[str] = Field(default_factory=list)
    review_status: str
    approved_by: int | None = None
    approver_name: str | None = None
    approved_at: datetime | None = None
    review_notes: str | None = None
    created_at: datetime
    updated_at: datetime


# --- Module 14: Case Preparation & Reporting ---
class CaseReportReviewRequest(BaseModel):
    report_status: Literal["reviewed", "approved"]
    review_notes: str | None = Field(default=None, max_length=2000)


class CaseReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    report_id: int
    case_id: int
    generated_by: int | None = None
    generator_name: str | None = None
    analysis_summary: str
    research_summary: str
    evidence_summary: str
    issue_summary: str
    ai_insights: str
    report_status: str
    reviewed_by: int | None = None
    reviewer_name: str | None = None
    review_notes: str | None = None
    created_at: datetime
    updated_at: datetime
