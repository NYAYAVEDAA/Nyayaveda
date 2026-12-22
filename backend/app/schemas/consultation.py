"""Pydantic schemas for Module 4 & Phase 9: Lawyer-Client Consultations, Availability, Messaging & AI Assistant."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ConsultationMode = Literal["online", "in_person"]
LawyerConsultationAction = Literal["accepted", "scheduled", "rejected", "completed"]


class ConsultationCreateRequest(BaseModel):
    lawyer_id: int
    case_id: int | None = None
    mode: ConsultationMode = "online"
    consultation_date: datetime | None = None
    duration_minutes: int = Field(default=30, ge=15, le=180)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)
    detected_domain: str | None = Field(default=None, max_length=120)
    details: str = Field(min_length=10, max_length=4000)


class ConsultationRespondRequest(BaseModel):
    status: LawyerConsultationAction
    consultation_date: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=15, le=180)
    lawyer_response_note: str | None = Field(default=None, max_length=1000)


class ConsultationRescheduleRequest(BaseModel):
    consultation_date: datetime
    duration_minutes: int | None = Field(default=None, ge=15, le=180)
    timezone: str | None = Field(default=None, max_length=64)
    reason: str | None = Field(default=None, max_length=500)


class ConsultationCancelRequest(BaseModel):
    reason: str = Field(default="Cancelled by participant", min_length=2, max_length=500)


class ConsultationAssignRequest(BaseModel):
    assigned_lawyer_user_id: int
    reason: str | None = Field(default=None, max_length=500)


class ConsultationFeedbackRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    feedback: str = Field(min_length=3, max_length=2000)


class AIConsultationSummaryResponse(BaseModel):
    consultation_id: int
    problem_summary: str
    extracted_facts: list[str] = Field(default_factory=list)
    extracted_dates: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    suggested_questions: list[str] = Field(default_factory=list)
    preliminary_brief: str
    relevant_documents: list[str] = Field(default_factory=list)
    is_suggestion_only: bool = True
    disclaimer: str = (
        "AI-generated consultation suggestions only — not verified legal conclusions. "
        "Lawyer must verify facts, dates, and conflict checks independently."
    )


class ConsultationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    consultation_id: int
    public_user_id: int
    public_user_name: str
    public_user_email: str
    lawyer_id: int
    lawyer_name: str
    lawyer_specialization: str
    lawyer_location: str
    case_id: int | None = None
    assigned_lawyer_id: int | None = None
    assigned_lawyer_name: str | None = None
    consultation_date: datetime | None = None
    duration_minutes: int = 30
    timezone: str = "Asia/Kolkata"
    mode: str
    detected_domain: str | None = None
    details: str
    status: str
    cancellation_reason: str | None = None
    reschedule_count: int = 0
    ai_summary: dict[str, Any] | None = None
    lawyer_response_note: str | None = None
    feedback: str | None = None
    rating: int | None = None
    created_at: datetime
    updated_at: datetime


# --- Availability & Conflict Detection ---
class AvailabilityCreateRequest(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    start_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    slot_duration_minutes: int = Field(default=30, ge=15, le=120)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)


class AvailabilityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    availability_id: int
    lawyer_id: int
    day_of_week: int
    start_time: str
    end_time: str
    slot_duration_minutes: int
    timezone: str
    is_active: bool


class BlackoutDateCreateRequest(BaseModel):
    unavailable_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    reason: str | None = Field(default=None, max_length=255)


class BlackoutDateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    blackout_id: int
    lawyer_id: int
    unavailable_date: str
    reason: str | None = None


class AvailabilitySlotItem(BaseModel):
    start_utc: datetime
    end_utc: datetime
    local_label: str
    timezone: str


class AvailabilitySlotsResponse(BaseModel):
    lawyer_id: int
    target_date: str
    timezone: str
    is_blackout: bool = False
    slots: list[AvailabilitySlotItem] = Field(default_factory=list)


# --- History, Messaging & Consultation Document Sharing ---
class ConsultationHistoryResponse(BaseModel):
    history_id: int
    consultation_id: int
    action: str
    from_status: str
    to_status: str
    actor_id: int | None = None
    actor_name: str | None = None
    notes: str | None = None
    scheduled_date: datetime | None = None
    created_at: datetime


class MessageCreateRequest(BaseModel):
    body: str = Field(min_length=1, max_length=5000)
    attachment_id: int | None = None


class MessageResponse(BaseModel):
    message_id: int
    consultation_id: int
    case_id: int | None = None
    sender_id: int | None = None
    sender_name: str | None = None
    recipient_id: int | None = None
    body: str
    attachment_id: int | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class ConsultationShareCaseDocRequest(BaseModel):
    case_document_id: int
    client_can_view: bool = True


class ConsultationDocumentResponse(BaseModel):
    consult_doc_id: int
    consultation_id: int
    case_id: int | None = None
    linked_case_doc_id: int | None = None
    uploaded_by: int | None = None
    uploader_name: str | None = None
    file_name: str
    client_can_view: bool
    lawyer_can_view: bool
    created_at: datetime
