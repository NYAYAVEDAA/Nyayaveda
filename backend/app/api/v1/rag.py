"""API routes for Module 12 & Phase 3: Permission-Aware Hybrid RAG Search."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.permissions import Role, require_roles
from app.db.models import User
from app.db.session import get_db
from app.schemas.rag_draft_report import RAGQueryRequest, RAGQueryResponse, RAGScopedSearchRequest
from app.services.case_service import assert_case_access, load_case_or_404
from app.services.document_service import list_case_documents
from app.services.note_service import list_case_notes
from app.services.rag_service import _sync_embeddings_for_sources, query_permission_aware_rag

router = APIRouter(prefix="/rag", tags=["Module 12: Permission-Aware RAG"])


@router.post("/cases/{case_id}/query", response_model=RAGQueryResponse)
def query_case_rag(
    case_id: int,
    payload: RAGQueryRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return query_permission_aware_rag(
        db,
        case_id=case_id,
        user=current_user,
        query=payload.query,
        top_k=payload.top_k,
        scope="case",
        request=request,
    )


@router.post("/search", response_model=RAGQueryResponse)
def scoped_rag_search(
    payload: RAGScopedSearchRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Permission-aware semantic + hybrid search across case, user, or organization scope."""
    return query_permission_aware_rag(
        db,
        case_id=payload.case_id,
        user=current_user,
        query=payload.query,
        top_k=payload.top_k,
        scope=payload.scope,
        firm_id=payload.firm_id,
        request=request,
    )


@router.post("/cases/{case_id}/reindex")
def reindex_case_rag(
    case_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    """Rebuild embeddings for authorized documents & notes in a case."""
    case = assert_case_access(db, load_case_or_404(db, case_id), current_user)
    docs = [(d, case) for d, _ in list_case_documents(db, case_id=case.case_id, user=current_user)]
    notes = [(n, case) for n, _ in list_case_notes(db, case_id=case.case_id, user=current_user)]
    _sync_embeddings_for_sources(db, docs_with_cases=docs, notes_with_cases=notes)
    record_audit(
        db,
        user_id=current_user.user_id,
        action="RAG_CASE_REINDEXED",
        resource_id=f"case:{case.case_id}",
        details=f"docs={len(docs)}, notes={len(notes)}",
        request=request,
    )
    return {"case_id": case.case_id, "indexed_docs": len(docs), "indexed_notes": len(notes)}
