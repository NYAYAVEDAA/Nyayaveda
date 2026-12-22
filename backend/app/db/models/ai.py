"""AI_RUNS SQLAlchemy model for Module 8+ Agent Executions (Table 4.12)."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AIRun(Base):
    """AI_RUNS table (Table 4.12) — tracks specialized AI agent executions per case."""

    __tablename__ = "ai_runs"

    run_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    triggered_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    agent: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    agent_name: Mapped[str] = mapped_column(String(120), nullable=False)
    input_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="completed")
    review_status: Mapped[str] = mapped_column(String(40), nullable=False, default="unverified")
    reviewed_output_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    triggered_user = relationship("User", foreign_keys=[triggered_by])
    reviewer = relationship("User", foreign_keys=[reviewed_by])


class AIDraft(Base):
    """AI_DRAFTS table (Table 4.15) — AI-generated legal drafts with Phase 7 templates, validation & versioning."""

    __tablename__ = "ai_drafts"

    draft_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    document_type: Mapped[str] = mapped_column(String(120), nullable=False)
    language: Mapped[str] = mapped_column(String(80), nullable=False, default="English")
    jurisdiction: Mapped[str] = mapped_column(String(160), nullable=False, default="India - General")
    template_version: Mapped[str] = mapped_column(String(40), nullable=False, default="2.0.0")
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    draft_content: Mapped[str] = mapped_column(Text, nullable=False)
    verification_flags: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    validation_status: Mapped[str] = mapped_column(String(60), nullable=False, default="needs_information")
    validation_report_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    source_references_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    clarification_questions_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    review_status: Mapped[str] = mapped_column(String(60), nullable=False, default="draft_generated")
    approved_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    creator = relationship("User", foreign_keys=[created_by])
    approver = relationship("User", foreign_keys=[approved_by])


class DraftVersion(Base):
    """DRAFT_VERSIONS table — immutable version history & approval snapshots for Phase 7 legal drafting."""

    __tablename__ = "draft_versions"
    __table_args__ = (
        Index("ix_draft_versions_draft_num", "draft_id", "version_number"),
    )

    version_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    draft_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("ai_drafts.draft_id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(String(120), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    draft_content: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    modified_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    review_status: Mapped[str] = mapped_column(String(60), nullable=False, default="draft_generated")
    approval_status: Mapped[str] = mapped_column(String(60), nullable=False, default="unverified")
    approved_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    parent_version_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("draft_versions.version_id", ondelete="SET NULL"), nullable=True
    )
    change_summary: Mapped[str] = mapped_column(String(255), nullable=False, default="Initial AI draft generated")
    validation_report_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    source_references_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    modified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    creator = relationship("User", foreign_keys=[created_by])
    modifier = relationship("User", foreign_keys=[modified_by])
    approver = relationship("User", foreign_keys=[approved_by])


class DraftAutosave(Base):
    """DRAFT_AUTOSAVES table — encrypted per-user working copy kept strictly separate from approved DraftVersions."""

    __tablename__ = "draft_autosaves"
    __table_args__ = (
        UniqueConstraint("draft_id", "owner_id", name="uq_draft_autosave_draft_owner"),
        Index("ix_draft_autosaves_case_owner", "case_id", "owner_id"),
    )

    autosave_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    draft_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("ai_drafts.draft_id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    base_version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    encrypted_content: Mapped[str] = mapped_column(Text, nullable=False)
    change_summary: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    revision_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class CaseReport(Base):
    """CASE_REPORTS table (Table 4.16) — compiled structured case preparation dossier."""

    __tablename__ = "case_reports"

    report_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    generated_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    analysis_summary: Mapped[str] = mapped_column(Text, nullable=False)
    research_summary: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_summary: Mapped[str] = mapped_column(Text, nullable=False)
    issue_summary: Mapped[str] = mapped_column(Text, nullable=False)
    ai_insights: Mapped[str] = mapped_column(Text, nullable=False)
    source_doc_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    report_status: Mapped[str] = mapped_column(String(60), nullable=False, default="generated")
    reviewed_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    generator = relationship("User", foreign_keys=[generated_by])
    reviewer = relationship("User", foreign_keys=[reviewed_by])


class OrchestrationRun(Base):
    """ORCHESTRATION_RUNS table — tracks Phase 5 central multi-agent plans, state, validation & human approval."""

    __tablename__ = "orchestration_runs"
    __table_args__ = (
        Index("ix_orchestration_case_status", "case_id", "status"),
    )

    orchestration_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    requested_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    user_request: Mapped[str] = mapped_column(Text, nullable=False)
    detected_intent: Mapped[str] = mapped_column(String(120), nullable=False, default="full_analysis")
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending")
    execution_plan_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    shared_context_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    validation_report_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    consolidated_output_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_status: Mapped[str] = mapped_column(String(40), nullable=False, default="unverified")
    approved_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    requester = relationship("User", foreign_keys=[requested_by])
    approver = relationship("User", foreign_keys=[approved_by])
