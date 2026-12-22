"""Shared helpers for permission-aware case context assembly, OpenRouter calls, and AI_RUNS logging."""

from datetime import datetime, timezone
import json
import re
import time
from typing import Any

import httpx
from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.encryption import decrypt_text
from app.core.metrics import record_ai_metric
from app.core.permissions import Role
from app.db.models import AIRun, Case, CaseMember, Document, User
from app.schemas.intelligence import AgentRunDetailResponse
from app.services.case_service import assert_case_access, load_case_or_404
from app.services.document_service import list_case_documents, resolve_document_access
from app.services.llm_router import redact_sensitive_pii, route_json_completion

_ORIG_HTTPX_POST = httpx.post


def get_document_plain_text(doc: Document) -> str:
    """Decrypt a Document's extracted_text safely without mutating the ORM column."""
    return decrypt_text(doc.extracted_text) or ""


def redact_sensitive_pii(text: str) -> str:
    """Mask common Indian PII/financial identifiers prior to external LLM transmission."""
    if not text:
        return text
    redacted = re.sub(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b", "[REDACTED_AADHAAR]", text)
    redacted = re.sub(r"\b[A-Z]{5}\d{4}[A-Z]\b", "[REDACTED_PAN]", redacted)
    redacted = re.sub(r"\b\d{12,16}\b", "[REDACTED_ACCOUNT_NO]", redacted)
    redacted = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[REDACTED_EMAIL]", redacted)
    redacted = re.sub(r"(?:\+91[\-\s]?)?\b[6-9]\d{9}\b", "[REDACTED_PHONE]", redacted)
    return redacted


def is_user_authorized_for_run(db: Session, run: AIRun, case: Case, user: User) -> bool:
    """Verify the user has view rights to every source document and live PLKI approval referenced by an AIRun."""
    try:
        input_meta = json.loads(run.input_ref or "{}")
    except Exception:
        input_meta = {}

    # Even owners/admins must not pull cached AI outputs whose PLKI approvals were explicitly revoked!
    plki_refs = input_meta.get("approved_plki_refs")
    if isinstance(plki_refs, list) and plki_refs:
        from app.db.models.knowledge import CaseApproval
        from app.services.knowledge_access import visible

        live_visible = {(r.id, r.revision) for r in visible(db, user, archived=False)}
        for item in plki_refs:
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                return False
            ref_id, rev = item[0], item[1]
            if (ref_id, rev) not in live_visible:
                return False
            still_approved = db.scalar(
                select(CaseApproval.approval_id).where(
                    CaseApproval.case_id == case.case_id,
                    CaseApproval.ref_id == ref_id,
                    CaseApproval.revision == rev,
                    CaseApproval.approved_by == user.user_id,
                    CaseApproval.status == "approved",
                )
            )
            if still_approved is None:
                return False

    if user.role == Role.ADMIN.value or case.owner_id == user.user_id or run.triggered_by == user.user_id:
        return True

    cm = db.scalar(
        select(CaseMember).where(CaseMember.case_id == case.case_id, CaseMember.user_id == user.user_id)
    )
    if cm is not None and cm.access_status == "revoked":
        return False

    doc_ids = input_meta.get("authorized_docs")
    if isinstance(doc_ids, list) and doc_ids:
        for did in doc_ids:
            doc = db.get(Document, did)
            if doc is None:
                if cm is None or cm.access_status != "active":
                    return False
                continue
            if not resolve_document_access(db, doc, case, user).can_view:
                return False
    return True


def get_authorized_case_context(
    db: Session,
    *,
    case_id: int,
    user: User,
) -> tuple[Case, list[Document]]:
    """Verify case access and return only documents the user is permitted to view."""
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    visible = list_case_documents(db, case_id=case.case_id, user=user)
    return case, [doc for doc, _access in visible]


def get_latest_agent_output(
    db: Session,
    *,
    case_id: int,
    agent_key: str,
    user: User | None = None,
) -> dict[str, Any] | None:
    """Fetch the most recent authorized structured JSON output for a given agent on a case."""
    runs = db.scalars(
        select(AIRun)
        .where(AIRun.case_id == case_id, AIRun.agent == agent_key, AIRun.status == "completed")
        .order_by(AIRun.run_id.desc())
        .limit(20)
    ).all()
    if not runs:
        return None
    case = load_case_or_404(db, case_id) if user is not None else None
    for run in runs:
        if run.review_status == "rejected":
            continue
        if user is not None and case is not None and not is_user_authorized_for_run(db, run, case, user):
            continue
        raw_ref = (
            run.reviewed_output_ref
            if run.review_status in {"verified", "corrected"} and run.reviewed_output_ref
            else run.output_ref
        )
        if not raw_ref:
            continue
        try:
            return json.loads(raw_ref)
        except Exception:
            continue
    return None


def call_openrouter_json(
    *,
    system_prompt: str,
    user_prompt: str,
    timeout: float = 25.0,
    confidential: bool = False,
    agent_key: str = "general_ai",
    required_keys: tuple[str, ...] = (),
) -> dict[str, Any] | None:
    """Invoke centralized sequential multi-model LLM router expecting strict JSON output; respects privacy controls."""
    # Preserve monkeypatch compatibility when tests patch app.agents.llm_helper.httpx.post
    custom_post = httpx.post if httpx.post is not _ORIG_HTTPX_POST else None
    return route_json_completion(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        agent_key=agent_key,
        required_keys=required_keys,
        timeout=timeout,
        confidential=confidential,
        http_post=custom_post,
    )


def save_ai_run(
    db: Session,
    *,
    case_id: int,
    user: User,
    agent_key: str,
    agent_name: str,
    input_meta: dict[str, Any],
    output_json: str,
    output_summary: str,
    audit_action: str,
    request: Request | None = None,
) -> AgentRunDetailResponse:
    """Persist an AI agent run into AI_RUNS and record an AUDIT_LOGS entry."""
    run = AIRun(
        case_id=case_id,
        triggered_by=user.user_id,
        agent=agent_key,
        agent_name=agent_name,
        input_ref=json.dumps(input_meta),
        output_ref=output_json,
        output_summary=output_summary,
        status="completed",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    record_ai_metric(agent_key=agent_key, duration_ms=1.0, success=True)

    record_audit(
        db,
        user_id=user.user_id,
        action=audit_action,
        resource_id=f"case:{case_id}/run:{run.run_id}",
        details=f"agent={agent_key}",
        request=request,
    )

    return to_agent_run_detail(run)


def retrieve_agent_rag_context(
    db: Session,
    *,
    case_id: int,
    user: User,
    query: str,
    top_k: int = 6,
) -> tuple[str, list[dict[str, Any]]]:
    """Retrieve permission-filtered hybrid RAG excerpts for AI agents safely."""
    from app.services.rag_service import retrieve_authorized_rag_chunks

    citations, safe_context, _total_sources, _uncertainty, _mode = retrieve_authorized_rag_chunks(
        db,
        user=user,
        query=query,
        scope="case",
        case_id=case_id,
        top_k=top_k,
        audit_action=None,
    )
    cit_dicts = [c.model_dump() for c in citations]
    return safe_context, cit_dicts


def review_ai_run(
    db: Session,
    *,
    run_id: int,
    reviewer: User,
    review_status: str,
    corrected_output: dict[str, Any] | None = None,
    review_notes: str | None = None,
    request: Request | None = None,
) -> AgentRunDetailResponse:
    """Human-in-the-loop verification/correction preserving original immutable AI output_ref."""
    run = db.get(AIRun, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI run not found.")

    case = assert_case_access(db, load_case_or_404(db, run.case_id), reviewer)
    if not is_user_authorized_for_run(db, run, case, reviewer):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: you are not authorized to access or review this AI run.",
        )

    cm = db.scalar(
        select(CaseMember).where(CaseMember.case_id == case.case_id, CaseMember.user_id == reviewer.user_id)
    )
    is_lead = cm is not None and cm.role == "lead_counsel" and cm.access_status == "active"
    if (
        reviewer.role not in {Role.SENIOR.value, Role.ADVOCATE.value, Role.ADMIN.value}
        and case.owner_id != reviewer.user_id
        and not is_lead
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a qualified Advocate, Senior Lawyer, Lead Counsel, or Admin can verify AI intelligence.",
        )

    if review_status == "corrected":
        if not corrected_output:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="corrected_output JSON is required when review_status is 'corrected'.",
            )
        run.reviewed_output_ref = json.dumps(corrected_output)
    elif review_status == "verified" and corrected_output:
        run.reviewed_output_ref = json.dumps(corrected_output)

    run.review_status = review_status
    run.reviewed_by = reviewer.user_id
    run.reviewed_at = datetime.now(timezone.utc)
    if review_notes is not None:
        run.review_notes = review_notes.strip()

    db.commit()
    db.refresh(run)

    record_audit(
        db,
        user_id=reviewer.user_id,
        action="AI_RUN_REVIEWED",
        resource_id=f"case:{run.case_id}/run:{run.run_id}",
        details=f"agent={run.agent}, review_status={run.review_status}",
        request=request,
    )
    return to_agent_run_detail(run)


def to_agent_run_detail(run: AIRun) -> AgentRunDetailResponse:
    parsed = None
    if run.output_ref:
        try:
            parsed = json.loads(run.output_ref)
        except Exception:
            parsed = None
    reviewed_parsed = None
    if run.reviewed_output_ref:
        try:
            reviewed_parsed = json.loads(run.reviewed_output_ref)
        except Exception:
            reviewed_parsed = None
    return AgentRunDetailResponse(
        run_id=run.run_id,
        case_id=run.case_id,
        triggered_by=run.triggered_by,
        agent=run.agent,
        agent_name=run.agent_name,
        output_summary=run.output_summary,
        status=run.status,
        review_status=run.review_status,
        reviewed_by=run.reviewed_by,
        reviewed_at=run.reviewed_at,
        review_notes=run.review_notes,
        created_at=run.created_at,
        parsed_output=parsed,
        reviewed_output=reviewed_parsed,
    )
