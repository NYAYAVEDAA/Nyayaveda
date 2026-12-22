"""API routes for Module 4 & Phase 9: Consultation Management, Availability, Encrypted Messaging, Document Sharing & AI Summary."""

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.permissions import Role, get_current_user, require_roles
from app.db.models import User
from app.db.session import get_db
from app.schemas.consultation import (
    AIConsultationSummaryResponse,
    AvailabilityCreateRequest,
    AvailabilityResponse,
    AvailabilitySlotsResponse,
    BlackoutDateCreateRequest,
    BlackoutDateResponse,
    ConsultationAssignRequest,
    ConsultationCancelRequest,
    ConsultationCreateRequest,
    ConsultationDocumentResponse,
    ConsultationFeedbackRequest,
    ConsultationHistoryResponse,
    ConsultationRescheduleRequest,
    ConsultationRespondRequest,
    ConsultationResponse,
    ConsultationShareCaseDocRequest,
    MessageCreateRequest,
    MessageResponse,
)
from app.services.availability_service import (
    add_availability_window,
    add_blackout_date,
    compute_available_slots,
    list_lawyer_availability,
)
from app.services.consultation_comm_service import (
    download_consultation_document,
    generate_ai_consultation_summary,
    list_consultation_documents,
    list_consultation_messages,
    mark_consultation_messages_read,
    send_consultation_message,
    share_case_document_to_consultation,
    upload_consultation_document,
)
from app.services.consultation_service import (
    assign_authorized_lawyer,
    cancel_consultation,
    create_consultation,
    dispatch_consultation_reminders,
    get_consultation_detail,
    list_consultation_history,
    list_user_consultations,
    reschedule_consultation,
    respond_to_consultation,
    submit_consultation_feedback,
    to_consultation_response,
)

router = APIRouter(prefix="/consultations", tags=["Module 4 & Phase 9: Consultations & Communication"])


# --- Static / Prefix Routes (must precede /{consultation_id}) ---
@router.post("/availability", response_model=AvailabilityResponse, status_code=status.HTTP_201_CREATED)
def set_availability(
    payload: AvailabilityCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return add_availability_window(db, lawyer_user=current_user, payload=payload, request=request)


@router.post("/availability/blackout", response_model=BlackoutDateResponse, status_code=status.HTTP_201_CREATED)
def set_blackout_date(
    payload: BlackoutDateCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return add_blackout_date(db, lawyer_user=current_user, payload=payload, request=request)


@router.get("/availability/{lawyer_id}")
def get_lawyer_schedule(
    lawyer_id: int,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    avails, blackouts = list_lawyer_availability(db, lawyer_id=lawyer_id)
    return {
        "lawyer_id": lawyer_id,
        "availabilities": [AvailabilityResponse.model_validate(a) for a in avails],
        "blackout_dates": [BlackoutDateResponse.model_validate(b) for b in blackouts],
    }


@router.get("/lawyers/{lawyer_id}/slots", response_model=AvailabilitySlotsResponse)
def get_bookable_slots(
    lawyer_id: int,
    target_date: str = Query(pattern=r"^\d{4}-\d{2}-\d{2}$"),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return compute_available_slots(db, lawyer_id=lawyer_id, target_date=target_date)


@router.post("/reminders/dispatch")
def send_consultation_reminders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return dispatch_consultation_reminders(db, actor=current_user)


@router.get("/documents/{consult_doc_id}/download")
def download_shared_consult_doc(
    consult_doc_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content, filename = download_consultation_document(
        db, consult_doc_id=consult_doc_id, user=current_user, request=request
    )
    return Response(
        content=content,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --- Core Consultation Lifecycle ---
@router.post("", response_model=ConsultationResponse, status_code=status.HTTP_201_CREATED)
def request_consultation(
    payload: ConsultationCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = create_consultation(db, user=current_user, payload=payload, request=request)
    return to_consultation_response(c)


@router.get("/my", response_model=list[ConsultationResponse])
def get_my_consultations(
    scope: str = Query(default="auto", pattern="^(auto|incoming|outgoing)$"),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = list_user_consultations(db, user=current_user, scope=scope, status_filter=status_filter)
    return [to_consultation_response(c) for c in rows]


@router.get("/{consultation_id}", response_model=ConsultationResponse)
def get_consultation(
    consultation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return to_consultation_response(get_consultation_detail(db, consultation_id=consultation_id, user=current_user))


@router.get("/{consultation_id}/history", response_model=list[ConsultationHistoryResponse])
def get_consultation_history(
    consultation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_consultation_history(db, consultation_id=consultation_id, user=current_user)


@router.patch("/{consultation_id}/respond", response_model=ConsultationResponse)
def lawyer_respond(
    consultation_id: int,
    payload: ConsultationRespondRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    c = respond_to_consultation(
        db,
        lawyer_user=current_user,
        consultation_id=consultation_id,
        payload=payload,
        request=request,
    )
    return to_consultation_response(c)


@router.patch("/{consultation_id}/reschedule", response_model=ConsultationResponse)
def reschedule_my_consultation(
    consultation_id: int,
    payload: ConsultationRescheduleRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = reschedule_consultation(
        db, user=current_user, consultation_id=consultation_id, payload=payload, request=request
    )
    return to_consultation_response(c)


@router.post("/{consultation_id}/assign", response_model=ConsultationResponse)
def assign_consultation_lawyer(
    consultation_id: int,
    payload: ConsultationAssignRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    c = assign_authorized_lawyer(
        db, actor=current_user, consultation_id=consultation_id, payload=payload, request=request
    )
    return to_consultation_response(c)


@router.patch("/{consultation_id}/cancel", response_model=ConsultationResponse)
def cancel_my_consultation(
    consultation_id: int,
    request: Request,
    payload: ConsultationCancelRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = cancel_consultation(
        db,
        user=current_user,
        consultation_id=consultation_id,
        reason=payload.reason if payload else None,
        request=request,
    )
    return to_consultation_response(c)


@router.post("/{consultation_id}/feedback", response_model=ConsultationResponse)
def add_consultation_feedback(
    consultation_id: int,
    payload: ConsultationFeedbackRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = submit_consultation_feedback(
        db,
        user=current_user,
        consultation_id=consultation_id,
        payload=payload,
        request=request,
    )
    return to_consultation_response(c)


# --- Secure Messaging & Shared Consultation Documents ---
@router.post("/{consultation_id}/messages", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def post_message(
    consultation_id: int,
    payload: MessageCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return send_consultation_message(db, consultation_id=consultation_id, sender=current_user, payload=payload, request=request)


@router.get("/{consultation_id}/messages", response_model=list[MessageResponse])
def get_messages(
    consultation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_consultation_messages(db, consultation_id=consultation_id, user=current_user)


@router.post("/{consultation_id}/messages/read")
def mark_read(
    consultation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return mark_consultation_messages_read(db, consultation_id=consultation_id, user=current_user)


@router.post("/{consultation_id}/documents/upload", response_model=ConsultationDocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_consult_doc(
    consultation_id: int,
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await upload_consultation_document(
        db, consultation_id=consultation_id, uploader=current_user, file=file, request=request
    )


@router.post("/{consultation_id}/documents/share-case-doc", response_model=ConsultationDocumentResponse, status_code=status.HTTP_201_CREATED)
def share_case_doc(
    consultation_id: int,
    payload: ConsultationShareCaseDocRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return share_case_document_to_consultation(
        db, consultation_id=consultation_id, actor=current_user, payload=payload, request=request
    )


@router.get("/{consultation_id}/documents", response_model=list[ConsultationDocumentResponse])
def list_consult_docs(
    consultation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_consultation_documents(db, consultation_id=consultation_id, user=current_user)


# --- AI Consultation Assistant ---
@router.post("/{consultation_id}/ai-summary", response_model=AIConsultationSummaryResponse)
def run_ai_summary(
    consultation_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return generate_ai_consultation_summary(db, consultation_id=consultation_id, user=current_user, request=request)
