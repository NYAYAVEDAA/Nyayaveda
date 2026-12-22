"""Pydantic schemas for Phase 8: Case Lifecycle, Hearings, Deadlines, Tasks, Timeline, Client CRM, Notifications & AI Workflow."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.case import CasePriorityLiteral, CaseStatusLiteral

DateConfirmationLiteral = Literal["confirmed", "proposed", "ai_extracted"]
HearingStatusLiteral = Literal["scheduled", "rescheduled", "completed", "adjourned", "cancelled"]
DeadlineTypeLiteral = Literal[
    "filing",
    "document_submission",
    "court_ordered",
    "internal_review",
    "client_response",
    "custom",
]
DeadlineStatusLiteral = Literal["pending", "completed", "overdue", "cancelled"]
TaskStatusLiteral = Literal[
    "pending",
    "assigned",
    "in_progress",
    "under_review",
    "completed",
    "rejected",
    "cancelled",
]


# --- Case Lifecycle ---
class CaseTransitionRequest(BaseModel):
    to_status: CaseStatusLiteral
    reason: str | None = Field(default=None, max_length=500)


class CaseLifecycleActionRequest(BaseModel):
    reason: str = Field(default="Authorized counsel action", min_length=2, max_length=500)


class CaseStatusHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    history_id: int
    case_id: int
    from_status: str
    to_status: str
    reason: str | None = None
    changed_by: int | None = None
    actor_name: str | None = None
    changed_at: datetime


# --- Court Hearings ---
class HearingCreateRequest(BaseModel):
    court_name: str = Field(min_length=2, max_length=255)
    court_location: str | None = Field(default=None, max_length=255)
    court_case_number: str | None = Field(default=None, max_length=120)
    hearing_date: datetime
    date_confirmation_status: DateConfirmationLiteral = "confirmed"
    hearing_type: str = Field(default="Arguments", max_length=80)
    purpose: str = Field(min_length=3, max_length=1500)
    assigned_advocate_id: int | None = None
    supporting_doc_ids: list[int] = Field(default_factory=list)
    prep_checklist: list[str] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=3000)


class HearingUpdateRequest(BaseModel):
    hearing_date: datetime | None = None
    date_confirmation_status: DateConfirmationLiteral | None = None
    status: HearingStatusLiteral | None = None
    court_name: str | None = Field(default=None, max_length=255)
    court_location: str | None = Field(default=None, max_length=255)
    assigned_advocate_id: int | None = None
    notes: str | None = Field(default=None, max_length=3000)
    outcome: str | None = Field(default=None, max_length=3000)
    next_hearing_date: datetime | None = None
    next_hearing_confirmation_status: DateConfirmationLiteral | None = None
    prep_checklist: list[str] | None = None
    reschedule_reason: str | None = Field(default=None, max_length=500)


class HearingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    hearing_id: int
    case_id: int
    case_title: str | None = None
    court_name: str
    court_location: str | None = None
    court_case_number: str | None = None
    hearing_date: datetime
    date_confirmation_status: str
    confirmed_by: int | None = None
    confirmed_at: datetime | None = None
    hearing_type: str
    purpose: str
    assigned_advocate_id: int | None = None
    assigned_advocate_name: str | None = None
    status: str
    notes: str | None = None
    outcome: str | None = None
    next_hearing_date: datetime | None = None
    next_hearing_confirmation_status: str | None = None
    supporting_doc_ids: list[int] = Field(default_factory=list)
    prep_checklist: list[str] = Field(default_factory=list)
    reminder_sent: bool = False
    created_at: datetime
    updated_at: datetime


# --- Deadlines & Reminders ---
class DeadlineCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    deadline_type: DeadlineTypeLiteral = "filing"
    description: str | None = Field(default=None, max_length=2000)
    due_at: datetime
    assigned_user_id: int | None = None
    priority: CasePriorityLiteral = "high"
    statutory_source: str | None = Field(default=None, max_length=255)
    requires_lawyer_confirmation: bool = False
    reminder_hours_before: int = Field(default=24, ge=1, le=720)
    escalation_role: str = Field(default="senior", max_length=40)


class DeadlineUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    due_at: datetime | None = None
    priority: CasePriorityLiteral | None = None
    status: DeadlineStatusLiteral | None = None
    assigned_user_id: int | None = None
    description: str | None = Field(default=None, max_length=2000)


class DeadlineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    deadline_id: int
    case_id: int
    title: str
    deadline_type: str
    description: str | None = None
    due_at: datetime
    assigned_user_id: int | None = None
    assigned_user_name: str | None = None
    priority: str
    status: str
    statutory_source: str | None = None
    requires_lawyer_confirmation: bool
    confirmed_by: int | None = None
    confirmed_at: datetime | None = None
    reminder_hours_before: int
    reminder_status: str
    escalation_role: str
    escalated: bool
    completed_at: datetime | None = None
    created_at: datetime


# --- Task Assignment & Review ---
class TaskCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    instructions: str | None = Field(default=None, max_length=3000)
    priority: CasePriorityLiteral = "medium"
    assigned_to: int | None = None
    due_at: datetime | None = None
    attached_doc_ids: list[int] = Field(default_factory=list)


class TaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    status: Literal["pending", "assigned", "in_progress", "under_review", "cancelled"] | None = None
    priority: CasePriorityLiteral | None = None
    assigned_to: int | None = None
    instructions: str | None = Field(default=None, max_length=3000)
    due_at: datetime | None = None


class TaskReviewRequest(BaseModel):
    decision: Literal["completed", "rejected"]
    review_notes: str | None = Field(default=None, max_length=2000)


class TaskCommentCreateRequest(BaseModel):
    comment_text: str = Field(min_length=2, max_length=3000)


class TaskCommentResponse(BaseModel):
    comment_id: int
    task_id: int
    author_id: int | None = None
    author_name: str | None = None
    comment_text: str
    created_at: datetime


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_id: int
    case_id: int
    title: str
    description: str | None = None
    instructions: str | None = None
    priority: str
    status: str
    assigned_to: int | None = None
    assignee_name: str | None = None
    created_by: int | None = None
    creator_name: str | None = None
    reviewed_by: int | None = None
    review_notes: str | None = None
    due_at: datetime | None = None
    attached_doc_ids: list[int] = Field(default_factory=list)
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


# --- Activity Timeline ---
class CaseActivityResponse(BaseModel):
    activity_id: int
    case_id: int
    event_type: str
    actor_id: int | None = None
    actor_name: str | None = None
    related_record_type: str | None = None
    related_record_id: str | None = None
    description: str
    visibility: str
    created_at: datetime


# --- Client CRM ---
class ClientCreateRequest(BaseModel):
    firm_id: int | None = None
    full_name: str = Field(min_length=2, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=60)
    organization: str | None = Field(default=None, max_length=255)
    communication_preference: Literal["email", "phone", "in_person", "portal"] = "email"
    notes: str | None = Field(default=None, max_length=4000)


class ClientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    client_id: int
    firm_id: int | None = None
    owner_id: int
    full_name: str
    email: EmailStr | None = None
    phone: str | None = None
    organization: str | None = None
    communication_preference: str
    notes: str | None = None
    linked_case_count: int = 0
    created_at: datetime


class CaseClientLinkRequest(BaseModel):
    client_id: int
    consultation_id: int | None = None
    contact_name: str | None = Field(default=None, max_length=255)
    contact_email: EmailStr | None = None
    contact_phone: str | None = Field(default=None, max_length=60)
    communication_preference: Literal["email", "phone", "in_person", "portal"] = "email"
    instructions: str | None = Field(default=None, max_length=3000)


class CaseClientLinkResponse(BaseModel):
    link_id: int
    case_id: int
    client_id: int
    client_name: str
    consultation_id: int | None = None
    contact_name: str | None = None
    contact_email: EmailStr | None = None
    contact_phone: str | None = None
    communication_preference: str
    instructions: str | None = None
    created_at: datetime


# --- Notifications ---
class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    notification_id: int
    user_id: int
    case_id: int | None = None
    event_type: str
    title: str
    message: str
    delivery_channel: str
    delivery_status: str
    failure_reason: str | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class NotificationPreferenceUpdateRequest(BaseModel):
    email_enabled: bool = True
    in_app_enabled: bool = True
    hearing_reminders: bool = True
    deadline_reminders: bool = True
    task_updates: bool = True
    approval_alerts: bool = True


class NotificationPreferenceResponse(NotificationPreferenceUpdateRequest):
    user_id: int


# --- Dashboard & AI Workflow ---
class DashboardSummaryResponse(BaseModel):
    total_cases: int
    active_cases: int
    pending_cases: int
    closed_cases: int
    upcoming_hearings_count: int
    overdue_tasks_count: int
    pending_approvals_count: int
    cases: list[dict[str, Any]]
    upcoming_hearings: list[HearingResponse]
    overdue_tasks: list[TaskResponse]
    recent_documents: list[dict[str, Any]]
    recent_drafts: list[dict[str, Any]]
    recent_reports: list[dict[str, Any]]


class SuggestedTaskItem(BaseModel):
    title: str
    priority: CasePriorityLiteral = "medium"
    rationale: str
    source_reference: str
    requires_human_confirmation: bool = True


class ConfirmSuggestedTaskRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    priority: CasePriorityLiteral = "medium"
    assigned_to: int | None = None
    instructions: str | None = None
    due_at: datetime | None = None


class AIWorkflowAssistantResponse(BaseModel):
    case_id: int
    readiness_status: str
    case_progress_summary: str
    hearing_prep_checklist: list[str]
    missing_documents: list[str]
    pending_tasks_summary: str
    upcoming_deadlines_summary: str
    activity_summary: str
    suggested_followup_tasks: list[SuggestedTaskItem]
    source_references: list[str]
    disclaimer: str = (
        "AI workflow recommendations require authorized counsel confirmation before creating official tasks, deadlines, or status transitions."
    )
