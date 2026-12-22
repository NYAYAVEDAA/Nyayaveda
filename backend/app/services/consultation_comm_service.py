"""Phase 9 Services: Encrypted Lawyer-Client Messaging, Secure Document Sharing & AI Consultation Assistant."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import uuid

from fastapi import HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.agents.llm_helper import call_openrouter_json, retrieve_agent_rag_context
from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.encryption import decrypt_bytes, decrypt_text, encrypt_bytes, encrypt_text
from app.core.permissions import LAWYER_ROLES, Role
from app.core.rate_limit import check_rate_limit
from app.core.upload_security import validate_uploaded_file
from app.db.models import (
    Case,
    Consultation,
    ConsultationDocument,
    ConsultationMessage,
    Document,
    User,
)
from app.schemas.consultation import (
    AIConsultationSummaryResponse,
    ConsultationShareCaseDocRequest,
    MessageCreateRequest,
)
from app.services.case_service import assert_case_access, load_case_or_404
from app.services.consultation_service import assert_consultation_access
from app.services.document_service import ALLOWED_CASE_DOC_EXTENSIONS, resolve_document_access
from app.services.notification_service import send_workflow_notification


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _consultation_storage_dir() -> Path:
    path = get_settings().storage_root_path / "consultation_docs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _is_client_role(consultation: Consultation, user: User) -> bool:
    return consultation.public_user_id == user.user_id


def _can_view_consult_doc(doc: ConsultationDocument, consultation: Consultation, user: User) -> bool:
    if user.role == Role.ADMIN.value or doc.uploaded_by == user.user_id:
        return True
    if _is_client_role(consultation, user):
        return bool(doc.client_can_view)
    if user.user_id in {consultation.lawyer_profile.user_id, consultation.assigned_lawyer_id}:
        return bool(doc.lawyer_can_view)
    return False


# ============================
# 1:1 ENCRYPTED MESSAGING
# ============================
def send_consultation_message(
    db: Session,
    *,
    consultation_id: int,
    sender: User,
    payload: MessageCreateRequest,
    request: Request | None = None,
) -> dict:
    check_rate_limit(
        f"msg_send:{sender.user_id}",
        max_requests=30,
        window_seconds=60,
        detail="Messaging rate limit exceeded. Please wait briefly before sending more messages.",
    )
    c = assert_consultation_access(db, consultation_id, sender)

    if payload.attachment_id is not None:
        doc = db.get(ConsultationDocument, payload.attachment_id)
        if doc is None or doc.consultation_id != c.consultation_id or not _can_view_consult_doc(doc, c, sender):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot attach unauthorized or missing consultation document.",
            )

    if sender.user_id == c.public_user_id:
        recipient_id = c.assigned_lawyer_id or c.lawyer_profile.user_id
    else:
        recipient_id = c.public_user_id

    msg = ConsultationMessage(
        consultation_id=c.consultation_id,
        case_id=c.case_id,
        sender_id=sender.user_id,
        recipient_id=recipient_id,
        encrypted_body=encrypt_text(payload.body.strip()) or "",
        attachment_id=payload.attachment_id,
        is_read=False,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)

    record_audit(
        db,
        user_id=sender.user_id,
        action="CONSULTATION_MESSAGE_SENT",
        resource_id=f"consultation:{c.consultation_id}/msg:{msg.message_id}",
        details=f"recipient={recipient_id}, has_attachment={payload.attachment_id is not None}",
        request=request,
    )
    if recipient_id and recipient_id != sender.user_id:
        # Never put confidential message text inside email notifications!
        send_workflow_notification(
            db,
            user_id=recipient_id,
            case_id=c.case_id,
            event_type="consultation_message",
            title=f"New Encrypted Message in Consultation #{c.consultation_id}",
            message="You have a new confidential message. Sign in to view securely.",
            dedup_key=f"c_msg:{msg.message_id}:{recipient_id}",
        )

    return {
        "message_id": msg.message_id,
        "consultation_id": msg.consultation_id,
        "case_id": msg.case_id,
        "sender_id": msg.sender_id,
        "sender_name": sender.name,
        "recipient_id": msg.recipient_id,
        "body": decrypt_text(msg.encrypted_body) or "",
        "attachment_id": msg.attachment_id,
        "is_read": msg.is_read,
        "read_at": msg.read_at,
        "created_at": msg.created_at,
    }


def list_consultation_messages(db: Session, *, consultation_id: int, user: User) -> list[dict]:
    c = assert_consultation_access(db, consultation_id, user)
    rows = db.scalars(
        select(ConsultationMessage)
        .options(joinedload(ConsultationMessage.sender))
        .where(ConsultationMessage.consultation_id == c.consultation_id)
        .order_by(ConsultationMessage.message_id.asc())
    ).all()
    return [
        {
            "message_id": r.message_id,
            "consultation_id": r.consultation_id,
            "case_id": r.case_id,
            "sender_id": r.sender_id,
            "sender_name": r.sender.name if r.sender else None,
            "recipient_id": r.recipient_id,
            "body": decrypt_text(r.encrypted_body) or "",
            "attachment_id": r.attachment_id,
            "is_read": r.is_read,
            "read_at": r.read_at,
            "created_at": r.created_at,
        }
        for r in rows
    ]


def mark_consultation_messages_read(db: Session, *, consultation_id: int, user: User) -> dict[str, int]:
    c = assert_consultation_access(db, consultation_id, user)
    rows = db.scalars(
        select(ConsultationMessage).where(
            ConsultationMessage.consultation_id == c.consultation_id,
            ConsultationMessage.recipient_id == user.user_id,
            ConsultationMessage.is_read.is_(False),
        )
    ).all()
    now = _utcnow()
    for r in rows:
        r.is_read = True
        r.read_at = now
    db.commit()
    return {"marked_read": len(rows)}


# ============================
# DOCUMENT SHARING & DOWNLOAD ACL
# ============================
async def upload_consultation_document(
    db: Session,
    *,
    consultation_id: int,
    uploader: User,
    file: UploadFile,
    request: Request | None = None,
) -> dict:
    c = assert_consultation_access(db, consultation_id, uploader)
    settings = get_settings()
    content = await file.read()
    safe_name, ext = validate_uploaded_file(
        filename=file.filename or "attachment.txt",
        content=content,
        allowed_extensions=ALLOWED_CASE_DOC_EXTENSIONS,
        max_size_mb=settings.MAX_UPLOAD_SIZE_MB,
    )
    sha = hashlib.sha256(content).hexdigest()
    target = _consultation_storage_dir() / f"{uuid.uuid4().hex}{ext}"
    target.write_bytes(encrypt_bytes(content))

    doc = ConsultationDocument(
        consultation_id=c.consultation_id,
        case_id=c.case_id,
        uploaded_by=uploader.user_id,
        file_name=safe_name,
        encrypted_storage_path=str(target),
        content_sha256=sha,
        client_can_view=True,
        lawyer_can_view=True,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    record_audit(
        db,
        user_id=uploader.user_id,
        action="CONSULTATION_DOCUMENT_UPLOADED",
        resource_id=f"consultation:{c.consultation_id}/doc:{doc.consult_doc_id}",
        details=f"file={safe_name}",
        request=request,
    )
    return {
        "consult_doc_id": doc.consult_doc_id,
        "consultation_id": doc.consultation_id,
        "case_id": doc.case_id,
        "linked_case_doc_id": doc.linked_case_doc_id,
        "uploaded_by": doc.uploaded_by,
        "uploader_name": uploader.name,
        "file_name": doc.file_name,
        "client_can_view": doc.client_can_view,
        "lawyer_can_view": doc.lawyer_can_view,
        "created_at": doc.created_at,
    }


def share_case_document_to_consultation(
    db: Session,
    *,
    consultation_id: int,
    actor: User,
    payload: ConsultationShareCaseDocRequest,
    request: Request | None = None,
) -> dict:
    c = assert_consultation_access(db, consultation_id, actor)
    case_doc = db.get(Document, payload.case_document_id)
    if case_doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case document not found.")
    case = assert_case_access(db, load_case_or_404(db, case_doc.case_id), actor)
    access = resolve_document_access(db, case_doc, case, actor)
    if not access.can_view or not access.can_share:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to share this case document.",
        )

    row = ConsultationDocument(
        consultation_id=c.consultation_id,
        case_id=case.case_id,
        linked_case_doc_id=case_doc.document_id,
        uploaded_by=actor.user_id,
        file_name=case_doc.file_name,
        encrypted_storage_path=case_doc.file_path,
        content_sha256=case_doc.content_sha256,
        client_can_view=payload.client_can_view,
        lawyer_can_view=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    record_audit(
        db,
        user_id=actor.user_id,
        action="CASE_DOC_SHARED_IN_CONSULTATION",
        resource_id=f"consultation:{c.consultation_id}/case_doc:{case_doc.document_id}",
        details=f"client_can_view={payload.client_can_view}",
        request=request,
    )
    return {
        "consult_doc_id": row.consult_doc_id,
        "consultation_id": row.consultation_id,
        "case_id": row.case_id,
        "linked_case_doc_id": row.linked_case_doc_id,
        "uploaded_by": row.uploaded_by,
        "uploader_name": actor.name,
        "file_name": row.file_name,
        "client_can_view": row.client_can_view,
        "lawyer_can_view": row.lawyer_can_view,
        "created_at": row.created_at,
    }


def list_consultation_documents(db: Session, *, consultation_id: int, user: User) -> list[dict]:
    c = assert_consultation_access(db, consultation_id, user)
    rows = db.scalars(
        select(ConsultationDocument)
        .options(joinedload(ConsultationDocument.uploader))
        .where(ConsultationDocument.consultation_id == c.consultation_id)
        .order_by(ConsultationDocument.consult_doc_id.desc())
    ).all()
    visible = [r for r in rows if _can_view_consult_doc(r, c, user)]
    return [
        {
            "consult_doc_id": r.consult_doc_id,
            "consultation_id": r.consultation_id,
            "case_id": r.case_id,
            "linked_case_doc_id": r.linked_case_doc_id,
            "uploaded_by": r.uploaded_by,
            "uploader_name": r.uploader.name if r.uploader else None,
            "file_name": r.file_name,
            "client_can_view": r.client_can_view,
            "lawyer_can_view": r.lawyer_can_view,
            "created_at": r.created_at,
        }
        for r in visible
    ]


def download_consultation_document(
    db: Session,
    *,
    consult_doc_id: int,
    user: User,
    request: Request | None = None,
) -> tuple[bytes, str]:
    doc = db.get(ConsultationDocument, consult_doc_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consultation document not found.")
    c = assert_consultation_access(db, doc.consultation_id, user)
    if not _can_view_consult_doc(doc, c, user):
        record_audit(
            db,
            user_id=user.user_id,
            action="CONSULTATION_DOCUMENT_DENIED",
            resource_id=f"consultation:{c.consultation_id}/doc:{doc.consult_doc_id}",
            details="unauthorized_role_or_hidden",
            request=request,
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access Denied to consultation document.")

    if doc.linked_case_doc_id is not None and not _is_client_role(c, user):
        case_doc = db.get(Document, doc.linked_case_doc_id)
        if case_doc is not None:
            case = load_case_or_404(db, case_doc.case_id)
            if not resolve_document_access(db, case_doc, case, user).can_download:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Document ACL blocks download.")

    path = Path(doc.encrypted_storage_path or "")
    if not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file not found.")

    raw = decrypt_bytes(path.read_bytes())
    record_audit(
        db,
        user_id=user.user_id,
        action="CONSULTATION_DOCUMENT_DOWNLOADED",
        resource_id=f"consultation:{c.consultation_id}/doc:{doc.consult_doc_id}",
        details=f"file={doc.file_name}",
        request=request,
    )
    return raw, doc.file_name


# ============================
# AI CONSULTATION ASSISTANT
# ============================
def generate_ai_consultation_summary(
    db: Session,
    *,
    consultation_id: int,
    user: User,
    request: Request | None = None,
) -> AIConsultationSummaryResponse:
    """Summarize client problem, facts, dates, missing info & lawyer questions (strictly AI suggestions)."""
    c = assert_consultation_access(db, consultation_id, user)
    if user.role not in LAWYER_ROLES and user.role != Role.ADMIN.value and c.public_user_id != user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized consultation access.")

    shared_docs = list_consultation_documents(db, consultation_id=c.consultation_id, user=user)
    rag_context = ""
    rag_refs: list[str] = []
    if c.case_id is not None:
        rag_context, rag_cits = retrieve_agent_rag_context(
            db, case_id=c.case_id, user=user, query=c.details[:500], top_k=4
        )
        rag_refs = [f"{r['source_name']} (p.{r['page_no']})" for r in rag_cits]

    llm_out = call_openrouter_json(
        system_prompt=(
            "You are NYAYAVEDA Consultation Assistant. Summarize client intake strictly from provided facts. "
            "Never fabricate dates or give final binding legal conclusions. Mark suggestions clearly. "
            "Return JSON: {problem_summary, extracted_facts, extracted_dates, missing_information, suggested_questions, preliminary_brief}."
        ),
        user_prompt=f"Domain: {c.detected_domain or 'General'}\nDetails: {c.details}\nRAG:\n{rag_context}",
        confidential=True,
        agent_key="consultation_assistant",
        required_keys=("problem_summary",),
    )

    if llm_out and llm_out.get("problem_summary"):
        resp = AIConsultationSummaryResponse(
            consultation_id=c.consultation_id,
            problem_summary=str(llm_out.get("problem_summary")),
            extracted_facts=[str(x) for x in (llm_out.get("extracted_facts") or [])],
            extracted_dates=[str(x) for x in (llm_out.get("extracted_dates") or [])],
            missing_information=[str(x) for x in (llm_out.get("missing_information") or [])],
            suggested_questions=[str(x) for x in (llm_out.get("suggested_questions") or [])],
            preliminary_brief=str(llm_out.get("preliminary_brief") or llm_out.get("problem_summary")),
            relevant_documents=[d["file_name"] for d in shared_docs] + rag_refs,
            is_suggestion_only=True,
        )
    else:
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", c.details) if s.strip()]
        dates = re.findall(r"\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b|\b\d{4}-\d{2}-\d{2}\b", c.details)
        missing = []
        if not shared_docs:
            missing.append("No supporting documents attached by client yet (request FIR/Agreement/Notice copy).")
        if not dates:
            missing.append("Exact incident, notice, and cause-of-action dates need clarification.")
        missing.append("Confirm limitation timeline and opposing party full name/address.")

        questions = [
            "Please share copies of any executed agreements, legal notices, or FIR/complaint records.",
            "Have any prior court proceedings or police complaints already been initiated?",
            "What is the exact financial claim or primary relief sought in this matter?",
        ]
        summary_text = (
            f"Preliminary intake summary ({c.detected_domain or 'General Legal'}): "
            + (" ".join(sents[:2]) if sents else c.details[:250])
        )
        resp = AIConsultationSummaryResponse(
            consultation_id=c.consultation_id,
            problem_summary=summary_text,
            extracted_facts=sents[:5],
            extracted_dates=[f"{d} [UNVERIFIED_CLIENT_STATEMENT_DATE]" for d in dict.fromkeys(dates)],
            missing_information=missing,
            suggested_questions=questions,
            preliminary_brief=(
                f"Client {c.public_user.name} seeks {c.mode} consultation ({c.detected_domain or 'General'}). "
                f"Core summary: {summary_text}"
            ),
            relevant_documents=list(dict.fromkeys([d["file_name"] for d in shared_docs] + rag_refs)),
            is_suggestion_only=True,
        )

    c.ai_summary_json = resp.model_dump_json()
    db.commit()
    record_audit(
        db,
        user_id=user.user_id,
        action="AI_CONSULTATION_SUMMARY_GENERATED",
        resource_id=f"consultation:{c.consultation_id}",
        details=f"docs={len(resp.relevant_documents)}",
        request=request,
    )
    return resp
