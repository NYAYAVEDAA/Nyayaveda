"""Business logic for Module 10: Evidence Register & ACL-filtered Evidence Management."""

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit
from app.db.models import Document, EvidenceItem, User
from app.schemas.intelligence import (
    EvidenceItemCreateRequest,
    EvidenceItemResponse,
    EvidenceItemUpdateRequest,
)
from app.services.case_service import assert_case_access, load_case_or_404
from app.services.document_service import get_document_with_acl, resolve_document_access


def to_evidence_response(item: EvidenceItem) -> EvidenceItemResponse:
    return EvidenceItemResponse(
        evidence_id=item.evidence_id,
        case_id=item.case_id,
        document_id=item.document_id,
        document_name=item.document.file_name if item.document else None,
        created_by=item.created_by,
        title=item.title,
        evidence_type=item.evidence_type,
        description=item.description,
        linked_fact=item.linked_fact,
        linked_issue=item.linked_issue,
        strength=item.strength,
        status=item.status,
        uploaded_at=item.uploaded_at,
    )


def create_evidence_item(
    db: Session,
    *,
    case_id: int,
    user: User,
    payload: EvidenceItemCreateRequest,
    request: Request | None = None,
) -> EvidenceItem:
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    if payload.document_id is not None:
        doc, doc_case, _ = get_document_with_acl(db, document_id=payload.document_id, user=user)
        if doc_case.case_id != case.case_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Linked document does not belong to this case.",
            )

    item = EvidenceItem(
        case_id=case.case_id,
        document_id=payload.document_id,
        created_by=user.user_id,
        title=payload.title.strip(),
        evidence_type=payload.evidence_type.strip(),
        description=payload.description.strip(),
        linked_fact=payload.linked_fact.strip() if payload.linked_fact else None,
        linked_issue=payload.linked_issue.strip() if payload.linked_issue else None,
        strength=payload.strength,
        status="pending_review",
    )
    db.add(item)
    db.commit()

    loaded = db.scalar(
        select(EvidenceItem)
        .options(joinedload(EvidenceItem.document))
        .where(EvidenceItem.evidence_id == item.evidence_id)
    )
    record_audit(
        db,
        user_id=user.user_id,
        action="EVIDENCE_ITEM_CREATED",
        resource_id=f"case:{case.case_id}/evidence:{loaded.evidence_id}",
        details=f"title={loaded.title}",
        request=request,
    )
    return loaded


def list_case_evidence(db: Session, *, case_id: int, user: User) -> list[EvidenceItem]:
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    rows = db.scalars(
        select(EvidenceItem)
        .options(joinedload(EvidenceItem.document))
        .where(EvidenceItem.case_id == case.case_id)
        .order_by(EvidenceItem.evidence_id.desc())
    ).all()

    visible: list[EvidenceItem] = []
    for item in rows:
        if item.document_id is not None and item.document is not None:
            access = resolve_document_access(db, item.document, case, user)
            if not access.can_view:
                continue
        visible.append(item)
    return visible


def update_evidence_item(
    db: Session,
    *,
    evidence_id: int,
    user: User,
    payload: EvidenceItemUpdateRequest,
    request: Request | None = None,
) -> EvidenceItem:
    item = db.scalar(
        select(EvidenceItem)
        .options(joinedload(EvidenceItem.document))
        .where(EvidenceItem.evidence_id == evidence_id)
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence item not found.")

    case = assert_case_access(db, load_case_or_404(db, item.case_id), user)
    if item.document_id is not None and item.document is not None:
        access = resolve_document_access(db, item.document, case, user)
        if not access.can_view:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access Denied: linked document is restricted.",
            )

    if payload.status is not None:
        item.status = payload.status
    if payload.strength is not None:
        item.strength = payload.strength
    if payload.linked_fact is not None:
        item.linked_fact = payload.linked_fact.strip() or None
    if payload.linked_issue is not None:
        item.linked_issue = payload.linked_issue.strip() or None

    db.commit()
    db.refresh(item)

    record_audit(
        db,
        user_id=user.user_id,
        action="EVIDENCE_ITEM_UPDATED",
        resource_id=item.evidence_id,
        details=f"status={item.status}, strength={item.strength}",
        request=request,
    )
    return item
