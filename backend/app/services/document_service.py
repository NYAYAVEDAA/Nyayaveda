"""Business logic for Module 7: Document Upload, OCR Storage & Per-Document ACLs."""

from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import uuid

from fastapi import HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.encryption import decrypt_text, encrypt_bytes, encrypt_text, secure_delete_file
from app.core.permissions import Role
from app.core.upload_security import validate_uploaded_file
from app.db.models import Case, CaseMember, Document, DocumentEmbedding, DocumentPermission, User
from app.schemas.document import (
    DocumentAccessFlags,
    DocumentPermissionResponse,
    DocumentPermissionSetRequest,
    DocumentResponse,
    DocumentTextUpdateRequest,
)
from app.services.case_service import assert_case_access, load_case_or_404
from app.services.ocr_service import (
    clean_and_normalize_text,
    confidence_category_label,
    detect_language,
    extract_document_metadata,
    extract_structured_legal_fields,
    extract_tables_from_text,
    extract_text_from_document,
    suggest_telugu_legal_corrections,
)

ALLOWED_CASE_DOC_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".png", ".jpg", ".jpeg"}


def resolve_document_access(db: Session, doc: Document, case: Case, user: User) -> DocumentAccessFlags:
    """Compute effective permissions for user on a document (Table 4.7)."""
    if user.role == Role.ADMIN.value or case.owner_id == user.user_id or doc.owner_id == user.user_id:
        return DocumentAccessFlags(can_view=True, can_download=True, can_edit=True, can_share=True)

    case_member = db.scalar(
        select(CaseMember).where(
            CaseMember.case_id == case.case_id,
            CaseMember.user_id == user.user_id,
        )
    )
    if case_member is not None and case_member.access_status == "revoked":
        return DocumentAccessFlags(can_view=False, can_download=False, can_edit=False, can_share=False)

    explicit = db.scalar(
        select(DocumentPermission).where(
            DocumentPermission.document_id == doc.document_id,
            DocumentPermission.user_id == user.user_id,
        )
    )
    if explicit is not None:
        return DocumentAccessFlags(
            can_view=explicit.can_view,
            can_download=explicit.can_download,
            can_edit=explicit.can_edit,
            can_share=explicit.can_share,
        )

    if case_member is not None and case_member.access_status == "active":
        return DocumentAccessFlags(can_view=True, can_download=True, can_edit=False, can_share=False)

    return DocumentAccessFlags(can_view=False, can_download=False, can_edit=False, can_share=False)


def to_document_response(doc: Document, access: DocumentAccessFlags) -> DocumentResponse:
    return DocumentResponse(
        document_id=doc.document_id,
        case_id=doc.case_id,
        owner_id=doc.owner_id,
        owner_name=doc.owner.name,
        file_name=doc.file_name,
        type=doc.type,
        language=doc.language,
        status=doc.status,
        ocr_engine=doc.ocr_engine,
        page_count=doc.page_count,
        extracted_text=decrypt_text(doc.extracted_text) if access.can_view else None,
        uploaded_at=doc.uploaded_at,
        my_permissions=access,
    )


async def upload_case_document(
    db: Session,
    *,
    case_id: int,
    user: User,
    file: UploadFile,
    doc_type: str = "Other",
    language_override: str | None = None,
    manual_text: str | None = None,
    request: Request | None = None,
) -> tuple[Document, DocumentAccessFlags]:
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    # Restricted case members cannot upload
    if user.role != Role.ADMIN.value and case.owner_id != user.user_id:
        cm = next((m for m in case.members if m.user_id == user.user_id), None)
        if cm is not None and cm.access_status != "active":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Restricted case members cannot upload documents.",
            )

    settings = get_settings()
    content = await file.read()
    original_name, ext = validate_uploaded_file(
        filename=file.filename or "document.txt",
        content=content,
        allowed_extensions=ALLOWED_CASE_DOC_EXTENSIONS,
        max_size_mb=settings.MAX_UPLOAD_SIZE_MB,
    )

    content_sha = hashlib.sha256(content).hexdigest()
    duplicate = db.scalar(
        select(Document).where(
            Document.case_id == case.case_id,
            Document.content_sha256 == content_sha,
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Duplicate document detected: identical content already uploaded as '{duplicate.file_name}'.",
        )

    stored_name = f"case_{case.case_id}_{uuid.uuid4().hex[:12]}{ext}"
    dest = settings.documents_storage_path / stored_name

    if manual_text and manual_text.strip():
        ocr_text = clean_and_normalize_text(manual_text)
        ocr_lang = language_override or detect_language(ocr_text)
        ocr_status = "ocr_completed" if ocr_text else "ocr_partial"
        ocr_engine = "manual"
        page_count = 1
        fields, suspicious = extract_structured_legal_fields(ocr_text, original_name, extraction_method="manual")
        ocr_extra = {
            "document_classification": "manual_transcription",
            "confidence_avg": None,
            "confidence_category": "Manual Transcription",
            "preprocessing_applied": [],
            "quality_warnings": [],
            "missing_language_warnings": [],
            "rescan_recommended": False,
            "page_details": [{"page_no": 1, "method": "manual", "confidence_avg": None, "confidence_category": "Manual Transcription", "preprocessing_applied": [], "quality_warnings": [], "words": [], "rescan_recommended": False}],
            "extracted_fields": fields,
            "suspicious_values": suspicious,
            "suggested_corrections": suggest_telugu_legal_corrections(ocr_text),
            "tables": extract_tables_from_text(ocr_text, page_no=1),
        }
    else:
        try:
            ocr_res = extract_text_from_document(original_name, content, language_override=language_override)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        ocr_text = ocr_res.text
        ocr_lang = (
            language_override
            if language_override and language_override.lower() not in {"auto", "eng+tel", "eng+hin", "tel+hin", "eng+tel+hin"}
            else ocr_res.language
        )
        ocr_status = ocr_res.status
        ocr_engine = ocr_res.ocr_engine
        page_count = ocr_res.page_count
        ocr_extra = {
            "document_classification": ocr_res.document_classification,
            "confidence_avg": ocr_res.confidence_avg,
            "confidence_category": ocr_res.confidence_category,
            "preprocessing_applied": ocr_res.preprocessing_applied,
            "quality_warnings": ocr_res.quality_warnings,
            "missing_language_warnings": ocr_res.missing_language_warnings,
            "rescan_recommended": ocr_res.rescan_recommended,
            "page_details": [
                {k: v for k, v in pd.items() if k != "text"} for pd in ocr_res.page_details[:30]
            ],
            "extracted_fields": ocr_res.extracted_fields,
            "suspicious_values": ocr_res.suspicious_values,
            "suggested_corrections": ocr_res.suggested_corrections,
            "tables": ocr_res.tables,
        }

    dest.write_bytes(encrypt_bytes(content))
    doc_meta = extract_document_metadata(ocr_text, original_name)
    now_iso = datetime.now(timezone.utc).isoformat()
    initial_review = (
        "requires_review"
        if (ocr_extra["rescan_recommended"] or ocr_extra["suspicious_values"] or (ocr_extra["confidence_avg"] is not None and ocr_extra["confidence_avg"] < 80.0))
        else "unreviewed"
    )
    doc_meta.update(
        **ocr_extra,
        ocr_raw_encrypted=encrypt_text(ocr_text) or "",
        ocr_revision=1,
        ocr_review_status=initial_review,
        ocr_revisions=[
            {
                "revision": 1,
                "actor_id": user.user_id,
                "actor_name": user.name,
                "timestamp": now_iso,
                "review_status": initial_review,
                "change_summary": f"Initial extraction ({ocr_engine})",
                "encrypted_text": encrypt_text(ocr_text) or "",
            }
        ],
    )

    doc = Document(
        case_id=case.case_id,
        firm_id=case.firm_id,
        owner_id=user.user_id,
        file_name=original_name,
        file_path=str(dest),
        content_sha256=content_sha,
        type=doc_type.strip() or "Other",
        language=ocr_lang,
        status=ocr_status,
        rag_status="pending" if ocr_status == "ocr_completed" and ocr_text else "skipped_empty",
        ocr_engine=ocr_engine,
        page_count=page_count,
        extracted_text=encrypt_text(ocr_text),
        doc_metadata_json=json.dumps(doc_meta),
    )
    db.add(doc)
    db.commit()

    loaded = db.scalar(
        select(Document)
        .options(joinedload(Document.owner))
        .where(Document.document_id == doc.document_id)
    )
    if loaded.status == "ocr_completed" and ocr_text:
        from app.services.rag_service import index_single_document

        try:
            index_single_document(db, doc=loaded, case=case)
        except Exception:
            pass

    access = resolve_document_access(db, loaded, case, user)

    record_audit(
        db,
        user_id=user.user_id,
        action="DOCUMENT_UPLOADED_OCR",
        resource_id=loaded.document_id,
        details=f"case_id={case.case_id}, file={original_name}, engine={ocr_engine}, status={ocr_status}",
        request=request,
    )
    return loaded, access


def list_case_documents(db: Session, *, case_id: int, user: User) -> list[tuple[Document, DocumentAccessFlags]]:
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    docs = db.scalars(
        select(Document)
        .options(joinedload(Document.owner))
        .where(Document.case_id == case.case_id)
        .order_by(Document.uploaded_at.desc())
    ).all()

    visible: list[tuple[Document, DocumentAccessFlags]] = []
    for doc in docs:
        access = resolve_document_access(db, doc, case, user)
        if access.can_view:
            visible.append((doc, access))
    return visible


def get_document_with_acl(
    db: Session,
    *,
    document_id: int,
    user: User,
    require_download: bool = False,
    require_edit: bool = False,
    require_share: bool = False,
    request: Request | None = None,
    audit_view: bool = False,
) -> tuple[Document, Case, DocumentAccessFlags]:
    doc = db.scalar(
        select(Document)
        .options(joinedload(Document.owner))
        .where(Document.document_id == document_id)
    )
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    case = load_case_or_404(db, doc.case_id)
    access = resolve_document_access(db, doc, case, user)

    if not access.can_view:
        record_audit(
            db,
            user_id=user.user_id,
            action="DOCUMENT_ACCESS_DENIED",
            resource_id=doc.document_id,
            details=f"case_id={doc.case_id}, reason=no_view",
            request=request,
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access Denied: cannot view document.")
    if require_download and not access.can_download:
        record_audit(
            db,
            user_id=user.user_id,
            action="DOCUMENT_ACCESS_DENIED",
            resource_id=doc.document_id,
            details=f"case_id={doc.case_id}, reason=no_download",
            request=request,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: cannot download original document.",
        )
    if require_edit and not access.can_edit:
        record_audit(
            db,
            user_id=user.user_id,
            action="DOCUMENT_ACCESS_DENIED",
            resource_id=doc.document_id,
            details=f"case_id={doc.case_id}, reason=no_edit",
            request=request,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: cannot modify document text.",
        )
    if require_share and not access.can_share:
        record_audit(
            db,
            user_id=user.user_id,
            action="DOCUMENT_ACCESS_DENIED",
            resource_id=doc.document_id,
            details=f"case_id={doc.case_id}, reason=no_share",
            request=request,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: cannot manage document permissions.",
        )

    if audit_view:
        record_audit(
            db,
            user_id=user.user_id,
            action="DOCUMENT_VIEWED",
            resource_id=doc.document_id,
            details=f"case_id={doc.case_id}",
            request=request,
        )

    return doc, case, access


def _safe_load_meta(raw: str | None) -> dict:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _save_ocr_revision(
    db: Session,
    *,
    doc: Document,
    case: Case,
    user: User,
    new_text: str,
    new_status: str,
    change_summary: str,
    language: str | None = None,
    expected_revision: int | None = None,
    reindex: bool = True,
    request: Request | None = None,
) -> dict:
    meta = _safe_load_meta(doc.doc_metadata_json)
    cur_rev = int(meta.get("ocr_revision") or 1)
    if expected_revision is not None and expected_revision != cur_rev:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"OCR revision conflict: current revision is {cur_rev}, client sent {expected_revision}. Reload and retry.",
        )

    # Preserve original raw OCR text forever (encrypted)
    if not meta.get("ocr_raw_encrypted"):
        meta["ocr_raw_encrypted"] = encrypt_text(decrypt_text(doc.extracted_text) or "") or ""

    clean_text = clean_and_normalize_text(new_text)
    new_rev = cur_rev + 1
    now_iso = datetime.now(timezone.utc).isoformat()
    revs = list(meta.get("ocr_revisions") or [])
    if not revs:
        revs.append({
            "revision": cur_rev,
            "actor_id": doc.owner_id,
            "actor_name": doc.owner.name if doc.owner else "Owner",
            "timestamp": now_iso,
            "review_status": meta.get("ocr_review_status", "unreviewed"),
            "change_summary": "Initial extraction snapshot",
            "encrypted_text": meta["ocr_raw_encrypted"],
        })
    # Mark superseded prior revision
    for r in revs:
        if r.get("review_status") == "approved" and new_status == "approved":
            r["review_status"] = "superseded"
    revs.append({
        "revision": new_rev,
        "actor_id": user.user_id,
        "actor_name": user.name,
        "timestamp": now_iso,
        "review_status": new_status,
        "change_summary": change_summary[:255],
        "encrypted_text": encrypt_text(clean_text) or "",
    })

    # Recompute legal fields, suspicious values, suggestions & tables on corrected text
    refreshed = extract_document_metadata(clean_text, doc.file_name)
    fields, suspicious = extract_structured_legal_fields(
        clean_text, doc.file_name, extraction_method="lawyer_corrected" if new_status in {"reviewed", "approved"} else (doc.ocr_engine or "ocr")
    )
    meta.update(
        **refreshed,
        extracted_fields=fields,
        suspicious_values=suspicious,
        suggested_corrections=suggest_telugu_legal_corrections(clean_text),
        tables=extract_tables_from_text(clean_text, page_no=1),
        ocr_revision=new_rev,
        ocr_review_status=new_status,
        ocr_revisions=revs[-25:],
        last_reviewed_by=user.name,
        last_reviewed_at=now_iso,
    )

    doc.language = language or detect_language(clean_text)
    doc.extracted_text = encrypt_text(clean_text)
    doc.doc_metadata_json = json.dumps(meta)
    doc.status = "ocr_completed" if clean_text else "ocr_partial"
    doc.rag_status = "pending" if (clean_text and reindex) else doc.rag_status
    db.commit()
    db.refresh(doc)

    # Reindex embeddings cleanly so superseded OCR text is replaced immediately
    if reindex and doc.status == "ocr_completed" and clean_text:
        for old_emb in db.scalars(
            select(DocumentEmbedding).where(DocumentEmbedding.document_id == doc.document_id)
        ).all():
            db.delete(old_emb)
        db.commit()
        from app.services.rag_service import index_single_document

        try:
            index_single_document(db, doc=doc, case=case)
        except Exception:
            pass

    # Flag previously approved drafts in this case when source evidence transcription changes
    if new_status in {"approved", "reviewed"}:
        from app.db.models import AIDraft

        affected = db.scalars(
            select(AIDraft).where(AIDraft.case_id == case.case_id, AIDraft.review_status == "approved")
        ).all()
        for d_row in affected:
            try:
                flags = json.loads(d_row.verification_flags or "[]")
            except Exception:
                flags = []
            note = f"Source transcription '{doc.file_name}' updated to rev {new_rev}; re-verify draft before court filing."
            if note not in flags:
                flags.append(note)
                d_row.verification_flags = json.dumps(flags)
        if affected:
            db.commit()

    record_audit(
        db,
        user_id=user.user_id,
        action="OCR_REVIEW_UPDATED",
        resource_id=doc.document_id,
        details=f"rev={new_rev}, status={new_status}, reindex={reindex}",
        request=request,
    )
    return meta


def update_document_text(
    db: Session,
    *,
    document_id: int,
    user: User,
    payload: DocumentTextUpdateRequest,
    request: Request | None = None,
) -> tuple[Document, DocumentAccessFlags]:
    doc, case, access = get_document_with_acl(
        db, document_id=document_id, user=user, require_edit=True, request=request
    )
    _save_ocr_revision(
        db,
        doc=doc,
        case=case,
        user=user,
        new_text=payload.extracted_text,
        new_status="reviewed",
        change_summary=payload.change_summary or "Manual transcription correction",
        language=payload.language,
        expected_revision=payload.expected_revision,
        reindex=True,
        request=request,
    )
    return doc, access


def get_ocr_review_detail(
    db: Session,
    *,
    document_id: int,
    user: User,
    request: Request | None = None,
) -> dict:
    doc, _case, access = get_document_with_acl(
        db, document_id=document_id, user=user, request=request, audit_view=True
    )
    meta = _safe_load_meta(doc.doc_metadata_json)
    current_text = decrypt_text(doc.extracted_text) or ""
    raw_enc = meta.get("ocr_raw_encrypted")
    raw_text = decrypt_text(raw_enc) if raw_enc else current_text
    revisions_out = [
        {
            "revision": r.get("revision"),
            "actor_name": r.get("actor_name"),
            "timestamp": r.get("timestamp"),
            "review_status": r.get("review_status"),
            "change_summary": r.get("change_summary"),
        }
        for r in (meta.get("ocr_revisions") or [])
    ]
    fields_out = meta.get("extracted_fields")
    suspicious_out = meta.get("suspicious_values")
    if fields_out is None:
        fields_out, suspicious_out = extract_structured_legal_fields(
            current_text, doc.file_name, extraction_method=doc.ocr_engine or "legacy_text"
        )
    conf_cat = meta.get("confidence_category") or (
        "Legacy Extraction (Not Scored)" if current_text.strip() else confidence_category_label(meta.get("confidence_avg"))
    )
    return {
        "document_id": doc.document_id,
        "case_id": doc.case_id,
        "file_name": doc.file_name,
        "content_sha256": doc.content_sha256,
        "type": doc.type,
        "language": doc.language,
        "ocr_engine": doc.ocr_engine or "legacy_extraction",
        "document_classification": meta.get("document_classification") or ("legacy_record" if current_text.strip() else "unknown"),
        "page_count": doc.page_count,
        "rag_status": doc.rag_status,
        "current_text": current_text,
        "raw_ocr_text": raw_text,
        "ocr_revision": int(meta.get("ocr_revision") or 1),
        "ocr_review_status": meta.get("ocr_review_status", "unreviewed"),
        "confidence_avg": meta.get("confidence_avg"),
        "confidence_category": conf_cat,
        "preprocessing_applied": meta.get("preprocessing_applied") or [],
        "quality_warnings": meta.get("quality_warnings") or [],
        "missing_language_warnings": meta.get("missing_language_warnings") or [],
        "rescan_recommended": bool(meta.get("rescan_recommended")),
        "page_details": meta.get("page_details") or [],
        "extracted_fields": fields_out or [],
        "suspicious_values": suspicious_out or [],
        "suggested_corrections": meta.get("suggested_corrections") or suggest_telugu_legal_corrections(current_text),
        "tables": meta.get("tables") or extract_tables_from_text(current_text, page_no=1),
        "revisions": revisions_out,
        "can_edit": access.can_edit,
        "can_download": access.can_download,
    }


def apply_ocr_review_action(
    db: Session,
    *,
    document_id: int,
    user: User,
    action: str,
    extracted_text: str | None = None,
    review_status: str | None = None,
    language: str | None = None,
    change_summary: str | None = None,
    expected_revision: int | None = None,
    reindex: bool = True,
    request: Request | None = None,
) -> dict:
    doc, case, _access = get_document_with_acl(
        db, document_id=document_id, user=user, require_edit=True, request=request
    )
    meta = _safe_load_meta(doc.doc_metadata_json)
    current_text = decrypt_text(doc.extracted_text) or ""
    raw_text = decrypt_text(meta.get("ocr_raw_encrypted")) if meta.get("ocr_raw_encrypted") else current_text

    if action == "restore_raw":
        target_text = raw_text
        target_status = "requires_review"
        summary = change_summary or "Restored original raw OCR text"
    elif action == "approve":
        target_text = extracted_text if extracted_text is not None else current_text
        target_status = "approved"
        summary = change_summary or "Approved OCR transcription & reindexed"
    elif action == "reject":
        target_text = current_text
        target_status = "rejected"
        summary = change_summary or "Rejected extraction pending rescan"
        reindex = False
    elif action == "mark_unreadable":
        target_text = current_text
        target_status = "requires_review"
        summary = change_summary or "Marked unreadable — rescan requested"
        reindex = False
    else:
        target_text = extracted_text if extracted_text is not None else current_text
        target_status = review_status or "reviewed"
        summary = change_summary or "Saved corrected OCR working transcription"

    _save_ocr_revision(
        db,
        doc=doc,
        case=case,
        user=user,
        new_text=target_text,
        new_status=target_status,
        change_summary=summary,
        language=language,
        expected_revision=expected_revision,
        reindex=reindex,
        request=request,
    )
    return get_ocr_review_detail(db, document_id=doc.document_id, user=user, request=None)


def render_document_preview_png(
    db: Session,
    *,
    document_id: int,
    user: User,
    page_no: int = 1,
    rotate_deg: int = 0,
    request: Request | None = None,
) -> tuple[bytes, str]:
    """ACL-protected page preview PNG renderer (NEVER mutates original stored evidence)."""
    from PIL import Image
    from app.core.encryption import decrypt_bytes, safe_resolve_storage_path

    doc, _case, _access = get_document_with_acl(
        db, document_id=document_id, user=user, request=request, audit_view=False
    )
    path = safe_resolve_storage_path(doc.file_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original stored file not found.")
    raw = decrypt_bytes(path.read_bytes())
    ext = Path(doc.file_name or path.name).suffix.lower()
    rot = rotate_deg % 360

    if ext in {".png", ".jpg", ".jpeg"}:
        img = Image.open(BytesIO(raw)).convert("RGB")
        if rot:
            img = img.rotate(-rot, expand=True, fillcolor="white")
        buf = BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue(), "image/png"

    if ext == ".pdf":
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(raw)
        try:
            idx = max(0, min(len(pdf) - 1, page_no - 1))
            p = pdf[idx]
            img = p.render(scale=1.6).to_pil().convert("RGB")
            p.close()
        finally:
            pdf.close()
        if rot:
            img = img.rotate(-rot, expand=True, fillcolor="white")
        buf = BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue(), "image/png"

    raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Visual preview available for PDF/PNG/JPG documents only.")


def delete_case_document(
    db: Session,
    *,
    document_id: int,
    user: User,
    request: Request | None = None,
) -> None:
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    case = load_case_or_404(db, doc.case_id)
    if user.role != Role.ADMIN.value and user.user_id not in {case.owner_id, doc.owner_id}:
        record_audit(
            db,
            user_id=user.user_id,
            action="DOCUMENT_ACCESS_DENIED",
            resource_id=doc.document_id,
            details=f"case_id={doc.case_id}, reason=delete_forbidden",
            request=request,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the case owner, document owner, or admin can delete a document.",
        )

    for emb in db.scalars(
        select(DocumentEmbedding).where(DocumentEmbedding.document_id == doc.document_id)
    ).all():
        db.delete(emb)

    secure_delete_file(doc.file_path)
    doc_id = doc.document_id
    case_id = doc.case_id
    db.delete(doc)
    db.commit()

    record_audit(
        db,
        user_id=user.user_id,
        action="DOCUMENT_DELETED",
        resource_id=doc_id,
        details=f"case_id={case_id}",
        request=request,
    )


def set_document_permission(
    db: Session,
    *,
    document_id: int,
    actor: User,
    payload: DocumentPermissionSetRequest,
    request: Request | None = None,
) -> list[DocumentPermissionResponse]:
    doc, case, _ = get_document_with_acl(db, document_id=document_id, user=actor, require_share=True)

    target = db.get(User, payload.user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target user not found.")
    if target.user_id in {case.owner_id, doc.owner_id}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Case/document owner permissions cannot be restricted.",
        )

    perm = db.scalar(
        select(DocumentPermission).where(
            DocumentPermission.document_id == doc.document_id,
            DocumentPermission.user_id == payload.user_id,
        )
    )
    if perm is None:
        perm = DocumentPermission(
            document_id=doc.document_id,
            user_id=payload.user_id,
            can_view=payload.can_view,
            can_download=payload.can_download,
            can_edit=payload.can_edit,
            can_share=payload.can_share,
        )
        db.add(perm)
    else:
        perm.can_view = payload.can_view
        perm.can_download = payload.can_download
        perm.can_edit = payload.can_edit
        perm.can_share = payload.can_share

    db.commit()

    record_audit(
        db,
        user_id=actor.user_id,
        action="DOCUMENT_PERMISSION_UPDATED",
        resource_id=f"doc:{doc.document_id}/user:{payload.user_id}",
        details=f"view={payload.can_view}, dl={payload.can_download}, edit={payload.can_edit}",
        request=request,
    )
    return list_document_permissions(db, document_id=doc.document_id, actor=actor)


def list_document_permissions(
    db: Session,
    *,
    document_id: int,
    actor: User,
) -> list[DocumentPermissionResponse]:
    doc, _case, _ = get_document_with_acl(db, document_id=document_id, user=actor, require_share=True)
    rows = db.scalars(
        select(DocumentPermission)
        .options(joinedload(DocumentPermission.user))
        .where(DocumentPermission.document_id == doc.document_id)
        .order_by(DocumentPermission.permission_id.asc())
    ).all()
    return [
        DocumentPermissionResponse(
            permission_id=r.permission_id,
            document_id=r.document_id,
            user_id=r.user_id,
            user_name=r.user.name,
            user_email=r.user.email,
            can_view=r.can_view,
            can_download=r.can_download,
            can_edit=r.can_edit,
            can_share=r.can_share,
            granted_at=r.granted_at,
        )
        for r in rows
    ]
