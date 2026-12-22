"""Business logic for Module 14: Case Preparation Report & DOCX/PDF Export."""

from io import BytesIO
import json

import docx
from app.services.pdf_render import LegalPDF
from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.agents.llm_helper import get_latest_agent_output
from app.core.audit import record_audit
from app.core.permissions import Role
from app.db.models import Case, CaseMember, CaseReport, Document, User
from app.schemas.rag_draft_report import CaseReportResponse, CaseReportReviewRequest
from app.services.case_service import assert_case_access, load_case_or_404
from app.services.document_service import list_case_documents, resolve_document_access
from app.services.evidence_service import list_case_evidence


def to_report_response(r: CaseReport) -> CaseReportResponse:
    return CaseReportResponse(
        report_id=r.report_id,
        case_id=r.case_id,
        generated_by=r.generated_by,
        generator_name=r.generator.name if r.generator else None,
        analysis_summary=r.analysis_summary,
        research_summary=r.research_summary,
        evidence_summary=r.evidence_summary,
        issue_summary=r.issue_summary,
        ai_insights=r.ai_insights,
        report_status=r.report_status,
        reviewed_by=r.reviewed_by,
        reviewer_name=r.reviewer.name if r.reviewer else None,
        review_notes=r.review_notes,
        created_at=r.created_at,
        updated_at=r.updated_at,
    )


def _load_report_or_404(db: Session, report_id: int) -> CaseReport:
    report = db.scalar(
        select(CaseReport)
        .options(joinedload(CaseReport.generator), joinedload(CaseReport.reviewer))
        .where(CaseReport.report_id == report_id)
    )
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case report not found.")
    return report


def generate_case_report(
    db: Session,
    *,
    case_id: int,
    user: User,
    request: Request | None = None,
) -> CaseReport:
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    auth_docs = [d for d, _ in list_case_documents(db, case_id=case.case_id, user=user)]
    auth_ev = list_case_evidence(db, case_id=case.case_id, user=user)

    m8 = get_latest_agent_output(db, case_id=case.case_id, agent_key="case_understanding", user=user)
    m9 = get_latest_agent_output(db, case_id=case.case_id, agent_key="legal_research", user=user)
    m10 = get_latest_agent_output(db, case_id=case.case_id, agent_key="evidence_mapping", user=user)
    m11 = get_latest_agent_output(db, case_id=case.case_id, agent_key="gap_contradiction", user=user)

    # 1. Overview, Parties, Background, Facts, Chronology & Issues
    if m8:
        parties = ", ".join(f"{p.get('name')} ({p.get('role')})" for p in (m8.get("parties") or [])) or "N/A"
        facts = "\n".join(f"- {f}" for f in (m8.get("key_facts") or [])[:6])
        chronology = "\n".join(
            f"- {t.get('iso_date') or t.get('date')}: {t.get('event')} [{t.get('source_document')}, p.{t.get('page_no', 1)}]"
            for t in (m8.get("timeline") or [])[:10]
        )
        t_gaps = "\n".join(
            f"- {g.get('description')}" for g in (m8.get("timeline_gaps") or [])[:5]
        )
        doc_refs = ", ".join(m8.get("authorized_doc_names") or [d.file_name for d in auth_docs]) or "None"
        review_status_tag = str(m8.get("review_status") or "unverified").upper()
        analysis_summary = (
            f"Case Overview: {case.title} ({case.category}) | Court: {case.court_name or 'N/A'} | "
            f"No: {case.case_number or 'N/A'} | Intelligence Status: {review_status_tag}\n"
            f"Background: {case.description or 'N/A'}\n"
            f"Executive Summary: {m8.get('executive_summary', '')}\n"
            f"Parties: {parties}\n"
            f"Key Facts:\n{facts or '- None extracted'}\n\n"
            f"Chronology of Events:\n{chronology or '- No dated events'}\n"
            f"Timeline Gaps:\n{t_gaps or '- None detected'}\n"
            f"Document References: {doc_refs}"
        ).strip()
        issues = m8.get("legal_issues") or []
        issue_summary = (
            "\n".join(f"- [{i.get('priority', 'medium').upper()}] {i.get('legal_domain')}: {i.get('issue')}" for i in issues)
            or "No legal issues identified yet."
        )
    else:
        doc_refs = ", ".join(d.file_name for d in auth_docs) or "None"
        analysis_summary = (
            f"Case '{case.title}' ({case.category}) with {len(auth_docs)} authorized document(s) ({doc_refs}). "
            f"Description: {case.description or 'N/A'}"
        )
        issue_summary = f"Run Module 8 (Case Understanding Agent) to auto-extract structured issues for {case.category}."

    # 2. Research Summary
    if m9:
        laws = "\n".join(
            f"- {l.get('statute')} ({l.get('section')}): {l.get('relevance')}"
            for l in (m9.get("applicable_laws") or [])[:5]
        )
        precs = "\n".join(
            f"- {p.get('case_title')} [{p.get('citation')}]: {p.get('legal_principle')}"
            for p in (m9.get("precedents") or [])[:5]
        )
        research_summary = (
            f"{m9.get('research_summary', '')}\n\nApplicable Statutes:\n{laws or '- None'}\n\n"
            f"Precedents:\n{precs or '- None'}"
        ).strip()
    else:
        research_summary = "Legal Research Agent (Module 9) has not been executed yet."

    # 3. Evidence Summary
    ev_lines: list[str] = []
    if m10:
        ev_lines.append(m10.get("mapping_summary", ""))
        for row in (m10.get("evidence_matrix") or [])[:8]:
            ev_lines.append(
                f"- {row.get('title')} [{row.get('strength')}]: {row.get('linked_fact')} -> {row.get('linked_issue')}"
            )
    if auth_ev:
        ev_lines.append("\nRegistered Evidence Items:")
        for item in auth_ev:
            ev_lines.append(f"- {item.title} ({item.status}, {item.strength}): {item.description}")
    evidence_summary = "\n".join(ev_lines).strip() or "No evidence mapped or registered yet."

    # 4. AI Insights (Gaps, Contradictions, Missing Information & Items Requiring Lawyer Review)
    review_items: list[str] = []
    if m8:
        for mi in (m8.get("missing_information") or [])[:5]:
            review_items.append(f"- Missing: {mi.get('missing_item')} ({mi.get('reason')})")
    if m10:
        for ri in (m10.get("review_required_items") or [])[:5]:
            review_items.append(f"- Evidence Review: {ri}")

    if m11:
        gaps = "\n".join(
            f"- [{g.get('severity', 'medium').upper()}] {g.get('missing_item')}: {g.get('recommended_action')}"
            for g in (m11.get("information_gaps") or [])
        )
        contras = "\n".join(
            f"- [{c.get('severity', 'medium').upper()} | confidence={c.get('confidence', 'medium')}] "
            f"{c.get('topic')}: {c.get('source_a')} (p.{c.get('page_a', 1)}) vs {c.get('source_b')} (p.{c.get('page_b', 1)})"
            for c in (m11.get("contradictions") or [])
        )
        ai_insights = (
            f"{m11.get('analysis_summary', '')}\n\nInformation Gaps:\n{gaps or '- None flagged'}\n\n"
            f"Potential Contradictions:\n{contras or '- None flagged'}\n\n"
            f"Items Requiring Lawyer Review:\n"
            f"{chr(10).join(review_items) if review_items else '- Verify all unverified AI findings against original records.'}"
        ).strip()
    else:
        ai_insights = "Run Module 11 (Similarity, Gap & Contradiction Agent) for cross-document risk insights."

    report = CaseReport(
        case_id=case.case_id,
        generated_by=user.user_id,
        source_doc_ids=json.dumps([d.document_id for d in auth_docs]),
        analysis_summary=analysis_summary,
        research_summary=research_summary,
        evidence_summary=evidence_summary,
        issue_summary=issue_summary,
        ai_insights=ai_insights,
        report_status="generated",
    )
    db.add(report)
    db.commit()

    loaded = _load_report_or_404(db, report.report_id)
    record_audit(
        db,
        user_id=user.user_id,
        action="CASE_REPORT_GENERATED",
        resource_id=f"case:{case.case_id}/report:{loaded.report_id}",
        details="Compiled structured case preparation report",
        request=request,
    )
    return loaded


def _can_access_report(db: Session, report: CaseReport, case: Case, user: User) -> bool:
    if user.role == Role.ADMIN.value or case.owner_id == user.user_id:
        return True
    cm = db.scalar(
        select(CaseMember).where(CaseMember.case_id == case.case_id, CaseMember.user_id == user.user_id)
    )
    if cm is not None and cm.access_status != "active":
        return False

    try:
        doc_ids = json.loads(report.source_doc_ids)
    except (TypeError, ValueError):
        return False
    if not isinstance(doc_ids, list) or any(type(d) is not int for d in doc_ids):
        return False
    for did in doc_ids:
        doc = db.get(Document, did)
        if doc is None or doc.case_id != case.case_id or not resolve_document_access(db, doc, case, user).can_view:
            return False
    return True


def _assert_report_access(db: Session, report: CaseReport, case: Case, user: User) -> Case:
    assert_case_access(db, case, user)
    if not _can_access_report(db, report, case, user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: report references restricted case documents.",
        )
    return case


def list_case_reports(db: Session, *, case_id: int, user: User) -> list[CaseReport]:
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    reports = list(
        db.scalars(
            select(CaseReport)
            .options(joinedload(CaseReport.generator), joinedload(CaseReport.reviewer))
            .where(CaseReport.case_id == case.case_id)
            .order_by(CaseReport.report_id.desc())
        ).all()
    )
    return [r for r in reports if _can_access_report(db, r, case, user)]


def review_case_report(
    db: Session,
    *,
    report_id: int,
    reviewer: User,
    payload: CaseReportReviewRequest,
    request: Request | None = None,
) -> CaseReport:
    report = _load_report_or_404(db, report_id)
    _assert_report_access(db, report, load_case_or_404(db, report.case_id), reviewer)

    report.report_status = payload.report_status
    report.reviewed_by = reviewer.user_id
    if payload.review_notes is not None:
        report.review_notes = payload.review_notes.strip()
    db.commit()

    loaded = _load_report_or_404(db, report.report_id)
    record_audit(
        db,
        user_id=reviewer.user_id,
        action="CASE_REPORT_REVIEWED",
        resource_id=report.report_id,
        details=f"status={loaded.report_status}",
        request=request,
    )
    return loaded


def export_report_bytes(
    db: Session,
    *,
    report_id: int,
    user: User,
    export_format: str,
    request: Request | None = None,
) -> tuple[bytes, str, str]:
    """Build a downloadable DOCX or PDF file for a CaseReport."""
    report = _load_report_or_404(db, report_id)
    case: Case = _assert_report_access(db, report, load_case_or_404(db, report.case_id), user)

    sections = [
        ("1. Case Analysis & Key Facts", report.analysis_summary),
        ("2. Identified Legal Issues", report.issue_summary),
        ("3. Legal & Precedent Research", report.research_summary),
        ("4. Evidence Mapping & Register", report.evidence_summary),
        ("5. AI Insights: Gaps & Contradictions", report.ai_insights),
    ]

    if export_format == "docx":
        doc = docx.Document()
        doc.add_heading("NYAYAVEDA — CASE PREPARATION REPORT", level=0)
        doc.add_paragraph(
            f"Case: {case.title} (#{case.case_id}) | Category: {case.category}\n"
            f"Court: {case.court_name or 'N/A'} | Case No: {case.case_number or 'N/A'}\n"
            f"Report Status: {report.report_status.upper()} | Report ID: #{report.report_id}"
        )
        for heading, body in sections:
            doc.add_heading(heading, level=1)
            for line in body.splitlines():
                if line.strip():
                    doc.add_paragraph(line)
        doc.add_paragraph(
            "\nVerification Notice: Generated with NYAYAVEDA assistance. "
            "Must be reviewed and approved by a qualified advocate prior to court filing."
        )
        buf = BytesIO()
        doc.save(buf)
        record_audit(
            db,
            user_id=user.user_id,
            action="CASE_REPORT_EXPORTED",
            resource_id=report.report_id,
            details="format=docx",
            request=request,
        )
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            f"nyaya_veda_case_{case.case_id}_report_{report.report_id}.docx",
        )

    if export_format == "pdf":
        buf = BytesIO()
        pdf = LegalPDF(f"NYAYAVEDA Report #{report.report_id}", "NYAYAVEDA | CASE PREPARATION REPORT",
                       "AI-assisted dossier. Verify all citations and facts before filing.")
        pdf.line_text(case.title, 17, True)
        pdf.line_text(f"Category: {case.category} | Status: {report.report_status.upper()} | Report ID: {report.report_id}")
        for heading, body in sections:
            pdf.section(heading)
            for line in body.splitlines():
                pdf.line_text(line)
        buf.write(bytes(pdf.output()))
        record_audit(
            db,
            user_id=user.user_id,
            action="CASE_REPORT_EXPORTED",
            resource_id=report.report_id,
            details="format=pdf",
            request=request,
        )
        return (
            buf.getvalue(),
            "application/pdf",
            f"nyaya_veda_case_{case.case_id}_report_{report.report_id}.pdf",
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Unsupported export format. Use 'pdf' or 'docx'.",
    )
