"""Phase 8 SQLAlchemy models: Case Lifecycle History, Hearings, Deadlines, Tasks, Activities, Client CRM & Notifications."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ClientProfile(Base):
    """CLIENT_PROFILES table — normalized client records supporting multiple cases & encrypted notes."""

    __tablename__ = "client_profiles"

    client_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    firm_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("firms.firm_id", ondelete="SET NULL"), nullable=True, index=True
    )
    owner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(60), nullable=True)
    organization: Mapped[str | None] = mapped_column(String(255), nullable=True)
    communication_preference: Mapped[str] = mapped_column(String(40), nullable=False, default="email")
    encrypted_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    owner = relationship("User", foreign_keys=[owner_id])


class CaseClientLink(Base):
    """CASE_CLIENT_LINKS table — case-specific client contacts, preferences, consultations & instructions."""

    __tablename__ = "case_client_links"
    __table_args__ = (
        UniqueConstraint("case_id", "client_id", name="uq_case_client_link"),
    )

    link_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    client_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("client_profiles.client_id", ondelete="CASCADE"), nullable=False, index=True
    )
    consultation_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("consultations.consultation_id", ondelete="SET NULL"), nullable=True
    )
    contact_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(60), nullable=True)
    communication_preference: Mapped[str] = mapped_column(String(40), nullable=False, default="email")
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class CaseStatusHistory(Base):
    """CASE_STATUS_HISTORY table — tracks authorized human-confirmed case lifecycle transitions."""

    __tablename__ = "case_status_history"
    __table_args__ = (
        Index("ix_case_status_hist_case", "case_id", "changed_at"),
    )

    history_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[str] = mapped_column(String(50), nullable=False)
    to_status: Mapped[str] = mapped_column(String(50), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    actor = relationship("User", foreign_keys=[changed_by])


class CourtHearing(Base):
    """COURT_HEARINGS table — scheduled/rescheduled/completed court appearances distinguishing confirmed vs AI/proposed dates."""

    __tablename__ = "court_hearings"
    __table_args__ = (
        Index("ix_court_hearings_case_date", "case_id", "hearing_date"),
    )

    hearing_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    court_name: Mapped[str] = mapped_column(String(255), nullable=False)
    court_location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    court_case_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    hearing_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    date_confirmation_status: Mapped[str] = mapped_column(String(30), nullable=False, default="confirmed")
    confirmed_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    hearing_type: Mapped[str] = mapped_column(String(80), nullable=False, default="Arguments")
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    assigned_advocate_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="scheduled")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    outcome: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_hearing_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_hearing_confirmation_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    supporting_doc_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    prep_checklist_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    reminder_sent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    assigned_advocate = relationship("User", foreign_keys=[assigned_advocate_id])


class CaseDeadline(Base):
    """CASE_DEADLINES table — filing/court/review/client deadlines with statutory provenance and confirmation."""

    __tablename__ = "case_deadlines"
    __table_args__ = (
        Index("ix_case_deadlines_case_due", "case_id", "due_at"),
    )

    deadline_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    deadline_type: Mapped[str] = mapped_column(String(60), nullable=False, default="filing")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    assigned_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="high")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    statutory_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    requires_lawyer_confirmation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    confirmed_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reminder_hours_before: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    reminder_status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    escalation_role: Mapped[str] = mapped_column(String(40), nullable=False, default="senior")
    escalated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    assigned_user = relationship("User", foreign_keys=[assigned_user_id])


class CaseTask(Base):
    """CASE_TASKS table — permission-aware legal tasks with review/approval workflow."""

    __tablename__ = "case_tasks"
    __table_args__ = (
        Index("ix_case_tasks_case_status", "case_id", "status"),
    )

    task_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    assigned_to: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attached_doc_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    assignee = relationship("User", foreign_keys=[assigned_to])
    creator = relationship("User", foreign_keys=[created_by])
    reviewer = relationship("User", foreign_keys=[reviewed_by])


class CaseTaskComment(Base):
    """CASE_TASK_COMMENTS table — collaborative notes on assigned case tasks."""

    __tablename__ = "case_task_comments"

    comment_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("case_tasks.task_id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    comment_text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    author = relationship("User", foreign_keys=[author_id])


class CaseActivity(Base):
    """CASE_ACTIVITIES table — unified permission-aware case activity timeline."""

    __tablename__ = "case_activities"
    __table_args__ = (
        Index("ix_case_activities_case_created", "case_id", "created_at"),
    )

    activity_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    actor_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    related_record_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    related_record_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    visibility: Mapped[str] = mapped_column(String(40), nullable=False, default="all_members")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    actor = relationship("User", foreign_keys=[actor_id])


class Notification(Base):
    """NOTIFICATIONS table — deduplicated, secure multi-channel user workflow alerts."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_read", "user_id", "is_read", "created_at"),
    )

    notification_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=True, index=True
    )
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    dedup_key: Mapped[str | None] = mapped_column(String(180), nullable=True, unique=True)
    delivery_channel: Mapped[str] = mapped_column(String(30), nullable=False, default="both")
    delivery_status: Mapped[str] = mapped_column(String(30), nullable=False, default="sent")
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class NotificationPreference(Base):
    """NOTIFICATION_PREFERENCES table — per-user email and category alert settings."""

    __tablename__ = "notification_preferences"

    preference_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, unique=True
    )
    email_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    hearing_reminders: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    deadline_reminders: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    task_updates: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    approval_alerts: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
