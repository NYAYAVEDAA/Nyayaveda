"""API routes for Module 13 & Phase 7: Intelligent Legal Drafting, Validation, Versioning & Export."""

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.agents.legal_drafting_agent import (
    compare_draft_versions,
    delete_draft_autosave,
    execute_drafting_tool,
    export_internal_source_report_bytes,
    generate_ai_draft,
    get_case_drafting_intelligence,
    get_draft_autosave,
    get_draft_detail,
    get_draft_quality_review,
    improve_ai_draft,
    list_case_drafts,
    list_draft_versions,
    restore_draft_version,
    review_ai_draft,
    to_draft_response,
    to_version_response,
    update_ai_draft,
    upsert_draft_autosave,
)
from app.core.permissions import Role, require_roles
from app.db.models import User
from app.db.session import get_db
from app.schemas.rag_draft_report import (
    AIDraftResponse,
    DraftAutosaveRequest,
    DraftAutosaveResponse,
    DraftCompareResponse,
    DraftGenerateRequest,
    DraftImproveRequest,
    DraftQualityResponse,
    DraftReviewRequest,
    DraftTemplateResponse,
    DraftToolRequest,
    DraftToolResponse,
    DraftUpdateRequest,
    DraftVersionResponse,
)
from app.services.draft_export_service import export_draft_bytes
from app.services.draft_template_service import list_templates

router = APIRouter(prefix="/drafts", tags=["Module 13 & Phase 7: Intelligent Legal Drafting"])


@router.get("/templates", response_model=list[DraftTemplateResponse])
def get_draft_templates(
    _current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
):
    """List configurable Indian legal document templates, sections, placeholders, and validation rules."""
    return [
        DraftTemplateResponse(
            template_id=t.template_id,
            document_type=t.document_type,
            template_version=t.template_version,
            jurisdiction=t.jurisdiction,
            required_sections=list(t.required_sections),
            optional_sections=list(t.optional_sections),
            required_fields=list(t.required_fields),
            placeholder_fields=list(t.placeholder_fields),
            validation_rules=list(t.validation_rules),
            description=t.description,
        )
        for t in list_templates()
    ]


@router.get("/cases/{case_id}/intelligence")
def get_drafting_intelligence(
    case_id: int,
    document_type: str = Query(default="Petition", max_length=120),
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Return structured case representation & 4-tier missing information checklist for the Drafting Studio."""
    return get_case_drafting_intelligence(
        db, case_id=case_id, user=current_user, document_type=document_type
    )


@router.post("/cases/{case_id}/generate", response_model=AIDraftResponse, status_code=status.HTTP_201_CREATED)
def create_ai_draft(
    case_id: int,
    payload: DraftGenerateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    draft = generate_ai_draft(db, case_id=case_id, user=current_user, payload=payload, request=request)
    return to_draft_response(draft)


@router.get("/cases/{case_id}", response_model=list[AIDraftResponse])
def get_case_drafts(
    case_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return [to_draft_response(d) for d in list_case_drafts(db, case_id=case_id, user=current_user)]


@router.get("/{draft_id}", response_model=AIDraftResponse)
def get_single_draft(
    draft_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    draft = get_draft_detail(db, draft_id=draft_id, user=current_user)
    return to_draft_response(draft)


@router.patch("/{draft_id}", response_model=AIDraftResponse)
def edit_draft(
    draft_id: int,
    payload: DraftUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    draft = update_ai_draft(db, draft_id=draft_id, user=current_user, payload=payload, request=request)
    return to_draft_response(draft)


@router.post("/{draft_id}/improve", response_model=AIDraftResponse)
def improve_draft(
    draft_id: int,
    payload: DraftImproveRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Apply AI draft improvement action creating a new immutable draft version."""
    draft = improve_ai_draft(db, draft_id=draft_id, user=current_user, payload=payload, request=request)
    return to_draft_response(draft)


@router.get("/{draft_id}/versions", response_model=list[DraftVersionResponse])
def get_draft_versions(
    draft_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return [to_version_response(v) for v in list_draft_versions(db, draft_id=draft_id, user=current_user)]


@router.get("/{draft_id}/compare", response_model=DraftCompareResponse)
def compare_versions(
    draft_id: int,
    from_version: int = Query(ge=1),
    to_version: int = Query(ge=1),
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return compare_draft_versions(
        db, draft_id=draft_id, from_version=from_version, to_version=to_version, user=current_user
    )


@router.post("/{draft_id}/versions/{version_number}/restore", response_model=AIDraftResponse)
def restore_version(
    draft_id: int,
    version_number: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    draft = restore_draft_version(
        db, draft_id=draft_id, version_number=version_number, user=current_user, request=request
    )
    return to_draft_response(draft)


@router.post("/{draft_id}/review", response_model=AIDraftResponse)
def review_draft(
    draft_id: int,
    payload: DraftReviewRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    draft = review_ai_draft(db, draft_id=draft_id, reviewer=current_user, payload=payload, request=request)
    return to_draft_response(draft)


@router.get("/{draft_id}/export")
def export_draft(
    draft_id: int,
    format: str = Query(default="docx", pattern="^(docx|pdf)$"),
    version_number: int | None = Query(default=None, ge=1),
    request: Request = None,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Export lawyer-approved draft version as DOCX or PDF with headers, footers & annexure tables."""
    content, media_type, filename = export_draft_bytes(
        db,
        draft_id=draft_id,
        user=current_user,
        export_format=format,
        version_number=version_number,
        request=request,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{draft_id}/quality", response_model=DraftQualityResponse)
def get_draft_quality(
    draft_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Run transparent 14-point rule-based Draft Quality Review (not a win probability score)."""
    return get_draft_quality_review(db, draft_id=draft_id, user=current_user)


@router.post("/{draft_id}/tools", response_model=DraftToolResponse)
def run_draft_tool(
    draft_id: int,
    payload: DraftToolRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Run one of the 10 intelligent drafting tools locally with honest engine_source attribution."""
    return execute_drafting_tool(db, draft_id=draft_id, user=current_user, payload=payload, request=request)


@router.get("/{draft_id}/autosave", response_model=DraftAutosaveResponse | None)
def read_draft_autosave(
    draft_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Fetch the authenticated user's encrypted working autosave (strictly isolated per user)."""
    return get_draft_autosave(db, draft_id=draft_id, user=current_user)


@router.put("/{draft_id}/autosave", response_model=DraftAutosaveResponse)
def save_draft_autosave(
    draft_id: int,
    payload: DraftAutosaveRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Persist encrypted working copy with optimistic conflict protection without modifying immutable versions."""
    return upsert_draft_autosave(db, draft_id=draft_id, user=current_user, payload=payload, request=request)


@router.delete("/{draft_id}/autosave")
def clear_draft_autosave(
    draft_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Delete the authenticated user's working autosave copy."""
    return delete_draft_autosave(db, draft_id=draft_id, user=current_user)


@router.get("/{draft_id}/export-report")
def export_draft_internal_report(
    draft_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Export a separate internal lawyer source & 14-point quality review report DOCX."""
    content, media_type, filename = export_internal_source_report_bytes(
        db, draft_id=draft_id, user=current_user, request=request
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
