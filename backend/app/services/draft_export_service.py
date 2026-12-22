"""Phase 7: Professional Legal Draft DOCX & PDF Export with Headers, Footers, Page Numbering & Source Tables."""

from io import BytesIO
import json

import docx
from app.services.pdf_render import LegalPDF
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Pt
from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.legal_drafting_agent import _assert_draft_access, _backfill_initial_version_if_missing
from app.core.audit import record_audit
from app.core.encryption import decrypt_text
from app.db.models import Case, DraftVersion, User


def _add_docx_page_number_run(paragraph) -> None:
    """Append native Word PAGE / NUMPAGES fields so exported DOCX renders dynamic page numbering."""
    run = paragraph.add_run("Page ")
    run.font.size = Pt(9)

    fld1 = parse_xml(r'<w:fldSimple xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" w:instr="PAGE"/>')
    paragraph._p.append(fld1)

    run2 = paragraph.add_run(" of ")
    run2.font.size = Pt(9)

    fld2 = parse_xml(r'<w:fldSimple xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" w:instr="NUMPAGES"/>')
    paragraph._p.append(fld2)


def export_draft_bytes(
    db: Session,
    *,
    draft_id: int,
    user: User,
    export_format: str,
    version_number: int | None = None,
    request: Request | None = None,
) -> tuple[bytes, str, str]:
    """Export an ACL-authorized, lawyer-approved legal draft version to formatted DOCX or PDF."""
    draft, case = _assert_draft_access(db, draft_id, user)
    _backfill_initial_version_if_missing(db, draft)

    target_vno = version_number or draft.current_version or 1
    ver = db.scalar(
        select(DraftVersion).where(
            DraftVersion.draft_id == draft.draft_id,
            DraftVersion.version_number == target_vno,
        )
    )
    if ver is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requested draft version not found.")

    if (ver.approval_status != "approved" or ver.review_status != "approved"
            or not ver.approved_by or not ver.approved_at
            or (target_vno == draft.current_version and draft.review_status != "approved")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only a lawyer-approved draft version can be exported. Approve the draft or select an approved version.",
        )

    plain_text = decrypt_text(ver.draft_content) or ""
    # Strip internal review / authority trace appendices from court-facing DOCX/PDF exports
    for sep in (
        "\n\n=== INTERNAL ADVOCATE REVIEW NOTES (REMOVE BEFORE FILING) ===",
        "\n\n=== INTERNAL AUTHORITY TRACE (DETACH BEFORE COURT FILING) ===",
    ):
        if sep in plain_text:
            plain_text = plain_text.split(sep, 1)[0].rstrip()
    from app.services.draft_validation_service import pending_fields
    if pending_fields(plain_text):
        raise HTTPException(status_code=422, detail="Resolve draft placeholders and request approval again.")
    try:
        refs = json.loads(ver.source_references_json or draft.source_references_json or "[]")
    except Exception:
        refs = []

    approver_label = f"Approved by User #{ver.approved_by or draft.approved_by or 'N/A'}"
    header_line = f"NYAYAVEDA | {draft.document_type} | Ref: {case.case_number or case.title} | v{ver.version_number}"
    footer_line = f"Advocate-Reviewed Draft ({approver_label}) — Must verify signatures & annexures prior to filing."
    safe_base = f"nyaya_veda_case_{case.case_id}_draft_{draft.draft_id}_v{ver.version_number}"

    from app.services.court_format import is_court_copy
    if is_court_copy(plain_text) and export_format in {"docx","pdf"}:
        from app.services.court_export import word_copy, pdf_copy
        data = word_copy(plain_text) if export_format=="docx" else pdf_copy(plain_text)
        mime = ("application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                if export_format=="docx" else "application/pdf")
        record_audit(db, user_id=user.user_id, action="AI_DRAFT_EXPORTED",
                     resource_id=f"case:{case.case_id}/draft:{draft.draft_id}/v:{ver.version_number}",
                     details=f"format={export_format}, layout=advocate", request=request)
        return data, mime, f"{safe_base}.{export_format}"

    if export_format == "docx":
        doc = docx.Document()
        section = doc.sections[0]
        section.header.paragraphs[0].text = header_line
        footer_p = section.footer.paragraphs[0]
        footer_p.text = f"{footer_line}   |   "
        _add_docx_page_number_run(footer_p)

        doc.add_heading(ver.title, level=0)
        meta_p = doc.add_paragraph(
            f"Forum / Jurisdiction: {draft.jurisdiction} | Language: {draft.language}\n"
            f"Case: {case.title} (#{case.case_id}) | Case/FIR Ref: {case.case_number or 'N/A'}\n"
            f"Version: v{ver.version_number} | Review Status: {ver.review_status.upper()}"
        )
        meta_p.runs[0].font.size = Pt(10)

        sec_num = 1
        for block in plain_text.split("\n\n"):
            cleaned = block.strip()
            if not cleaned:
                continue
            lines = cleaned.splitlines()
            first = lines[0]
            if len(first) <= 85 and first.isupper():
                doc.add_heading(first.rstrip(":"), level=1)
                sec_num += 1
                for ln in lines[1:]:
                    if ln.strip():
                        doc.add_paragraph(ln)
            else:
                for ln in lines:
                    if ln.strip():
                        doc.add_paragraph(ln)

        if refs:
            doc.add_heading("Source & Annexure Traceability Register", level=1)
            tbl = doc.add_table(rows=1, cols=4)
            tbl.style = "Table Grid"
            hdr_cells = tbl.rows[0].cells
            hdr_cells[0].text = "Category"
            hdr_cells[1].text = "Source Document / Authority"
            hdr_cells[2].text = "Page"
            hdr_cells[3].text = "Verification"
            for r in refs:
                row = tbl.add_row().cells
                row[0].text = str(r.get("claim_category", ""))
                row[1].text = str(r.get("source_name", ""))
                row[2].text = f"p.{r.get('page_no', 1)}"
                row[3].text = str(r.get("verification_status", ""))

        doc.add_heading("Advocate Verification & Signature", level=1)
        doc.add_paragraph("Place: ________________________    Date: ________________________")
        doc.add_paragraph("Signature of Instructing / Appearing Advocate: ________________________")

        buf = BytesIO()
        doc.save(buf)
        record_audit(
            db,
            user_id=user.user_id,
            action="AI_DRAFT_EXPORTED",
            resource_id=f"case:{case.case_id}/draft:{draft.draft_id}/v:{ver.version_number}",
            details="format=docx",
            request=request,
        )
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            f"{safe_base}.docx",
        )

    if export_format == "pdf":
        buf = BytesIO()
        pdf = LegalPDF(ver.title, header_line, footer_line)
        pdf.line_text(ver.title, 17, True)
        pdf.line_text(f"Jurisdiction: {draft.jurisdiction} | Language: {draft.language} | Version: {ver.version_number} | Status: {ver.review_status.upper()}", 9)
        for line in plain_text.splitlines():
            if line.isupper() and len(line)<=85:
                pdf.section(line)
            else:
                pdf.line_text(line)
        if refs:
            pdf.section("Source & Annexure Traceability Register")
            for i, ref in enumerate(refs, 1):
                pdf.line_text(f"{i}. {ref.get('claim_category', '')} | {ref.get('source_name', '')} | p.{ref.get('page_no', 1)} | {ref.get('verification_status', '')}", 9)
        pdf.section("Advocate Signature & Date: ________________________")
        buf.write(bytes(pdf.output()))
        record_audit(
            db,
            user_id=user.user_id,
            action="AI_DRAFT_EXPORTED",
            resource_id=f"case:{case.case_id}/draft:{draft.draft_id}/v:{ver.version_number}",
            details="format=pdf",
            request=request,
        )
        return buf.getvalue(), "application/pdf", f"{safe_base}.pdf"

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Unsupported export format. Use 'pdf' or 'docx'.",
    )
