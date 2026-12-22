"""API routes for Module 7: Legal Document Upload, OCR & Permissions."""

import mimetypes
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.encryption import decrypt_bytes, decrypt_text, safe_resolve_storage_path
from app.core.permissions import Role, require_roles
from app.db.models import User
from app.db.session import get_db
from app.schemas.document import (
    DocumentOCRReviewRequest,
    DocumentPermissionResponse,
    DocumentPermissionSetRequest,
    DocumentResponse,
    DocumentTextUpdateRequest,
)
from app.services.document_intelligence_service import (
    classify_legal_document,
    extract_legal_entities,
)
from app.services.document_service import (
    apply_ocr_review_action,
    delete_case_document,
    get_document_with_acl,
    get_ocr_review_detail,
    list_case_documents,
    list_document_permissions,
    render_document_preview_png,
    set_document_permission,
    to_document_response,
    update_document_text,
    upload_case_document,
)
from app.services.ocr_service import get_ocr_capabilities

router = APIRouter(prefix="/documents", tags=["Module 7: Legal Document Upload & OCR"])


@router.post("/case/{case_id}/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    case_id: int,
    request: Request,
    file: UploadFile = File(...),
    doc_type: str = Form(default="Other"),
    language_override: str | None = Form(default=None),
    manual_text: str | None = Form(default=None),
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    doc, access = await upload_case_document(
        db,
        case_id=case_id,
        user=current_user,
        file=file,
        doc_type=doc_type,
        language_override=language_override,
        manual_text=manual_text,
        request=request,
    )
    return to_document_response(doc, access)


@router.get("/case/{case_id}", response_model=list[DocumentResponse])
def get_case_documents(
    case_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    rows = list_case_documents(db, case_id=case_id, user=current_user)
    return [to_document_response(doc, access) for doc, access in rows]


@router.get("/ocr/capabilities")
def ocr_capabilities_endpoint(
    _current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
):
    """Return actual local Tesseract version, installed traineddata packs & selectable presets."""
    return get_ocr_capabilities()


@router.get("/{document_id}/ocr-review")
def get_document_ocr_review(
    document_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Return ACL-protected OCR review detail: raw OCR, current text, confidences, bboxes, fields, tables & revisions."""
    return get_ocr_review_detail(db, document_id=document_id, user=current_user, request=request)


@router.post("/{document_id}/ocr-review")
def submit_document_ocr_review(
    document_id: int,
    payload: DocumentOCRReviewRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Save correction, restore raw OCR, approve/reject, and reindex corrected text while preserving original evidence."""
    return apply_ocr_review_action(
        db,
        document_id=document_id,
        user=current_user,
        action=payload.action,
        extracted_text=payload.extracted_text,
        review_status=payload.review_status,
        language=payload.language,
        change_summary=payload.change_summary,
        expected_revision=payload.expected_revision,
        reindex=payload.reindex,
        request=request,
    )


@router.get("/{document_id}/preview-page")
def preview_document_page(
    document_id: int,
    page: int = 1,
    rotate: int = 0,
    request: Request = None,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Render ACL-protected PNG preview of PDF page or image with non-destructive rotation."""
    data, mime = render_document_preview_png(
        db, document_id=document_id, user=current_user, page_no=page, rotate_deg=rotate, request=request
    )
    return Response(content=data, media_type=mime, headers={"Cache-Control": "private, no-store"})


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document_detail(
    document_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    doc, _case, access = get_document_with_acl(
        db, document_id=document_id, user=current_user, request=request, audit_view=True
    )
    return to_document_response(doc, access)


@router.get("/{document_id}/intelligence")
def get_document_intelligence(
    document_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Extract structured classification, title, entities, and OCR status for an authorized document."""
    doc, _case, _access = get_document_with_acl(
        db, document_id=document_id, user=current_user, request=request, audit_view=False
    )
    plain = decrypt_text(doc.extracted_text) or ""
    detected_type, doc_title = classify_legal_document(plain, doc.file_name, doc.type)
    entities = extract_legal_entities(plain, doc.file_name)
    record_audit(
        db,
        user_id=current_user.user_id,
        action="DOCUMENT_INTELLIGENCE_VIEWED",
        resource_id=doc.document_id,
        details=f"type={detected_type}, lang={doc.language}",
        request=request,
    )
    return {
        "document_id": doc.document_id,
        "case_id": doc.case_id,
        "file_name": doc.file_name,
        "detected_type": detected_type,
        "document_title": doc_title,
        "language": doc.language,
        "ocr_status": doc.status,
        "ocr_uncertain": doc.status != "ocr_completed",
        "page_count": doc.page_count,
        "rag_status": doc.rag_status,
        "entities": entities,
        "ocr_capabilities": get_ocr_capabilities(),
    }


@router.get("/{document_id}/download")
def download_document_file(
    document_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    doc, _case, _access = get_document_with_acl(
        db, document_id=document_id, user=current_user, require_download=True, request=request
    )
    path = safe_resolve_storage_path(doc.file_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file not found.")
    raw_bytes = decrypt_bytes(path.read_bytes())
    safe_name = Path(doc.file_name or path.name).name.replace('"', "")
    media_type = mimetypes.guess_type(safe_name)[0] or "application/octet-stream"
    record_audit(
        db,
        user_id=current_user.user_id,
        action="DOCUMENT_DOWNLOADED",
        resource_id=doc.document_id,
        details=f"file={safe_name}",
        request=request,
    )
    return Response(
        content=raw_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )


@router.delete("/{document_id}")
def delete_document_endpoint(
    document_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    delete_case_document(db, document_id=document_id, user=current_user, request=request)
    return {"status": "deleted", "document_id": document_id}


@router.patch("/{document_id}/text", response_model=DocumentResponse)
def patch_document_text(
    document_id: int,
    payload: DocumentTextUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    doc, access = update_document_text(
        db, document_id=document_id, user=current_user, payload=payload, request=request
    )
    return to_document_response(doc, access)


@router.get("/{document_id}/permissions", response_model=list[DocumentPermissionResponse])
def get_document_acl(
    document_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return list_document_permissions(db, document_id=document_id, actor=current_user)


@router.put("/{document_id}/permissions", response_model=list[DocumentPermissionResponse])
def upsert_document_acl(
    document_id: int,
    payload: DocumentPermissionSetRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return set_document_permission(
        db, document_id=document_id, actor=current_user, payload=payload, request=request
    )
