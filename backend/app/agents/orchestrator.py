"""Phase 5 Central Multi-Agent AI Orchestrator with Planning, Parallel Execution, Validation & Failure Recovery."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone
import json
import logging
import re
from threading import Lock
import time
from typing import Any

from fastapi import HTTPException, Request, status
import httpx
from sqlalchemy import select, event
from sqlalchemy.orm import Session, sessionmaker

from app.agents.llm_helper import get_latest_agent_output, retrieve_agent_rag_context
from app.agents.registry import AGENT_REGISTRY, get_agent_definition
from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.permissions import Role
from app.db.models import AIRun, Case, CaseMember, Document, OrchestrationRun, User
from app.schemas.orchestration import (
    OrchestrateRequest,
    OrchestrationApproveRequest,
    OrchestrationRunResponse,
    OutputValidationReport,
    PlannedTask,
    SharedCaseContext,
)
from app.services.case_service import assert_case_access, load_case_or_404
from app.services.document_service import list_case_documents, resolve_document_access
from app.services.draft_template_service import detect_document_type_from_request

logger = logging.getLogger(__name__)
_SQLITE_THREAD_LOCK = Lock()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _detect_intent_and_agents(request_text: str) -> tuple[str, list[str]]:
    """Select only the agents necessary to satisfy the lawyer's request."""
    q = (request_text or "").lower()

    wants_draft = bool(
        re.search(
            r"\b(?:draft[a-z]*|petition[a-z]*|bail|affidavit[a-z]*|notice[a-z]*|reply|replies|opinion[a-z]*|suit[a-z]*|written\s+statement|agreement[a-z]*|memorandum\s+of\s+understanding|mou|civil\s+application)\b",
            q,
        )
    )
    wants_contradiction = bool(
        re.search(r"\b(?:contradict[a-z]*|conflict[a-z]*|gaps?|missing|inconsisten[a-z]*|discrepanc[a-z]*|compar[a-z]*)\b", q)
    )
    wants_evidence = bool(
        re.search(r"\b(?:evidence[a-z]*|proofs?|admissib[a-z]*|exhibits?|receipts?|corroborat[a-z]*|map(?:ping)?)\b", q)
    )
    wants_research = bool(
        re.search(r"\b(?:research[a-z]*|statutes?|sections?|precedents?|case law|judgments?|act|bnss|bns|ipc|crpc)\b", q)
    )
    wants_full = bool(
        re.search(r"\b(?:full|complete|comprehensive|analy[sz](?:e|ing|is)|summar[a-z]*|dossier|everything|prepare case)\b", q)
    )

    selected: list[str] = ["case_understanding"]
    intent = "case_understanding"

    if wants_draft and (wants_full or not (wants_contradiction or wants_evidence or wants_research)):
        # "Analyze this case and prepare a legal draft" -> full analytical basis + legal_drafting
        selected.extend(["evidence_mapping", "gap_contradiction", "legal_research", "legal_drafting"])
        intent = "analyze_and_draft"
    elif wants_draft:
        if wants_evidence:
            selected.append("evidence_mapping")
        if wants_contradiction:
            selected.append("gap_contradiction")
        selected.extend(["legal_research", "legal_drafting"])
        intent = "targeted_draft"
    elif wants_full:
        selected.extend(["evidence_mapping", "gap_contradiction", "legal_research"])
        intent = "full_case_analysis"
    else:
        if wants_evidence:
            selected.append("evidence_mapping")
        if wants_contradiction:
            selected.append("gap_contradiction")
        if wants_research:
            selected.append("legal_research")
        if len(selected) > 1:
            intent = "+".join(selected[1:])

    # Deduplicate while preserving registry dependency order
    ordered: list[str] = []
    for key in ("case_understanding", "evidence_mapping", "gap_contradiction", "legal_research", "legal_drafting"):
        if key in selected:
            ordered.append(key)
    return intent, ordered


def build_execution_plan(request_text: str) -> tuple[str, list[PlannedTask]]:
    """Convert a lawyer's prompt into an ordered, dependency-linked DAG execution plan."""
    intent, agent_keys = _detect_intent_and_agents(request_text)
    selected_set = set(agent_keys)
    purposes = {
        "case_understanding": "Classify documents, extract parties/entities, typed facts, and chronological timeline",
        "evidence_mapping": "Classify documentary evidence, link to legal issues, and flag review items",
        "gap_contradiction": "Detect conflicting dates/amounts/statements and missing evidentiary records",
        "legal_research": "Identify applicable Indian statutes and landmark precedents",
        "legal_drafting": "Generate formal legal draft from verified case analysis and citations",
    }

    tasks: list[PlannedTask] = []
    for idx, key in enumerate(agent_keys, start=1):
        defn = get_agent_definition(key)
        deps = [d for d in defn.dependencies if d in selected_set]
        tasks.append(
            PlannedTask(
                task_id=f"task_{idx}_{key}",
                agent_key=key,
                agent_name=defn.agent_name,
                purpose=purposes[key],
                depends_on=deps,
                status="pending",
            )
        )
    return intent, tasks


def _build_shared_context(db: Session, *, case: Case, user: User, query: str) -> SharedCaseContext:
    """Assemble permission-filtered SharedCaseContext grounded in current user's ACLs & RAG."""
    visible_docs = list_case_documents(db, case_id=case.case_id, user=user)
    doc_ids = [d.document_id for d, _ in visible_docs]
    doc_names = [d.file_name for d, _ in visible_docs]

    _rag_text, rag_cits = retrieve_agent_rag_context(
        db, case_id=case.case_id, user=user, query=query, top_k=6
    )

    m8 = get_latest_agent_output(db, case_id=case.case_id, agent_key="case_understanding", user=user)
    m9 = get_latest_agent_output(db, case_id=case.case_id, agent_key="legal_research", user=user)
    m10 = get_latest_agent_output(db, case_id=case.case_id, agent_key="evidence_mapping", user=user)
    m11 = get_latest_agent_output(db, case_id=case.case_id, agent_key="gap_contradiction", user=user)

    reviewed_runs = db.scalars(
        select(AIRun).where(
            AIRun.case_id == case.case_id,
            AIRun.review_status.in_(["verified", "corrected"]),
        )
    ).all()

    return SharedCaseContext(
        case_id=case.case_id,
        user_id=user.user_id,
        authorized_doc_ids=doc_ids,
        authorized_doc_names=doc_names,
        rag_citations=rag_cits,
        extracted_facts=(m8 or {}).get("structured_facts") or (m8 or {}).get("key_facts") or [],
        chronology=(m8 or {}).get("timeline") or [],
        legal_issues=(m8 or {}).get("legal_issues") or [],
        evidence_findings=(m10 or {}).get("evidence_matrix") or [],
        contradictions=(m11 or {}).get("contradictions") or [],
        research_findings=m9,
        reviewed_run_ids=[r.run_id for r in reviewed_runs],
    )


def _refresh_shared_context_from_outputs(ctx: SharedCaseContext, outputs: dict[str, dict[str, Any]]) -> SharedCaseContext:
    if "case_understanding" in outputs:
        m8 = outputs["case_understanding"]
        ctx.extracted_facts = m8.get("structured_facts") or m8.get("key_facts") or ctx.extracted_facts
        ctx.chronology = m8.get("timeline") or ctx.chronology
        ctx.legal_issues = m8.get("legal_issues") or ctx.legal_issues
    if "evidence_mapping" in outputs:
        ctx.evidence_findings = outputs["evidence_mapping"].get("evidence_matrix") or ctx.evidence_findings
    if "gap_contradiction" in outputs:
        ctx.contradictions = outputs["gap_contradiction"].get("contradictions") or ctx.contradictions
    if "legal_research" in outputs:
        ctx.research_findings = outputs["legal_research"]
    return ctx


def validate_consolidated_outputs(
    *,
    plan: list[PlannedTask],
    outputs: dict[str, dict[str, Any]],
    ctx: SharedCaseContext,
) -> OutputValidationReport:
    """Validate schema compliance, authorized document & page references, conflicts, and verification status."""
    valid_sources = set(ctx.authorized_doc_names) | {"Case Description", "Case Record"}
    missing_outputs: list[str] = []
    unsupported_claims: list[str] = []
    conflicting_findings: list[str] = []
    uncertainty_notes: list[str] = []
    verified_findings: list[str] = []
    unverified_findings: list[str] = []
    doc_refs_ok = True
    page_refs_ok = True

    for task in plan:
        if task.status in {"failed", "cancelled"}:
            missing_outputs.append(f"{task.agent_name}: {task.status} ({task.error or 'incomplete'})")
            continue
        if task.status == "waiting_for_approval":
            uncertainty_notes.append(f"{task.agent_name} is awaiting qualified lawyer approval before execution.")
            continue
        if task.status != "completed" or task.agent_key not in outputs:
            missing_outputs.append(f"{task.agent_name}: output not produced")
            continue

        out = outputs[task.agent_key]
        # Schema validation against registry output_schema
        try:
            defn = get_agent_definition(task.agent_key)
            defn.output_schema.model_validate(out)
        except Exception as exc:
            unsupported_claims.append(f"{task.agent_name} schema check flagged: {type(exc).__name__}")

        if task.agent_key == "case_understanding":
            for t in out.get("timeline") or []:
                src = t.get("source_document")
                pno = t.get("page_no", 1)
                if src and src not in valid_sources:
                    doc_refs_ok = False
                    unsupported_claims.append(f"Timeline event cites unverified source '{src}'")
                if not isinstance(pno, int) or pno < 1:
                    page_refs_ok = False
                if t.get("status") == "date_conflict":
                    conflicting_findings.append(f"Date chronology conflict flagged in {src} (p.{pno}).")
            for mi in out.get("missing_information") or []:
                uncertainty_notes.append(f"Missing info: {mi.get('missing_item')} ({mi.get('reason')})")

        if task.agent_key == "evidence_mapping":
            for ev in out.get("evidence_matrix") or []:
                src = ev.get("source_document")
                pno = ev.get("page_no", 1)
                if src and src not in valid_sources:
                    doc_refs_ok = False
                    unsupported_claims.append(f"Evidence entry cites non-authorized source '{src}'")
                if not isinstance(pno, int) or pno < 1:
                    page_refs_ok = False
            if (out.get("contradictory_evidence_count") or 0) > 0:
                conflicting_findings.append(
                    f"EvidenceMapperAgent flagged {out['contradictory_evidence_count']} potentially contradictory item(s)."
                )

        if task.agent_key == "gap_contradiction":
            for con in out.get("contradictions") or []:
                conflicting_findings.append(
                    f"Contradiction ({con.get('confidence', 'medium')} confidence): {con.get('topic')} "
                    f"[{con.get('source_a')} p.{con.get('page_a', 1)} vs {con.get('source_b')} p.{con.get('page_b', 1)}]"
                )

        rev_status = str(out.get("review_status") or ("verified" if task.run_id in ctx.reviewed_run_ids else "unverified"))
        if rev_status in {"verified", "corrected"}:
            verified_findings.append(f"{task.agent_name} findings verified by human counsel.")
        else:
            unverified_findings.append(f"{task.agent_name} output is AI-generated and unverified.")

    if not ctx.authorized_doc_ids:
        uncertainty_notes.append("No authorized case documents uploaded; conclusions rely strictly on case metadata.")

    return OutputValidationReport(
        is_valid=not missing_outputs and doc_refs_ok and page_refs_ok and not unsupported_claims,
        missing_outputs=missing_outputs,
        unsupported_claims=unsupported_claims,
        conflicting_findings=conflicting_findings,
        document_refs_verified=doc_refs_ok,
        page_refs_verified=page_refs_ok,
        uncertainty_notes=uncertainty_notes,
        verified_findings=verified_findings,
        unverified_findings=unverified_findings,
    )


def _is_transient_error(exc: Exception) -> bool:
    if isinstance(exc, HTTPException):
        return exc.status_code >= 500 or exc.status_code == 429
    return isinstance(exc, (TimeoutError, FuturesTimeoutError, httpx.HTTPError, ConnectionError, OSError, RuntimeError))


def _execute_single_agent_task(
    *,
    bind,
    case_id: int,
    user_id: int,
    task: PlannedTask,
    focus_instructions: str,
    document_type: str,
    language: str,
    max_retries: int,
    timeout_seconds: float,
) -> tuple[PlannedTask, dict[str, Any] | None]:
    """Run one agent inside a worker session with bounded retry handling."""
    task_copy = task.model_copy()
    defn = get_agent_definition(task_copy.agent_key)
    worker_session_factory = sessionmaker(autocommit=False, autoflush=False, bind=bind)
    is_sqlite = getattr(getattr(bind, "dialect", None), "name", "") == "sqlite"

    def _run_once() -> dict[str, Any]:
        with worker_session_factory() as wdb:
            @event.listens_for(wdb, "before_commit")
            def check_deadline(_session):
                if time.monotonic() - t0 >= timeout_seconds:
                    raise TimeoutError(f"Task timed out after {timeout_seconds}s.")

            wuser = wdb.get(User, user_id)
            if wuser is None:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")
            if wuser.role not in defn.required_roles:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Role not permitted for agent.")
            if is_sqlite:
                with _SQLITE_THREAD_LOCK:
                    return defn.executor(
                        wdb,
                        case_id=case_id,
                        user=wuser,
                        focus_instructions=focus_instructions,
                        document_type=document_type,
                        language=language,
                    )
            return defn.executor(
                wdb,
                case_id=case_id,
                user=wuser,
                focus_instructions=focus_instructions,
                document_type=document_type,
                language=language,
            )

    t0 = time.monotonic()
    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 2):
        task_copy.attempts = attempt
        try:
            if time.monotonic() - t0 >= timeout_seconds:
                raise TimeoutError(f"Task timed out after {timeout_seconds}s.")
            res = _run_once()
            elapsed = time.monotonic() - t0
            if elapsed > timeout_seconds:
                task_copy.status = "failed"
                task_copy.error = f"Task timed out after {timeout_seconds}s."
                task_copy.duration_ms = int(elapsed * 1000)
                return task_copy, None
            task_copy.status = "completed"
            task_copy.run_id = res.get("run_id")
            task_copy.draft_id = res.get("draft_id")
            task_copy.error = None
            task_copy.duration_ms = int(elapsed * 1000)
            return task_copy, res.get("parsed_output")
        except Exception as exc:
            last_exc = exc
            if time.monotonic() - t0 >= timeout_seconds or not _is_transient_error(exc) or attempt > max_retries:
                break
            time.sleep(min(0.2 * attempt, 1.0))

    task_copy.status = "failed"
    task_copy.error = str(getattr(last_exc, "detail", None) or last_exc or "Agent execution failed")[:300]
    task_copy.duration_ms = int((time.monotonic() - t0) * 1000)
    logger.warning("Orchestrator task %s failed (%s)", task_copy.agent_key, type(last_exc).__name__)
    return task_copy, None


def _execute_plan_waves(
    db: Session,
    *,
    orch: OrchestrationRun,
    user: User,
    plan: list[PlannedTask],
    ctx: SharedCaseContext,
    existing_outputs: dict[str, dict[str, Any]],
    focus_instructions: str,
    document_type: str,
    language: str,
    respect_approval_gate: bool,
) -> tuple[list[PlannedTask], dict[str, dict[str, Any]]]:
    """Execute ready tasks wave by wave (sequential for dependencies, parallel for independent agents)."""
    settings = get_settings()
    bind = db.get_bind()
    outputs = dict(existing_outputs)
    max_steps = max(1, int(settings.ORCHESTRATOR_MAX_STEPS))
    step_count = 0

    while step_count < max_steps:
        db.refresh(orch)
        if orch.status == "cancelled":
            for t in plan:
                if t.status in {"pending", "waiting_for_approval"}:
                    t.status = "cancelled"
            break

        completed_keys = {t.agent_key for t in plan if t.status == "completed"}
        failed_keys = {t.agent_key for t in plan if t.status == "failed"}

        # Cascade dependency failure check (except if partial fallback context exists)
        ready_batch: list[PlannedTask] = []
        blocked_any = False
        for t in plan:
            if t.status != "pending":
                continue
            if any(dep in failed_keys for dep in t.depends_on):
                # Allow drafting only if case_understanding succeeded even if optional research failed?
                # No: preserve failure clarity by skipping dependent drafting unless dependencies succeeded.
                if "case_understanding" in failed_keys or t.agent_key == "legal_drafting":
                    t.status = "failed"
                    t.error = f"Skipped because prerequisite dependency failed ({', '.join(d for d in t.depends_on if d in failed_keys)})."
                    blocked_any = True
                    continue
            if all(dep in completed_keys for dep in t.depends_on):
                defn = get_agent_definition(t.agent_key)
                if respect_approval_gate and defn.requires_human_approval_gate and orch.review_status != "approved":
                    t.status = "waiting_for_approval"
                    blocked_any = True
                    continue
                ready_batch.append(t)

        if not ready_batch:
            if blocked_any:
                continue
            break

        for t in ready_batch:
            t.status = "running"
        orch.execution_plan_json = json.dumps([t.model_dump() for t in plan])
        db.commit()

        step_count += len(ready_batch)
        # SQLite writes are serialized. Waiting for another writer is not execution time.
        workers = 1 if bind.dialect.name == "sqlite" else min(4, len(ready_batch))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [
                (
                    t,
                    pool.submit(
                        _execute_single_agent_task,
                        bind=bind,
                        case_id=orch.case_id,
                        user_id=user.user_id,
                        task=t,
                        focus_instructions=focus_instructions,
                        document_type=document_type,
                        language=language,
                        max_retries=int(settings.ORCHESTRATOR_MAX_RETRIES),
                        timeout_seconds=float(settings.ORCHESTRATOR_TASK_TIMEOUT_SECONDS),
                    ),
                )
                for t in ready_batch
            ]
            for task_ref, fut in futures:
                try:
                    updated_task, out_payload = fut.result()  # Each task measures its own elapsed time.
                    task_ref.status = updated_task.status
                    task_ref.attempts = updated_task.attempts
                    task_ref.run_id = updated_task.run_id
                    task_ref.draft_id = updated_task.draft_id
                    task_ref.error = updated_task.error
                    task_ref.duration_ms = updated_task.duration_ms
                    if out_payload is not None:
                        outputs[task_ref.agent_key] = out_payload
                        if task_ref.draft_id is not None:
                            ctx.draft_id = task_ref.draft_id
                except FuturesTimeoutError:
                    task_ref.status = "failed"
                    task_ref.error = f"Task timed out after {settings.ORCHESTRATOR_TASK_TIMEOUT_SECONDS}s."
                except Exception as exc:
                    task_ref.status = "failed"
                    task_ref.error = str(exc)[:300]

        ctx = _refresh_shared_context_from_outputs(ctx, outputs)
        orch.execution_plan_json = json.dumps([t.model_dump() for t in plan])
        orch.shared_context_json = ctx.model_dump_json()
        db.commit()

    return plan, outputs


def _finalize_orchestration_state(
    db: Session,
    *,
    orch: OrchestrationRun,
    plan: list[PlannedTask],
    ctx: SharedCaseContext,
    outputs: dict[str, dict[str, Any]],
    actor_user_id: int,
    request: Request | None = None,
) -> OrchestrationRunResponse:
    validation = validate_consolidated_outputs(plan=plan, outputs=outputs, ctx=ctx)

    statuses = {t.status for t in plan}
    if orch.status == "cancelled" or "cancelled" in statuses:
        orch.status = "cancelled"
        audit_action = "ORCHESTRATION_CANCELLED"
    elif "waiting_for_approval" in statuses and "failed" not in statuses:
        orch.status = "waiting_for_review"
        audit_action = "ORCHESTRATION_WAITING_FOR_REVIEW"
    elif "failed" in statuses and any(t.status == "completed" for t in plan):
        orch.status = "partially_completed"
        audit_action = "ORCHESTRATION_PARTIALLY_COMPLETED"
    elif "failed" in statuses:
        orch.status = "failed"
        audit_action = "ORCHESTRATION_FAILED"
    else:
        orch.status = "completed"
        audit_action = "ORCHESTRATION_COMPLETED"

    errors = [f"{t.agent_name}: {t.error}" for t in plan if t.status == "failed" and t.error]
    orch.error_summary = "; ".join(errors) if errors else None
    orch.execution_plan_json = json.dumps([t.model_dump() for t in plan])
    orch.shared_context_json = ctx.model_dump_json()
    orch.validation_report_json = validation.model_dump_json()

    try:
        prev_cons = json.loads(orch.consolidated_output_json or "{}")
    except Exception:
        prev_cons = {}
    consolidated_summary = (
        f"Intent={orch.detected_intent} | Status={orch.status} | "
        f"Completed={sum(1 for t in plan if t.status == 'completed')}/{len(plan)} agent(s) | "
        f"Review={orch.review_status}."
    )
    orch.consolidated_output_json = json.dumps(
        {
            "summary": consolidated_summary,
            "document_type": prev_cons.get("document_type") or "Bail Application",
            "language": prev_cons.get("language") or "English",
            "agents_executed": [t.agent_key for t in plan if t.status == "completed"],
            "agent_outputs": outputs,
            "draft_id": ctx.draft_id,
        }
    )
    if orch.status in {"completed", "partially_completed", "failed", "cancelled"}:
        orch.completed_at = _utcnow()

    db.commit()
    db.refresh(orch)

    record_audit(
        db,
        user_id=actor_user_id,
        action=audit_action,
        resource_id=f"case:{orch.case_id}/orchestration:{orch.orchestration_id}",
        details=f"intent={orch.detected_intent}, status={orch.status}, completed={sum(1 for t in plan if t.status == 'completed')}/{len(plan)}",
        request=request,
    )
    return to_orchestration_response(orch)


def start_orchestration(
    db: Session,
    *,
    case_id: int,
    user: User,
    payload: OrchestrateRequest,
    request: Request | None = None,
) -> OrchestrationRunResponse:
    """Create execution plan, build permission-filtered shared context, run agents, and validate results."""
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    intent, plan = build_execution_plan(payload.request_text)
    ctx = _build_shared_context(db, case=case, user=user, query=payload.request_text)

    inferred_doc_type = detect_document_type_from_request(payload.request_text)
    resolved_doc_type = (
        inferred_doc_type
        if payload.document_type == "Bail Application" and inferred_doc_type != "Bail Application"
        else payload.document_type
    )

    orch = OrchestrationRun(
        case_id=case.case_id,
        requested_by=user.user_id,
        user_request=payload.request_text.strip(),
        detected_intent=intent,
        status="running",
        execution_plan_json=json.dumps([t.model_dump() for t in plan]),
        shared_context_json=ctx.model_dump_json(),
        validation_report_json="{}",
        consolidated_output_json=json.dumps(
            {"document_type": resolved_doc_type, "language": payload.language, "agent_outputs": {}}
        ),
        review_status="unverified",
        started_at=_utcnow(),
    )
    db.add(orch)
    db.commit()
    db.refresh(orch)

    record_audit(
        db,
        user_id=user.user_id,
        action="ORCHESTRATION_STARTED",
        resource_id=f"case:{case.case_id}/orchestration:{orch.orchestration_id}",
        details=f"intent={intent}, tasks={len(plan)}",
        request=request,
    )

    plan, outputs = _execute_plan_waves(
        db,
        orch=orch,
        user=user,
        plan=plan,
        ctx=ctx,
        existing_outputs={},
        focus_instructions=payload.request_text.strip(),
        document_type=resolved_doc_type,
        language=payload.language,
        respect_approval_gate=payload.require_approval_before_draft,
    )
    return _finalize_orchestration_state(
        db,
        orch=orch,
        plan=plan,
        ctx=ctx,
        outputs=outputs,
        actor_user_id=user.user_id,
        request=request,
    )


def _is_user_authorized_for_orchestration(db: Session, orch: OrchestrationRun, case: Case, user: User) -> bool:
    if user.role == Role.ADMIN.value or case.owner_id == user.user_id or orch.requested_by == user.user_id:
        return True
    cm = db.scalar(
        select(CaseMember).where(CaseMember.case_id == case.case_id, CaseMember.user_id == user.user_id)
    )
    if cm is not None and cm.access_status == "revoked":
        return False
    try:
        ctx = json.loads(orch.shared_context_json or "{}")
    except Exception:
        ctx = {}
    for did in ctx.get("authorized_doc_ids") or []:
        doc = db.get(Document, did)
        if doc is None or not resolve_document_access(db, doc, case, user).can_view:
            return False
    return True


def _load_authorized_orchestration(db: Session, *, orchestration_id: int, user: User) -> tuple[OrchestrationRun, Case]:
    orch = db.get(OrchestrationRun, orchestration_id)
    if orch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Orchestration run not found.")
    case = assert_case_access(db, load_case_or_404(db, orch.case_id), user)
    if not _is_user_authorized_for_orchestration(db, orch, case, user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: orchestration references restricted case documents.",
        )
    return orch, case


def list_case_orchestrations(db: Session, *, case_id: int, user: User) -> list[OrchestrationRunResponse]:
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    rows = db.scalars(
        select(OrchestrationRun)
        .where(OrchestrationRun.case_id == case.case_id)
        .order_by(OrchestrationRun.orchestration_id.desc())
    ).all()
    return [
        to_orchestration_response(r)
        for r in rows
        if _is_user_authorized_for_orchestration(db, r, case, user)
    ]


def get_orchestration_detail(db: Session, *, orchestration_id: int, user: User) -> OrchestrationRunResponse:
    orch, _case = _load_authorized_orchestration(db, orchestration_id=orchestration_id, user=user)
    return to_orchestration_response(orch)


def approve_orchestration(
    db: Session,
    *,
    orchestration_id: int,
    reviewer: User,
    payload: OrchestrationApproveRequest,
    request: Request | None = None,
) -> OrchestrationRunResponse:
    """Human-in-the-loop lawyer approval/rejection (optionally resuming gated legal drafting)."""
    orch, case = _load_authorized_orchestration(db, orchestration_id=orchestration_id, user=reviewer)
    if orch.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cancelled orchestration cannot be approved.")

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
            detail="Only a Senior Lawyer, Advocate, Lead Counsel, or Admin can approve AI orchestration outputs.",
        )

    orch.review_status = payload.decision
    orch.approved_by = reviewer.user_id
    orch.approved_at = _utcnow()
    if payload.review_notes is not None:
        orch.review_notes = payload.review_notes.strip()

    plan = [PlannedTask(**t) for t in json.loads(orch.execution_plan_json or "[]")]
    ctx = SharedCaseContext(**json.loads(orch.shared_context_json or json.dumps({"case_id": case.case_id, "user_id": reviewer.user_id})))
    cons = json.loads(orch.consolidated_output_json or "{}")
    outputs = dict(cons.get("agent_outputs") or {})
    doc_type = cons.get("document_type") or "Bail Application"
    language = cons.get("language") or "English"

    if payload.decision == "rejected":
        for t in plan:
            if t.status == "waiting_for_approval":
                t.status = "cancelled"
        orch.status = "cancelled"
        db.commit()
        return _finalize_orchestration_state(
            db,
            orch=orch,
            plan=plan,
            ctx=ctx,
            outputs=outputs,
            actor_user_id=reviewer.user_id,
            request=request,
        )

    # Approved: also mark associated AIRuns verified when currently unverified
    for t in plan:
        if t.run_id:
            run_row = db.get(AIRun, t.run_id)
            if run_row and run_row.review_status == "unverified":
                run_row.review_status = "verified"
                run_row.reviewed_by = reviewer.user_id
                run_row.reviewed_at = _utcnow()
                run_row.review_notes = payload.review_notes or "Approved via Phase 5 AI Orchestrator."

    resumed_pending = False
    if payload.execute_pending_draft:
        for t in plan:
            if t.status == "waiting_for_approval":
                t.status = "pending"
                resumed_pending = True

    db.commit()
    record_audit(
        db,
        user_id=reviewer.user_id,
        action="ORCHESTRATION_APPROVED",
        resource_id=f"case:{orch.case_id}/orchestration:{orch.orchestration_id}",
        details=f"resumed_draft={resumed_pending}",
        request=request,
    )

    if resumed_pending:
        orch.status = "running"
        db.commit()
        plan, outputs = _execute_plan_waves(
            db,
            orch=orch,
            user=reviewer,
            plan=plan,
            ctx=ctx,
            existing_outputs=outputs,
            focus_instructions=orch.user_request,
            document_type=doc_type,
            language=language,
            respect_approval_gate=False,
        )
    return _finalize_orchestration_state(
        db,
        orch=orch,
        plan=plan,
        ctx=ctx,
        outputs=outputs,
        actor_user_id=reviewer.user_id,
        request=request,
    )


def retry_failed_orchestration(
    db: Session,
    *,
    orchestration_id: int,
    user: User,
    request: Request | None = None,
) -> OrchestrationRunResponse:
    """Re-run only failed/pending tasks without duplicating completed agent work."""
    orch, case = _load_authorized_orchestration(db, orchestration_id=orchestration_id, user=user)
    if orch.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cancelled orchestration cannot be retried.")

    plan = [PlannedTask(**t) for t in json.loads(orch.execution_plan_json or "[]")]
    ctx = SharedCaseContext(**json.loads(orch.shared_context_json or json.dumps({"case_id": case.case_id, "user_id": user.user_id})))
    cons = json.loads(orch.consolidated_output_json or "{}")
    outputs = dict(cons.get("agent_outputs") or {})
    doc_type = cons.get("document_type") or "Bail Application"
    language = cons.get("language") or "English"

    reset_count = 0
    for t in plan:
        if t.status == "failed":
            t.status = "pending"
            t.error = None
            reset_count += 1

    if reset_count == 0:
        return to_orchestration_response(orch)

    orch.status = "running"
    db.commit()
    record_audit(
        db,
        user_id=user.user_id,
        action="ORCHESTRATION_RETRIED",
        resource_id=f"case:{orch.case_id}/orchestration:{orch.orchestration_id}",
        details=f"reset_tasks={reset_count}",
        request=request,
    )

    plan, outputs = _execute_plan_waves(
        db,
        orch=orch,
        user=user,
        plan=plan,
        ctx=ctx,
        existing_outputs=outputs,
        focus_instructions=orch.user_request,
        document_type=doc_type,
        language=language,
        respect_approval_gate=(orch.review_status != "approved"),
    )
    return _finalize_orchestration_state(
        db,
        orch=orch,
        plan=plan,
        ctx=ctx,
        outputs=outputs,
        actor_user_id=user.user_id,
        request=request,
    )


def cancel_orchestration(
    db: Session,
    *,
    orchestration_id: int,
    user: User,
    request: Request | None = None,
) -> OrchestrationRunResponse:
    """Safely cancel an orchestration run and any unstarted tasks."""
    orch, case = _load_authorized_orchestration(db, orchestration_id=orchestration_id, user=user)
    if user.role != Role.ADMIN.value and user.user_id not in {case.owner_id, orch.requested_by}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the requester, case owner, or Admin can cancel this orchestration.",
        )

    plan = [PlannedTask(**t) for t in json.loads(orch.execution_plan_json or "[]")]
    for t in plan:
        if t.status in {"pending", "running", "waiting_for_approval"}:
            t.status = "cancelled"

    orch.status = "cancelled"
    orch.completed_at = _utcnow()
    orch.execution_plan_json = json.dumps([t.model_dump() for t in plan])
    db.commit()
    db.refresh(orch)

    record_audit(
        db,
        user_id=user.user_id,
        action="ORCHESTRATION_CANCELLED",
        resource_id=f"case:{orch.case_id}/orchestration:{orch.orchestration_id}",
        details="Cancelled by authorized user",
        request=request,
    )
    return to_orchestration_response(orch)


def to_orchestration_response(orch: OrchestrationRun) -> OrchestrationRunResponse:
    try:
        plan = [PlannedTask(**t) for t in json.loads(orch.execution_plan_json or "[]")]
    except Exception:
        plan = []
    try:
        ctx = SharedCaseContext(**json.loads(orch.shared_context_json)) if orch.shared_context_json else None
    except Exception:
        ctx = None
    try:
        val = OutputValidationReport(**json.loads(orch.validation_report_json)) if orch.validation_report_json else None
    except Exception:
        val = None
    try:
        cons = json.loads(orch.consolidated_output_json) if orch.consolidated_output_json else None
    except Exception:
        cons = None

    return OrchestrationRunResponse(
        orchestration_id=orch.orchestration_id,
        case_id=orch.case_id,
        requested_by=orch.requested_by,
        user_request=orch.user_request,
        detected_intent=orch.detected_intent,
        status=orch.status,
        review_status=orch.review_status,
        approved_by=orch.approved_by,
        approved_at=orch.approved_at,
        review_notes=orch.review_notes,
        error_summary=orch.error_summary,
        execution_plan=plan,
        shared_context=ctx,
        validation_report=val,
        consolidated_output=cons,
        started_at=orch.started_at,
        completed_at=orch.completed_at,
        created_at=orch.created_at,
    )


def private_review(mode, data):
    """Ephemeral review only. Never attach private excerpts to shared run history."""
    from app.agents.case_understanding_agent import private_dates
    from app.agents.evidence_mapper_agent import private_exhibits
    from app.agents.gap_contradiction_agent import private_gaps
    from app.agents.legal_drafting_agent import private_sources
    from app.core.config import get_settings
    handlers = {"intelligence": private_dates, "evidence": private_exhibits, "gaps": private_gaps}
    if get_settings().ENABLE_KNOWLEDGE_DRAFTING:
        handlers["drafting"] = private_sources
    return [line for key, fn in handlers.items() if mode in (key, "orchestrator") for line in fn(data["sources"])]
