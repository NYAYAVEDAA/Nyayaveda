"""Phase 7: Citation Verification, Source-Backbone Extraction & Automated Draft Validation Engine."""

import re
from typing import Any

from app.agents.legal_research_agent import INDIAN_LEGAL_KNOWLEDGE
from app.db.models import Case, Document
from app.services.draft_template_service import LegalTemplateDefinition, list_templates

# Historical Indian statutory enactments superseded by 2023 Criminal Law Reforms (w.e.f. 01-Jul-2024)
HISTORICAL_STATUTE_MAP: tuple[tuple[str, str, str], ...] = (
    (
        r"\b(?:indian\s+penal\s+code|ipc)\b|\bsec(?:tion)?\.?\s*420\b",
        "Indian Penal Code, 1860 (IPC)",
        "Historically applicable / repealed w.e.f. 01-Jul-2024; verify Bharatiya Nyaya Sanhita, 2023 (BNS) correspondence (e.g., Sec. 420 IPC -> Sec. 318 BNS).",
    ),
    (
        r"\b(?:cr\.?p\.?c\.?|code\s+of\s+criminal\s+procedure)\b|\bsec(?:tion)?\.?\s*438\b|\b41a\b",
        "Code of Criminal Procedure, 1973 (CrPC)",
        "Historically applicable / replaced by Bharatiya Nagarik Suraksha Sanhita, 2023 (BNSS) (e.g., Sec. 438 CrPC -> Sec. 482 BNSS).",
    ),
    (
        r"\b(?:indian\s+evidence\s+act|iea)\b|\bsec(?:tion)?\.?\s*65b\b",
        "Indian Evidence Act, 1872",
        "Replaced by Bharatiya Sakshya Adhiniyam, 2023 (BSA) (e.g., Sec. 65B Evidence Act -> Sec. 63 BSA).",
    ),
)

_CURATED_CITATIONS: dict[str, tuple[str, str]] = {}
_CURATED_CITATION_CODES: set[str] = set()
_CURATED_STATUTE_TOKENS: set[str] = {
    "bharatiya nyaya sanhita",
    "bns",
    "bharatiya nagarik suraksha sanhita",
    "bnss",
    "bharatiya sakshya adhiniyam",
    "bsa",
    "transfer of property act",
    "specific relief act",
    "indian contract act",
    "negotiable instruments act",
    "hindu marriage act",
    "constitution of india",
    "code of civil procedure",
    "cpc",
    "indian penal code",
    "ipc",
    "code of criminal procedure",
    "crpc",
    "indian evidence act",
    "iea",
}
for _entry in INDIAN_LEGAL_KNOWLEDGE:
    for _law in _entry.get("laws", []):
        if getattr(_law, "statute", None):
            _CURATED_STATUTE_TOKENS.add(_law.statute.lower())
    for _p in _entry.get("precedents", []):
        _CURATED_CITATIONS[_p.case_title.lower()] = (_p.case_title, _p.citation)
        if _p.citation:
            _CURATED_CITATION_CODES.add(_p.citation.strip().lower())


def verify_statutory_and_case_citations(
    *,
    draft_text: str,
    research: dict[str, Any] | None,
    docs: list[Document],
    doc_texts: dict[int, str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Verify citations against curated local Indian legal rules, authorized case docs, and historical statute checks.

    IMPORTANT: LLM-generated citations (`engine_source == 'openrouter_llm'`) are NEVER marked
    verified unless independently corroborated by the curated local index or authorized case documents.
    External live legal reporter APIs (Indian Kanoon / SCC Online / IndiaCode) are not integrated.
    """
    results: list[dict[str, Any]] = []
    source_refs: list[dict[str, Any]] = []

    blob_docs = "\n".join(doc_texts.values()).lower()
    is_llm_sourced = (research or {}).get("engine_source") == "openrouter_llm"
    verified_laws = (research or {}).get("applicable_laws") or []
    verified_precs = (research or {}).get("precedents") or []
    verified_prec_citations: dict[str, Any] = {}
    verified_prec_titles: dict[str, Any] = {}

    # 1. Inspect statutory provisions referenced in research & draft text
    for law in verified_laws:
        statute = str(law.get("statute") or "").strip()
        section = str(law.get("section") or "").strip()
        if not statute:
            continue
        combined_law = f"{statute} {section}".lower()
        is_hist = bool(re.search(r"\b(?:ipc|crpc|indian evidence act)\b", combined_law)) and not bool(
            re.search(r"\b(?:bns|bnss|bsa)\b", combined_law)
        )
        in_curated_statute = any(tok in combined_law for tok in _CURATED_STATUTE_TOKENS)
        in_docs = statute.lower() in blob_docs or (bool(section) and section.lower() in blob_docs)
        if is_hist:
            status_flag = "outdated_or_historical"
            note = law.get("relevance") or "Historical statutory provision; verify BNS/BNSS/BSA 2023 correspondence."
        elif is_llm_sourced and not (in_curated_statute or in_docs):
            status_flag = "unverified"
            note = (
                "LLM-suggested statutory reference is UNVERIFIED against authorized case documents or "
                "curated local Indian statutory index (external live statutory API not connected)."
            )
        else:
            status_flag = "verified"
            note = (
                f"{law.get('relevance') or 'Matched local statutory index'} "
                "[Corroborated via curated local Indian index / authorized docs; external statutory API not connected]"
            ).strip()
        citation_label = f"{statute} — {section}" if section else statute
        results.append(
            {
                "citation": citation_label,
                "category": "statute",
                "status": status_flag,
                "note": note,
            }
        )
        source_refs.append(
            {
                "source_type": "statute",
                "source_name": statute,
                "page_no": 1,
                "claim_text": f"{section}: {law.get('relevance', '')}".strip(": "),
                "claim_category": "statutory_proposition",
                "verification_status": status_flag,
            }
        )

    # Scan draft body for unmapped historical statute references not accompanied by reform context
    for pat, label, note in HISTORICAL_STATUTE_MAP:
        if re.search(pat, draft_text, re.IGNORECASE):
            already = any(label.split("(")[0].strip().lower() in r["citation"].lower() for r in results)
            if not already:
                results.append(
                    {
                        "citation": label,
                        "category": "statute",
                        "status": "outdated_or_historical",
                        "note": note,
                    }
                )

    # 2. Inspect precedents present in research (never trust raw LLM output without corroboration)
    for prec in verified_precs:
        title = str(prec.get("case_title") or "").strip()
        cit = str(prec.get("citation") or "").strip()
        title_l = title.lower()
        cit_l = cit.lower()
        in_curated = (
            (bool(title_l) and any(title_l in k or k in title_l for k in _CURATED_CITATIONS))
            or (bool(cit_l) and any(cit_l in c or c in cit_l for c in _CURATED_CITATION_CODES))
        )
        in_docs = (bool(title_l) and title_l in blob_docs) or (bool(cit_l) and cit_l in blob_docs)
        if is_llm_sourced and not (in_curated or in_docs):
            prec_status = "unverified"
            prec_note = (
                "LLM-suggested precedent is UNVERIFIED — not found in authorized case documents or curated local index "
                "(external legal databases such as Indian Kanoon/SCC Online are not connected)."
            )
        else:
            prec_status = "verified"
            prec_note = (
                f"{prec.get('court', 'Court')}: {prec.get('legal_principle', '')} "
                "[Matched curated local landmark index / authorized docs; external live reporter API not connected]"
            ).strip()
            if cit_l:
                verified_prec_citations[cit_l] = prec
            if title_l:
                verified_prec_titles[title_l] = prec

        results.append(
            {
                "citation": f"{title} [{cit}]" if cit else title,
                "category": "precedent",
                "status": prec_status,
                "note": prec_note,
            }
        )
        source_refs.append(
            {
                "source_type": "precedent",
                "source_name": title or cit,
                "page_no": 1,
                "claim_text": f"[{cit}] {prec.get('legal_principle', '')}".strip(),
                "claim_category": "precedent",
                "verification_status": prec_status,
            }
        )

    # 3. Scan draft text for reporter citations (SCC / AIR / SCR / CrLJ) or "X v. Y" patterns
    reporter_matches = re.findall(r"(?:\(\d{4}\)|\d{4})\s+(?:Supp\s+\(\d+\)\s+)?(?:SCC|AIR|SCR|Cri\.?LJ)\s+\d+", draft_text)
    for rep in dict.fromkeys(reporter_matches):
        rep_l = rep.lower().strip()
        in_research = any(rep_l in k for k in verified_prec_citations)
        in_curated = any(rep_l in c[1].lower() for c in _CURATED_CITATIONS.values())
        in_docs = rep_l in blob_docs
        if not (in_research or in_curated or in_docs):
            results.append(
                {
                    "citation": rep,
                    "category": "precedent",
                    "status": "unverified",
                    "note": "Reporter citation found in draft does not appear in verified LegalResearchOutput or authorized documents.",
                }
            )

    case_name_matches = re.findall(r"\b([A-Z][A-Za-z.\s&]{2,35}\s+v\.\s+[A-Z][A-Za-z.\s()]{2,35})", draft_text)
    for cname in dict.fromkeys(case_name_matches):
        cn_l = cname.strip().lower()
        in_research = any(cn_l in t or t in cn_l for t in verified_prec_titles)
        in_curated = any(cn_l in k or k in cn_l for k in _CURATED_CITATIONS)
        in_docs = cn_l in blob_docs
        if not (in_research or in_curated or in_docs):
            results.append(
                {
                    "citation": cname.strip(),
                    "category": "precedent",
                    "status": "unverified",
                    "note": "Case citation not grounded in verified research or authorized case documents.",
                }
            )

    # Deduplicate citation entries
    dedup: dict[str, dict[str, Any]] = {}
    for item in results:
        dedup[f"{item['category']}::{item['citation']}"] = item
    return list(dedup.values()), source_refs


def build_draft_source_backbone(
    *,
    case: Case,
    docs: list[Document],
    understanding: dict[str, Any] | None,
    evidence: dict[str, Any] | None,
    rag_cits: list[dict[str, Any]],
    instructions: str | None,
    citation_source_refs: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Collect traceable source references (distinguishing facts vs allegations vs instructions) and clarification questions."""
    refs: list[dict[str, Any]] = []
    clarifications: list[str] = []

    if understanding:
        for f in (understanding.get("structured_facts") or [])[:10]:
            if isinstance(f, dict):
                cat = "allegation" if f.get("fact_type") in {"allegation", "disputed"} else "established_fact"
                refs.append(
                    {
                        "source_type": "document",
                        "source_name": f.get("source_document") or "Authorized Case Record",
                        "page_no": int(f.get("page_no") or 1),
                        "claim_text": str(f.get("statement") or ""),
                        "claim_category": cat,
                        "verification_status": "verified" if understanding.get("review_status") in {"verified", "corrected"} else "grounded",
                    }
                )
        for mi in (understanding.get("missing_information") or [])[:6]:
            if isinstance(mi, dict):
                clarifications.append(f"{mi.get('missing_item')}: {mi.get('suggested_question') or mi.get('reason')}")

    for ev in ((evidence or {}).get("evidence_matrix") or [])[:6]:
        if isinstance(ev, dict):
            refs.append(
                {
                    "source_type": "evidence",
                    "source_name": ev.get("source_document") or ev.get("title") or "Case Evidence",
                    "page_no": int(ev.get("page_no") or 1),
                    "claim_text": f"[{ev.get('evidence_type', 'documentary')}] {ev.get('title', '')}: {ev.get('linked_fact', '')}".strip(),
                    "claim_category": "established_fact",
                    "verification_status": "grounded",
                }
            )

    for rc in rag_cits[:5]:
        refs.append(
            {
                "source_type": rc.get("source_type", "document"),
                "source_name": rc.get("source_name", "Authorized Record"),
                "page_no": int(rc.get("page_no") or 1),
                "claim_text": str(rc.get("excerpt") or "")[:240],
                "claim_category": "established_fact",
                "verification_status": "grounded",
            }
        )

    if instructions and instructions.strip():
        refs.append(
            {
                "source_type": "lawyer_instruction",
                "source_name": "Instructing Advocate Prompt",
                "page_no": 1,
                "claim_text": instructions.strip()[:400],
                "claim_category": "lawyer_instruction",
                "verification_status": "verified",
            }
        )

    refs.extend(citation_source_refs)

    if not docs:
        clarifications.append("No authorized documents uploaded for this case; attach FIR, agreements, or annexures to substantiate factual averments.")
    if not case.case_number:
        clarifications.append("Confirm exact Case / FIR / Suit Registration Number before final filing.")
    if not case.court_name:
        clarifications.append("Confirm competent Court / Tribunal forum name and territorial jurisdiction.")
    if not case.client_name:
        clarifications.append("Confirm exact legal name and description of Petitioner / Applicant / Client.")

    return refs, list(dict.fromkeys(clarifications))


def run_draft_validation_engine(
    *,
    case: Case,
    template: LegalTemplateDefinition,
    draft_content: str,
    docs: list[Document],
    doc_texts: dict[int, str],
    understanding: dict[str, Any] | None,
    research: dict[str, Any] | None,
    contradictions_out: dict[str, Any] | None,
    source_refs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Audit draft completeness, placeholders, inconsistencies, contradictions, and citation grounding."""
    issues: list[dict[str, Any]] = []
    missing_fields: list[str] = []
    unresolved_placeholders = pending_fields(draft_content)

    # 1. Missing case metadata & party info
    parties = (understanding or {}).get("parties") or []
    if not case.client_name and not parties:
        missing_fields.append("client_name / party details")
        issues.append({"code": "MISSING_PARTIES", "severity": "high", "message": "Party details (Client/Petitioner/Applicant) are missing."})
    if "opposing_party" in template.required_fields and len(parties) < 2 and "respondent" not in draft_content.lower() and "noticee" not in draft_content.lower() and "second party" not in draft_content.lower():
        missing_fields.append("opposing_party")
        issues.append({"code": "MISSING_OPPOSING_PARTY", "severity": "medium", "message": "Opposing party / Noticee identity could not be confirmed from case records."})
    if "case_number" in template.required_fields and not case.case_number:
        missing_fields.append("case_number")
        issues.append({"code": "MISSING_CASE_NO", "severity": "high", "message": "Case / FIR / Suit number is missing."})
    if "court_name" in template.required_fields and not case.court_name:
        missing_fields.append("court_name")
        issues.append({"code": "MISSING_COURT", "severity": "medium", "message": "Competent Court / Forum name is missing."})

    # 2. Check dates and annexures
    has_any_date = bool(re.search(r"\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b|\b\d{4}-\d{2}-\d{2}\b|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}\b", draft_content, re.IGNORECASE))
    if not has_any_date and not ((understanding or {}).get("timeline")):
        issues.append({"code": "MISSING_DATES", "severity": "medium", "message": "No concrete incident or procedural dates found in draft or extracted timeline."})
    if docs and not any(d.file_name.lower() in draft_content.lower() for d in docs) and "annexure" not in draft_content.lower():
        issues.append({"code": "MISSING_ANNEXURES", "severity": "medium", "message": "Case has authorized documents that are not cited as Annexure references in the draft."})

    # 3. Check section completeness against selected template
    lower_draft = draft_content.lower()
    missing_sections: list[str] = []
    section_keywords = {
        "Prayer": r"\b(?:prayer|relief sought|it is.*prayed)\b",
        "Verification": r"\b(?:verification|verified at|solemnly affirm)\b",
        "Signature": r"\b(?:signature|advocate|counsel|signator|deponent)\b",
        "Facts": r"\b(?:fact|factual matrix|background|recitals)\b",
        "Legal": r"\b(?:statut|section|provision|legal basis|grounds|law)\b",
    }
    from app.services.court_format import is_court_copy
    sections = template.required_sections
    if is_court_copy(draft_content):
        sections = ["Counsel"]
        if template.document_type != "Affidavit":
            sections.append("Prayer")
        if template.document_type in {"Counter Affidavit","Affidavit","Written Statement"}:
            sections.append("Verification")
    for sec in sections:
        matched = False
        for key, pat in section_keywords.items():
            if key.lower() in sec.lower():
                matched = bool(re.search(pat, lower_draft))
                break
        else:
            tokens = [t for t in re.findall(r"[a-z]{4,}", sec.lower()) if t not in {"with", "from", "under", "details"}]
            matched = not tokens or any(tok in lower_draft for tok in tokens)
        if not matched:
            missing_sections.append(sec)
            issues.append({"code": "INCOMPLETE_SECTION", "severity": "medium", "message": f"Required template section '{sec}' appears absent or incomplete."})

    # 4. Inconsistent case numbers or names
    if case.case_number:
        referenced_case_nos = re.findall(r"\b(?:FIR|Cr\.?No\.?|CRLP|WP|OS|CS|CC)[/\s\-]*\d{1,5}[/\s\-]*\d{2,4}\b", draft_content, re.IGNORECASE)
        mismatched_nos = [c for c in referenced_case_nos if case.case_number.lower() not in c.lower() and c.lower() not in case.case_number.lower()]
        if mismatched_nos:
            issues.append({"code": "INCONSISTENT_CASE_NO", "severity": "high", "message": f"Draft references case/FIR number(s) ({', '.join(mismatched_nos[:2])}) differing from case record ({case.case_number})."})

    # 5. Contradictions from Phase 4 GapContradictionAgent
    contradiction_count = 0
    if contradictions_out:
        cons = contradictions_out.get("contradictions") or []
        contradiction_count = len(cons)
        for con in cons[:4]:
            issues.append({
                "code": "CONFLICTING_FACTS",
                "severity": "high",
                "message": f"Unresolved factual/document contradiction ({con.get('topic', 'Conflict')}): {con.get('explanation', '')}",
            })
    if understanding and any(t.get("status") == "date_conflict" for t in (understanding.get("timeline") or [])):
        contradiction_count += 1
        issues.append({"code": "TIMELINE_CONFLICT", "severity": "high", "message": "Chronology contains conflicting dates flagged by CaseUnderstandingAgent."})

    # 6. Citation Verification
    citation_checks, extra_refs = verify_statutory_and_case_citations(
        draft_text=draft_content, research=research, docs=docs, doc_texts=doc_texts
    )
    unverified_citations = [c["citation"] for c in citation_checks if c["status"] == "unverified"]
    outdated_provisions = [f"{c['citation']}: {c['note']}" for c in citation_checks if c["status"] == "outdated_or_historical"]
    for uc in unverified_citations:
        issues.append({"code": "UNVERIFIED_CITATION", "severity": "high", "message": f"Citation '{uc}' could not be verified against authorized documents or research."})
    for op in outdated_provisions:
        issues.append({"code": "HISTORICAL_STATUTE", "severity": "medium", "message": f"Historical statutory provision detected — verify BNS/BNSS/BSA 2023 applicability: {op}"})

    # 7. Unresolved placeholder warnings
    if unresolved_placeholders:
        issues.append({
            "code": "UNRESOLVED_PLACEHOLDERS",
            "severity": "medium",
            "message": f"Draft contains {len(unresolved_placeholders)} unresolved placeholder(s): {', '.join(unresolved_placeholders[:5])}",
        })

    # 8. Determine status precedence
    if unverified_citations:
        val_status = "contains_unverified_citations"
    elif contradiction_count > 0 or any(i["code"] == "INCONSISTENT_CASE_NO" for i in issues):
        val_status = "contains_conflicting_information"
    elif missing_sections or len(draft_content.strip()) < 80:
        val_status = "incomplete"
    elif missing_fields or unresolved_placeholders:
        val_status = "needs_information"
    else:
        val_status = "ready_for_lawyer_review"

    combined_refs = list(source_refs)
    seen_ref_keys = {(r.get("source_name"), r.get("claim_text")) for r in combined_refs}
    for er in extra_refs:
        if (er.get("source_name"), er.get("claim_text")) not in seen_ref_keys:
            combined_refs.append(er)

    return {
        "validation_status": val_status,
        "template_id": template.template_id,
        "template_version": template.template_version,
        "jurisdiction": template.jurisdiction,
        "missing_fields": missing_fields,
        "missing_sections": missing_sections,
        "unresolved_placeholders": unresolved_placeholders,
        "unverified_citations": unverified_citations,
        "outdated_provisions": outdated_provisions,
        "citation_checks": citation_checks,
        "contradiction_count": contradiction_count,
        "grounded_sources_count": len(combined_refs),
        "issues": issues,
        "legal_disclaimer": (
            "Automated validation inspects structural completeness, placeholder resolution, contradiction flags, and citation grounding only. "
            "It does NOT constitute certification of legal correctness; qualified advocate review is mandatory."
        ),
    }


def pending_fields(content: str) -> list[str]:
    """Identify template prompts without treating numbered citations as fields."""
    known = {value.casefold() for template in list_templates() for value in template.placeholder_fields}
    return list(dict.fromkeys(
        item for item in re.findall(r"\[[^\[\]\n]{2,120}\]", content)
        if item.casefold() in known or re.search(r"\b(VERIFY|INSERT|DATE|ADDRESS|SIGNATURES?|COUNSEL|CUSTOM|DEPONENT|SIGNATORY|CONSIDERATION|WITNESS|SUPPLEMENTED|TODO|TBD|NAME|FILL|PLACEHOLDER)\b", item, re.I)
    ))
