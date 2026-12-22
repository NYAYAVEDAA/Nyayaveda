"""Phase 3C: Advanced Professional Legal Drafting Intelligence Engine.

Provides:
1. Structured Case Representation & 4-tier Missing Information Detection
2. Document-Type-Specific Indian Advocate Prose Composition (all 30 templates, 4 modes)
3. Natural Legal Reasoning Integration (zero mechanical internal labels in court prose)
4. Fictional Training Authority Guard & Anti-Fabrication Checks
5. 10 Interactive Drafting Tools (honest engine_source labels)
6. 14-Point Transparent Draft Quality Review Panel
7. Separate Internal Source/Review Report Exporter (DOCX)
"""

from __future__ import annotations

from collections import Counter
import difflib
from io import BytesIO
import re
from typing import Any

import docx
from docx.shared import Pt

from app.core.encryption import decrypt_text
from app.db.models import AIDraft, Case, Document
from app.services.citation_validation_service import validate_draft_citations
from app.services.draft_template_service import LegalTemplateDefinition
from app.services.draft_validation_service import pending_fields
from app.services.proceeding_profiles_extended import (
    EXTENDED_PROCEEDING_PROFILES,
    build_archetype_sections,
)

_DATE_RE = re.compile(
    r"\b(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{4}-\d{2}-\d{2}|"
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4})\b",
    re.I,
)
_AMOUNT_RE = re.compile(r"(?:Rs\.?|INR|₹)\s*[\d,]+(?:\.\d+)?", re.I)
_FICTIONAL_RE = re.compile(
    r"fictional\s+training|not\s+a\s+real\s+court\s+authority|\(fictional\)|synthetic\s+demo|mock\s+ruling",
    re.I,
)
_OVERUSED_CLICHES = (
    r"the petitioner is innocent",
    r"the petitioner deserves justice",
    r"allegations are false and baseless",
    r"completely false and fabricated",
)
_PROCEEDING_PROFILES: dict[str, dict[str, Any]] = {
    "Regular Bail Petition": {
        "domain": "criminal_bail",
        "title_banner": "APPLICATION FOR GRANT OF REGULAR BAIL (SECTION 480 / 483 BNSS, 2023)",
        "applicant_role": "Applicant / Accused",
        "opponent_role": "Respondent / State",
        "verif_rule": "Solemn Verification — Subject to Advocate Review",
        "checks": [
            ("required", "FIR / Crime number & police station", lambda c, b: bool(c.case_number or "fir" in b)),
            ("required", "Date of arrest & custody status", lambda c, b: bool(re.search(r"arrest|custody|remand|detained", b, re.I))),
            ("required", "Specific alleged offences & statutory sections", lambda c, b: bool(re.search(r"section|sec\.?|offence|cheating|bns|ipc|bnss", b, re.I))),
            ("recommended", "Investigation status / seizure details", lambda c, b: bool(re.search(r"seiz|panchanama|chargesheet|investigation|notice", b, re.I))),
            ("recommended", "Prior bail application history", lambda c, b: bool(re.search(r"prior|previous|earlier\s+bail|first\s+bail", b, re.I))),
            ("recommended", "Surety & residential details (only if verified)", lambda c, b: bool(re.search(r"surety|residence|permanent\s+address", b, re.I))),
            ("legal_verification", "Criminal antecedents status (never assumed)", lambda c, b: bool(re.search(r"antecedent|criminal\s+history|no\s+prior", b, re.I))),
        ],
        "prayer_default": (
            "It is most respectfully prayed that this Hon'ble Court may graciously be pleased to enlarge the Applicant "
            "on regular bail in connection with {case_ref} on such reasonable terms and conditions as this Hon'ble Court "
            "may deem fit and proper in the interest of justice."
        ),
        "interim_default": "Pending final disposal of this application, pass such protective or medical/procedural directions as warranted by verified records.",
        "missing_grounds_hints": [
            ("Necessity of continued incarceration", "Whether documentary records are already in custody and custodial interrogation serves any further investigative purpose."),
            ("Section 35 BNSS notice compliance", "Address compliance with pre-arrest notice where offences carry up to 7 years punishment (only if supported by record)."),
            ("Conditions safeguarding trial", "Propose concrete undertakings regarding attendance, travel, and non-interference with witnesses."),
        ],
    },
    "Anticipatory Bail Petition": {
        "domain": "criminal_anticipatory",
        "title_banner": "APPLICATION FOR ANTICIPATORY BAIL (SECTION 482 BNSS, 2023)",
        "applicant_role": "Applicant / Apprehended Accused",
        "opponent_role": "Respondent / State",
        "verif_rule": "Solemn Verification — Subject to Advocate Review",
        "checks": [
            ("required", "Basis of reasonable apprehension of arrest", lambda c, b: bool(re.search(r"fir|complaint|notice|apprehen|arrest", b, re.I))),
            ("required", "Nature of dispute & alleged offences", lambda c, b: bool(re.search(r"alleg|dispute|section|sec\.?|cheating|bns|ipc", b, re.I))),
            ("recommended", "Section 35 BNSS notice response / cooperation", lambda c, b: bool(re.search(r"notice|cooperat|reply|35\s*bnss|41a", b, re.I))),
            ("optional", "Prior anticipatory bail filings", lambda c, b: bool(re.search(r"previous|first\s+application|prior", b, re.I))),
            ("legal_verification", "Statutory bars under Section 482(4) BNSS / special acts", lambda c, b: False),
        ],
        "prayer_default": (
            "It is most respectfully prayed that this Hon'ble Court may be pleased to direct that in the event of arrest "
            "of the Applicant in connection with {case_ref}, the Applicant be released on anticipatory bail upon executing "
            "such bond and complying with such conditions as this Hon'ble Court deems appropriate."
        ),
        "interim_default": "Grant ad-interim protection against coercive arrest pending hearing and disposal of the present petition, subject to cooperation.",
        "missing_grounds_hints": [
            ("Apprehension of arrest & civil complexion", "Explain with documentary records why the dispute is primarily civil/commercial or otherwise does not warrant custodial arrest."),
            ("Readiness to join investigation", "State verified willingness to appear before the Investigating Officer as directed."),
        ],
    },
    "Police Custody Objections": {
        "domain": "criminal_custody",
        "title_banner": "COUNTER / OBJECTIONS TO APPLICATION FOR POLICE CUSTODY REMAND",
        "applicant_role": "Accused / Respondent",
        "opponent_role": "State / Investigating Officer",
        "verif_rule": "Counsel Submission Block — Subject to Advocate Review",
        "checks": [
            ("required", "Specific grounds stated in prosecution remand application", lambda c, b: bool(re.search(r"remand|custody|recovery|seek", b, re.I))),
            ("required", "Existing seizure / panchanama / surrender record", lambda c, b: bool(re.search(r"seiz|panchanama|surrender|recover", b, re.I))),
            ("recommended", "Duration of prior police/judicial custody", lambda c, b: bool(re.search(r"days|prior\s+custody|arrest", b, re.I))),
            ("legal_verification", "Section 187 BNSS safeguards & BSA Section 23 discovery scope", lambda c, b: False),
        ],
        "prayer_default": (
            "For the foregoing factual and legal objections, it is most respectfully prayed that this Hon'ble Court may "
            "dismiss the application seeking police custody remand in {case_ref}, and pass appropriate orders keeping "
            "the Respondent under judicial protection in accordance with law."
        ),
        "interim_default": "In the alternative, restrict any permitted interrogation strictly to documented hours, record presence of counsel as permitted by law, and direct medical examination.",
        "missing_grounds_hints": [
            ("Absence of specific unrecovered material", "Point out exact items already surrendered under panchanama versus vague assertions in the remand application."),
            ("Custodial interrogation necessity", "Explain why judicial custody or notice-based questioning suffices under Section 187 BNSS."),
        ],
    },
    "Property Partition Suit": {
        "domain": "civil_partition",
        "title_banner": "PLAINT FOR PARTITION, SEPARATE POSSESSION & PERMANENT INJUNCTION",
        "applicant_role": "Plaintiff",
        "opponent_role": "Defendants",
        "verif_rule": "Order VI Rule 15 CPC Verification",
        "checks": [
            ("required", "Schedule of suit property (Survey/Plot, extent & boundaries)", lambda c, b: bool(re.search(r"survey|plot|acre|sq\.?\s*ft|boundar|north|south", b, re.I))),
            ("required", "Family genealogy & relationship of co-parceners", lambda c, b: bool(re.search(r"co-parcener|genealog|grandfather|father|brother|sister|heir|plaintiff|defendant", b, re.I))),
            ("required", "Ownership history & title deeds / encumbrance certificate", lambda c, b: bool(re.search(r"deed|encumbrance|title|ancestral|purchased|mutation", b, re.I))),
            ("required", "Prior demand notice / refusal establishing cause of action", lambda c, b: bool(re.search(r"notice|demand|refus|deni|relinquish", b, re.I))),
            ("recommended", "Valuation & court fee particulars", lambda c, b: bool(re.search(r"valuation|court\s+fee", b, re.I))),
            ("legal_verification", "Verify fractional shares under applicable personal succession law (never auto-calculated)", lambda c, b: False),
        ],
        "prayer_default": (
            "It is therefore most respectfully prayed that this Hon'ble Court may be pleased to pass a Preliminary Decree "
            "declaring the Plaintiff's verified lawful share in the Schedule Property ({case_ref}), followed by a Final Decree "
            "of partition and separate possession by metes and bounds, together with costs of the suit."
        ),
        "interim_default": "Grant temporary injunction restraining the Defendants from alienating, encumbering, or creating third-party rights in the Schedule Property pending disposal of the suit.",
        "missing_grounds_hints": [
            ("Registered deed vs oral relinquishment", "Verify whether any alleged relinquishment or prior partition is supported by a registered instrument where required by law."),
            ("Order XXXIX Rule 1–2 CPC triad", "Address prima facie share, balance of convenience, and irreparable injury from threatened alienation."),
        ],
    },
    "Maintenance Petition": {
        "domain": "family_maintenance",
        "title_banner": "PETITION FOR GRANT OF INTERIM & FINAL MAINTENANCE (SECTION 144 BNSS, 2023)",
        "applicant_role": "Petitioner",
        "opponent_role": "Respondent",
        "verif_rule": "Solemn Verification & Accompanying Affidavit of Assets and Liabilities",
        "checks": [
            ("required", "Marriage / relationship date & dependent details", lambda c, b: bool(re.search(r"marriage|married|solemniz|child|minor|spouse|dependent", b, re.I))),
            ("required", "Date of separation & lack of financial support", lambda c, b: bool(re.search(r"separat|neglect|desert|support", b, re.I))),
            ("required", "Itemized monthly household, school & medical expenses", lambda c, b: bool(re.search(r"tuition|school|expense|medical|rs\.?|inr|₹", b, re.I))),
            ("recommended", "Verified income & asset documents of Respondent", lambda c, b: bool(re.search(r"salary|income|bank|itr|asset|liabilit", b, re.I))),
            ("legal_verification", "Verify filing of mandatory Affidavit of Assets & Liabilities", lambda c, b: False),
        ],
        "prayer_default": (
            "It is most respectfully prayed that this Hon'ble Court may be pleased to direct the Respondent to pay just "
            "and reasonable monthly maintenance (to be fixed upon verified income records) along with litigation expenses "
            "in {case_ref} in the interest of justice."
        ),
        "interim_default": "Direct payment of interim monthly maintenance covering essential living, educational, and medical expenses pending final adjudication.",
        "missing_grounds_hints": [
            ("Education & welfare continuity", "Link documented school/medical invoices directly to the necessity for immediate interim support."),
            ("Respondent's earning capacity", "Seek disclosure of salary slips, ITRs, and bank statements without inventing income figures."),
        ],
    },
    "Writ Petition": {
        "domain": "constitutional_writ",
        "title_banner": "WRIT PETITION UNDER ARTICLE 226 OF THE CONSTITUTION OF INDIA",
        "applicant_role": "Petitioner",
        "opponent_role": "Respondents (Public Authority / State)",
        "verif_rule": "High Court Writ Affidavit & Verification",
        "checks": [
            ("required", "Impugned administrative order, date & issuing authority", lambda c, b: bool(re.search(r"order|cancel|authority|municipal|government|notice|dated", b, re.I))),
            ("required", "Specific constitutional / statutory right affected", lambda c, b: bool(re.search(r"article|natural justice|audi alteram|hearing|show[- ]cause|fundamental|license|livelihood", b, re.I))),
            ("recommended", "Availability or inadequacy of alternate statutory remedy", lambda c, b: bool(re.search(r"alternate\s+remedy|appeal|maintainab", b, re.I))),
            ("recommended", "Urgency & continuing harm justifying interim stay", lambda c, b: bool(re.search(r"urgent|immediate|stay|loss|livelihood|valid", b, re.I))),
            ("legal_verification", "Confirm territorial jurisdiction under Article 226(2) & High Court Writ Rules", lambda c, b: False),
        ],
        "prayer_default": (
            "It is most respectfully prayed that this Hon'ble Court may be pleased to issue an appropriate Writ, Order, "
            "or Direction, more particularly in the nature of Certiorari / Mandamus, setting aside the impugned action "
            "in {case_ref} as arbitrary and contrary to law, and grant consequential relief with costs."
        ),
        "interim_default": "Suspend the operation of the impugned order/action pending disposal of the Writ Petition to prevent irreversible civil consequences.",
        "missing_grounds_hints": [
            ("Principles of natural justice", "Identify whether a prior show-cause notice and meaningful opportunity of hearing were afforded before adverse action."),
            ("Alternate remedy exception", "Address why writ jurisdiction is maintainable despite any statutory appeal where violation of natural justice is pleaded."),
        ],
    },
    "Child Custody Petition": {
        "domain": "family_custody",
        "title_banner": "PETITION FOR GUARDIANSHIP, CUSTODY & INTERIM VISITATION",
        "applicant_role": "Petitioner",
        "opponent_role": "Respondent",
        "verif_rule": "Family Court Guardianship Verification (Child Privacy Protected)",
        "checks": [
            ("required", "Minor child care arrangement, age & ordinary residence", lambda c, b: bool(re.search(r"child|minor|school|residence|care", b, re.I))),
            ("recommended", "Education, health & safety particulars", lambda c, b: bool(re.search(r"school|health|medical|safety|welfare", b, re.I))),
            ("recommended", "Existing custody or interim court orders, if any", lambda c, b: bool(re.search(r"order|visitation|custody", b, re.I))),
            ("legal_verification", "Mask sensitive child identifiers prior to filing as per court practice", lambda c, b: False),
        ],
        "prayer_default": (
            "It is most respectfully prayed that keeping paramount the welfare and best interest of the minor child in {case_ref}, "
            "this Hon'ble Court may be pleased to grant appropriate custody, guardianship, and structured visitation orders."
        ),
        "interim_default": "Grant interim structured visitation and safeguard schooling continuity pending final hearing.",
        "missing_grounds_hints": [
            ("Paramount welfare principle", "Center every submission on emotional stability, schooling continuity, safety, and healthcare rather than parental rivalry."),
        ],
    },
    "Consumer Complaint": {
        "domain": "consumer",
        "title_banner": "CONSUMER COMPLAINT UNDER CONSUMER PROTECTION ACT, 2019",
        "applicant_role": "Complainant",
        "opponent_role": "Opposite Party",
        "verif_rule": "Consumer Commission Verification & Supporting Affidavit",
        "checks": [
            ("required", "Consideration paid, invoice/receipt & transaction date", lambda c, b: bool(re.search(r"paid|invoice|receipt|rs\.?|inr|₹", b, re.I))),
            ("required", "Specific deficiency in service or unfair trade practice", lambda c, b: bool(re.search(r"deficien|defect|delay|unfair|breach|refund", b, re.I))),
            ("recommended", "Prior grievance / legal notice to Opposite Party", lambda c, b: bool(re.search(r"notice|complaint|email|correspond", b, re.I))),
            ("legal_verification", "Verify pecuniary jurisdiction slab (DCDRC / SCDRC / NCDRC)", lambda c, b: False),
        ],
        "prayer_default": (
            "It is respectfully prayed that this Hon'ble Commission direct the Opposite Party in {case_ref} to refund/rectify "
            "the deficiency in service, pay quantified compensation subject to proof, and reimburse litigation costs."
        ),
        "interim_default": "Pass such interim protective directions as necessary to preserve consumer rights pending adjudication.",
        "missing_grounds_hints": [
            ("Statutory limitation check", "Confirm filing date relative to the 2-year limitation period under Section 69 CPA 2019."),
        ],
    },
    "Legal Notice": {
        "domain": "notice",
        "title_banner": "LEGAL NOTICE (WITHOUT PREJUDICE — REGISTERED AD / EMAIL)",
        "applicant_role": "Client / Sender",
        "opponent_role": "Noticee / Addressee",
        "verif_rule": "Advocate Sign-Off & Enrollment Number Required",
        "checks": [
            ("required", "Transaction facts & breach/default particulars", lambda c, b: bool(re.search(r"agreement|breach|default|due|paid|dispute", b, re.I))),
            ("required", "Explicit cure / compliance window (e.g., 15 or 30 days)", lambda c, b: True),
            ("recommended", "Supporting correspondence & invoice references", lambda c, b: bool(re.search(r"receipt|invoice|email|letter|dated", b, re.I))),
        ],
        "prayer_default": (
            "You are hereby called upon to comply with our client's demand and cure the stated default in {case_ref} within "
            "15 days from receipt of this Notice, failing which our client reserves the right to initiate appropriate civil "
            "or criminal proceedings solely at your risk as to costs and consequences."
        ),
        "interim_default": "",
        "missing_grounds_hints": [
            ("Exact statutory cure window", "Verify whether the governing statute requires 15 days (e.g. NI Act Sec. 138), 30 days, or 60 days (Sec. 80 CPC)."),
        ],
    },
}

# Phase 3C.1: Merge all 18 extended specialized profiles so 30/30 supported templates are specialized.
_PROCEEDING_PROFILES.update(EXTENDED_PROCEEDING_PROFILES)


def detect_fictional_authority(text: str) -> bool:
    """Return True if a source/passage explicitly indicates synthetic/fictional training material."""
    return bool(_FICTIONAL_RE.search(text or ""))


def _normalize_mode(mode: str | None) -> str:
    m = (mode or "detailed_professional").strip().lower()
    mapping = {
        "concise": "concise",
        "standard_professional": "standard_professional",
        "detailed_professional": "standard_professional",
        "detailed_advocate": "detailed_advocate",
        "comprehensive_advocate": "detailed_advocate",
        "comprehensive_review": "comprehensive_review",
        "personalized": "detailed_advocate",
    }
    return mapping.get(m, "standard_professional")


def _extract_sentences(text: str, max_items: int = 20) -> list[str]:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return []
    # Preserve common Indian legal abbreviations (Rs., No., Sec., Art., Smt., Sri., Dr., Mr., Ms., Mrs., Dt., Adv.)
    sents = [
        s.strip()
        for s in re.split(
            r"(?<!\bRs\.)(?<!\bNo\.)(?<!\bSec\.)(?<!\bArt\.)(?<!\bSmt\.)(?<!\bSri\.)"
            r"(?<!\bDr\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bMrs\.)(?<!\bDt\.)(?<!\bAdv\.)(?<=[.!?])\s+",
            clean,
        )
        if len(s.strip()) >= 12
    ]
    return sents[:max_items]


def build_structured_case_dossier(
    *,
    case: Case,
    docs: list[Document],
    doc_texts: dict[int, str],
    understanding: dict[str, Any] | None,
    research: dict[str, Any] | None,
    evidence: dict[str, Any] | None,
    contradictions_out: dict[str, Any] | None,
    approved_plki_sources: list[dict[str, Any]] | None,
    document_type: str,
) -> dict[str, Any]:
    """Assemble strictly separated structured case representation & 4-tier missing information checklist."""
    all_blob = "\n".join(
        [case.title or "", case.description or "", *(doc_texts.get(d.document_id, "") for d in docs)]
    )
    dates_found = list(dict.fromkeys(_DATE_RE.findall(all_blob)))
    amounts_found = list(dict.fromkeys(_AMOUNT_RE.findall(all_blob)))

    # Separate established documentary facts vs client statements vs allegations vs disputed
    established_facts: list[dict[str, Any]] = []
    client_statements: list[dict[str, Any]] = []
    allegations: list[dict[str, Any]] = []
    disputed_facts: list[dict[str, Any]] = []

    for item in (understanding or {}).get("structured_facts") or []:
        if not isinstance(item, dict) or not item.get("statement"):
            continue
        entry = {
            "statement": str(item["statement"]).strip(),
            "source_document": item.get("source_document") or "Authorized Record",
            "page_no": int(item.get("page_no") or 1),
            "fact_type": item.get("fact_type") or "documented_fact",
        }
        ft = entry["fact_type"].lower()
        if "alleg" in ft:
            allegations.append(entry)
        elif "disput" in ft:
            disputed_facts.append(entry)
        elif "party_claim" in ft or "client" in ft:
            client_statements.append(entry)
        else:
            established_facts.append(entry)

    # Supplement from authorized documents cleanly when understanding agent has not run yet
    if not established_facts:
        for d in docs:
            for sent in _extract_sentences(doc_texts.get(d.document_id, ""), max_items=6):
                entry = {"statement": sent, "source_document": d.file_name, "page_no": 1, "fact_type": "documented_fact"}
                if re.search(r"\b(alleg\w*|accused of|claims that|asserts that)\b", sent, re.I):
                    allegations.append({**entry, "fact_type": "allegation"})
                elif re.search(r"\b(denied|disputed|refused|contradict)\b", sent, re.I):
                    disputed_facts.append({**entry, "fact_type": "disputed_fact"})
                else:
                    established_facts.append(entry)
    if case.description:
        for sent in _extract_sentences(case.description, max_items=8):
            client_statements.append(
                {"statement": sent, "source_document": "Case Description", "page_no": 1, "fact_type": "party_claim"}
            )

    # Chronology entries sorted safely by raw string or ISO when present
    chronology: list[dict[str, Any]] = []
    for ev in (understanding or {}).get("timeline") or []:
        if isinstance(ev, dict) and ev.get("event"):
            chronology.append(
                {
                    "date": ev.get("date") or ev.get("iso_date") or "[DATE UNVERIFIED]",
                    "event": str(ev["event"]).strip(),
                    "source_document": ev.get("source_document") or "Authorized Record",
                    "page_no": int(ev.get("page_no") or 1),
                    "status": ev.get("status") or "recorded",
                }
            )
    if not chronology:
        seen_ev: set[str] = set()
        for src_label, txt in [("Case Description", case.description or "")] + [
            (d.file_name, doc_texts.get(d.document_id, "")) for d in docs
        ]:
            for sent in _extract_sentences(txt, max_items=10):
                m_dt = _DATE_RE.search(sent)
                if m_dt and sent[:60] not in seen_ev:
                    seen_ev.add(sent[:60])
                    chronology.append(
                        {
                            "date": m_dt.group(0),
                            "event": sent,
                            "source_document": src_label,
                            "page_no": 1,
                            "status": "extracted_from_record",
                        }
                    )

    # Evidence items with Annexure IDs
    evidence_items: list[dict[str, Any]] = []
    for idx, d in enumerate(docs, start=1):
        txt = doc_texts.get(d.document_id, "")
        evidence_items.append(
            {
                "annexure_id": f"Annexure P-{idx}",
                "document_id": d.document_id,
                "document_name": d.file_name,
                "evidence_type": d.type or "Documentary",
                "page_no": 1,
                "excerpt": re.sub(r"\s+", " ", txt).strip()[:280],
                "availability": "attached" if txt.strip() else "ocr_or_text_pending",
            }
        )

    # Parties
    parties = [
        {"name": p.get("name", ""), "role": p.get("role", "Party")}
        for p in ((understanding or {}).get("parties") or [])
        if isinstance(p, dict) and p.get("name")
    ]
    if not parties and case.client_name:
        profile = _PROCEEDING_PROFILES.get(document_type, {})
        parties.append({"name": case.client_name, "role": profile.get("applicant_role", "Client / Applicant")})

    # Detect fictional training authorities explicitly
    approved = approved_plki_sources or []
    fictional_sources = [
        s.get("title", f"Ref #{s.get('ref_id')}")
        for s in approved
        if detect_fictional_authority(f"{s.get('title', '')} {s.get('passage', '')}")
    ]

    # 4-Tier Missing Information Detection
    missing_information: list[dict[str, str]] = []
    if not case.case_number:
        missing_information.append({"tier": "required", "item": "Case / FIR / Suit Number", "reason": "Essential for court cause title and accurate cross-referencing."})
    if not case.court_name:
        missing_information.append({"tier": "required", "item": "Court / Forum Name", "reason": "Territorial and pecuniary forum must be confirmed prior to filing."})
    if not case.client_name and not parties:
        missing_information.append({"tier": "required", "item": "Client / Party Full Legal Name & Description", "reason": "Mandatory for cause title and verification."})
    if not docs:
        missing_information.append({"tier": "required", "item": "Supporting Case Documents", "reason": "No authorized documents are uploaded yet; factual averments rely solely on case metadata."})
    if not dates_found:
        missing_information.append({"tier": "recommended", "item": "Material Event Dates", "reason": "Concrete chronology dates could not be detected in available case records."})

    profile = _PROCEEDING_PROFILES.get(document_type)
    if profile:
        for tier, label, predicate in profile.get("checks", []):
            try:
                satisfied = predicate(case, all_blob)
            except Exception:
                satisfied = False
            if not satisfied:
                missing_information.append(
                    {"tier": tier, "item": label, "reason": f"Checked specifically for {document_type}."}
                )

    for mi in ((understanding or {}).get("missing_information") or [])[:4]:
        if isinstance(mi, dict) and mi.get("missing_item"):
            missing_information.append(
                {"tier": "recommended", "item": str(mi["missing_item"]), "reason": str(mi.get("reason") or "")}
            )

    if fictional_sources:
        missing_information.append(
            {
                "tier": "legal_verification",
                "item": f"Fictional training source(s) attached: {', '.join(fictional_sources[:3])}",
                "reason": "Must NEVER be cited as genuine court authority in a real filing.",
            }
        )

    # Deduplicate missing items cleanly
    seen_mi: set[str] = set()
    dedup_missing: list[dict[str, str]] = []
    for m in missing_information:
        k = m["item"].strip().lower()
        if k not in seen_mi:
            seen_mi.add(k)
            dedup_missing.append(m)

    return {
        "case_info": {
            "case_id": case.case_id,
            "case_number": case.case_number or None,
            "title": case.title,
            "category": case.category,
            "court_name": case.court_name or None,
            "status": case.status,
            "document_type": document_type,
        },
        "parties": parties,
        "facts": {
            "established_from_documents": established_facts[:16],
            "client_statements": client_statements[:12],
            "allegations": allegations[:10],
            "disputed_facts": disputed_facts[:10],
        },
        "dates_found": dates_found[:16],
        "amounts_found": amounts_found[:12],
        "chronology": chronology[:15],
        "evidence": evidence_items,
        "legal_info": {
            "issues": [
                i.get("issue") for i in ((understanding or {}).get("legal_issues") or []) if isinstance(i, dict)
            ][:8],
            "applicable_laws": (research or {}).get("applicable_laws") or [],
            "precedents": (research or {}).get("precedents") or [],
            "contradictions": (contradictions_out or {}).get("contradictions") or [],
        },
        "approved_plki_references": [
            {
                "label": s.get("label"),
                "ref_id": s.get("ref_id"),
                "revision": s.get("revision"),
                "title": s.get("title"),
                "origin": s.get("origin"),
                "page": s.get("page"),
                "para": s.get("para"),
                "is_fictional": detect_fictional_authority(f"{s.get('title', '')} {s.get('passage', '')}"),
            }
            for s in approved
        ],
        "fictional_sources_present": bool(fictional_sources),
        "missing_information": dedup_missing,
        "engine_source": "local_rule_based_extraction",
    }


def _natural_ground_prose(
    idx_letter: str,
    src: dict[str, Any],
    fact_stmt: str,
    ev_name: str,
    mode: str,
) -> str:
    """Convert FACT -> EVIDENCE -> RULE -> APPLICATION -> CONSEQUENCE -> RELIEF into natural advocate prose."""
    title = str(src.get("title") or f"Reference #{src.get('ref_id')}")
    label = str(src.get("label") or f"S{idx_letter}")
    page = src.get("page") or 1
    para = src.get("para") or 1
    rev = src.get("revision") or 1
    origin = str(src.get("origin") or "Private library").lower()
    cit_str = ", ".join(src.get("citations") or []) or src.get("statute") or f"approved ref #{src.get('ref_id')}"
    raw_passage = re.sub(r"\s+", " ", str(src.get("passage") or "")).strip()
    is_fictional = detect_fictional_authority(f"{title} {raw_passage}")
    fictional_tag = (
        " [FICTIONAL TRAINING REFERENCE — NOT A REAL COURT AUTHORITY]" if is_fictional else ""
    )

    if mode == "concise":
        excerpt = raw_passage[:220]
    elif mode in {"detailed_advocate", "comprehensive_review"}:
        excerpt = raw_passage[:750]
    else:
        excerpt = raw_passage[:460]

    if src.get("is_previous_case"):
        return (
            f"{idx_letter}. It is respectfully submitted, adopting strictly the reusable legal reasoning framework "
            f"from the lawyer-approved prior petition [{label}] {title} (rev {rev}, p.{page}, para {para}){fictional_tag} "
            f"— without importing any facts, names, or allegations from that unrelated matter — that on the present "
            f"case record ({fact_stmt}), supported by {ev_name}, the Court is entitled to examine the governing principle "
            f"and grant the relief prayed for."
        )

    para_body = (
        f"{idx_letter}. It is submitted that, having regard to the facts recorded on file ({fact_stmt}) "
        f"as borne out by {ev_name}, the governing principle reflected in the lawyer-approved {origin} reference "
        f"[{label}] {title} (citation/provision: {cit_str}; p.{page}, para {para}, rev {rev}){fictional_tag} "
        f"directly bears upon the issue before this Hon'ble Court. In material part, the approved passage states: "
        f"\"{excerpt}\" "
    )
    if mode != "concise":
        para_body += (
            f"Applying this authority to the present case facts ({fact_stmt}) rather than abstractly, the material already available "
            f"in {ev_name} demonstrates why the Applicant's contention warrants judicial consideration and why "
            f"denial of the requested relief would cause avoidable legal prejudice. "
        )
    if mode in {"detailed_advocate", "comprehensive_review"}:
        para_body += (
            f"Counsel submits that this authority must nevertheless be read strictly alongside the primary record "
            f"and any subsequent statutory amendment or judicial treatment before final filing."
        )
    return para_body


def compose_professional_document(
    *,
    case: Case,
    docs: list[Document],
    dossier: dict[str, Any],
    template: LegalTemplateDefinition,
    approved_sources: list[dict[str, Any]],
    style_meta: dict[str, Any],
    drafting_mode: str,
    instructions: str | None,
    language: str,
) -> tuple[str, str, list[str], dict[str, Any]]:
    """Compose a distinct, proceeding-specific Indian legal document with natural advocate prose."""
    mode = _normalize_mode(drafting_mode)
    profile = _PROCEEDING_PROFILES.get(template.document_type)
    court_hdr = (case.court_name or "[VERIFY COMPETENT COURT / FORUM]").upper()
    case_ref = case.case_number or "[VERIFY CASE / FIR / SUIT NO.]"
    title = f"{template.document_type} — {case.title}"[:255]
    style_profile = (style_meta or {}).get("profile") or {}
    opening = str(
        style_profile.get("opening_phrase")
        or "MOST RESPECTFULLY SHOWETH / SUBMITTED AS FOLLOWS:"
    )

    # Banner
    banner = (
        profile["title_banner"]
        if profile
        else f"{template.document_type.upper()} (TEMPLATE v{template.template_version})"
    )
    fictional_warning_banner = ""
    if dossier.get("fictional_sources_present"):
        fictional_warning_banner = (
            "[DEMO NOTICE: Contains FICTIONAL TRAINING REFERENCE(S) — NOT REAL COURT AUTHORITIES. "
            "Replace with verified primary precedents before any real filing.]\n\n"
        )

    parties_lines = []
    for p in dossier.get("parties") or []:
        parties_lines.append(f"  {p['name']} ... {p['role']}")
    if not parties_lines:
        parties_lines.append(f"  {case.client_name or '[VERIFY PARTY NAME]'} ... Applicant / Petitioner")
    parties_block = "\n".join(parties_lines)

    # Synopsis & Chronology
    est = dossier["facts"]["established_from_documents"]
    client_s = dossier["facts"]["client_statements"]
    allegs = dossier["facts"]["allegations"]
    disputed = dossier["facts"]["disputed_facts"]
    ev_items = dossier["evidence"]

    syn_anchor = (
        est[0]["statement"]
        if est
        else (client_s[0]["statement"] if client_s else (case.description or case.title))
    )
    chrono_lines = [
        f"  - {c['date']}: {c['event'][:220]} [{c['source_document']}, p.{c['page_no']}]"
        for c in dossier.get("chronology", [])[:10]
    ]
    chronology_block = (
        "\n".join(chrono_lines)
        if chrono_lines
        else "  - [INSERT VERIFIED CHRONOLOGICAL DATES FROM PRIMARY RECORDS]"
    )

    # Numbered material facts distinguishing established documentary entries vs client assertions vs allegations
    fact_paras: list[str] = []
    pnum = 1
    for item in est[: (4 if mode == "concise" else 10)]:
        fact_paras.append(f"{pnum}. That as reflected in {item['source_document']} (p.{item['page_no']}), {item['statement']}")
        pnum += 1
    for item in client_s[: (2 if mode == "concise" else 5)]:
        if any(item["statement"][:40] in fp for fp in fact_paras):
            continue
        fact_paras.append(f"{pnum}. That per instructing client statement (subject to documentary verification), {item['statement']}")
        pnum += 1
    if not fact_paras:
        fact_paras.append("1. [SUPPLEMENT MATERIAL FACTS FROM AUTHORIZED CASE RECORDS — NO UNSUPPORTED FACTS INVENTED]")

    allegs_block = (
        "\n".join(f"  - [ALLEGED / DISPUTED] {a['statement']} [{a['source_document']}, p.{a['page_no']}]" for a in (allegs + disputed)[:8])
        if (allegs or disputed)
        else "  - No separate opposing allegations extracted; counsel to verify against opposite-side pleadings."
    )

    # Applicable statutory provisions from research
    laws = dossier["legal_info"].get("applicable_laws") or []
    laws_block = (
        "\n".join(f"  - {l.get('statute')}: {l.get('section')} — {l.get('relevance')}" for l in laws[:6])
        if laws
        else "  - [VERIFY APPLICABLE STATUTORY PROVISIONS BEFORE FILING]"
    )

    # Substantive Grounds in NATURAL advocate prose (NO mechanical internal labels!)
    grounds_paras: list[str] = []
    default_fact_anchor = (est[0]["statement"] if est else syn_anchor)[:240]
    default_ev_name = (
        f"{ev_items[0]['annexure_id']} ({ev_items[0]['document_name']})"
        if ev_items
        else "the authorized case record on file"
    )
    letter_idx = 0
    for src in approved_sources:
        letter = chr(ord("A") + (letter_idx % 26))
        grounds_paras.append(
            _natural_ground_prose(letter, src, default_fact_anchor, default_ev_name, mode)
        )
        letter_idx += 1

    # Add proceeding-specific analytical grounds grounded in actual record (never fabricate facts!)
    if profile:
        for heading, guidance in profile.get("missing_grounds_hints", []):
            if mode == "concise" and letter_idx >= 2:
                break
            letter = chr(ord("A") + (letter_idx % 26))
            grounds_paras.append(
                f"{letter}. ({heading}) On the present record ({default_fact_anchor}), Counsel respectfully draws "
                f"attention to {heading.lower()}: {guidance}"
            )
            letter_idx += 1

    if not grounds_paras:
        grounds_paras.append(
            "A. [COUNSEL TO INSERT SPECIFIC LEGAL GROUNDS LINKING VERIFIED FACTS, EXHIBITS, AND APPLICABLE PROVISIONS]"
        )

    # Documentary Evidence / Annexures Schedule
    annexure_block = (
        "\n".join(
            f"  - {e['annexure_id']}: {e['document_name']} ({e['evidence_type']}, status: {e['availability']})"
            for e in ev_items
        )
        if ev_items
        else "  - No documentary annexures attached yet."
    )

    # Prayer / Interim Relief / Verification
    prayer_text = (
        profile["prayer_default"].format(case_ref=case_ref)
        if profile
        else f"In view of the facts, records, and legal submissions set out above in {case_ref}, this Hon'ble Forum may graciously be pleased to grant the relief sought together with such further orders as justice demands."
    )
    interim_text = profile.get("interim_default", "") if profile else ""
    verif_rule = profile.get("verif_rule", "Solemn Verification — Subject to Advocate Review") if profile else "Solemn Verification"

    if profile and profile.get("archetype"):
        sections = build_archetype_sections(
            profile=profile,
            template=template,
            case=case,
            court_hdr=court_hdr,
            case_ref=case_ref,
            fictional_warning_banner=fictional_warning_banner,
            parties_block=parties_block,
            opening=opening,
            syn_anchor=syn_anchor,
            chronology_block=chronology_block,
            fact_paras=fact_paras,
            allegs_block=allegs_block,
            laws_block=laws_block,
            grounds_paras=grounds_paras,
            annexure_block=annexure_block,
            interim_text=interim_text,
            prayer_text=prayer_text,
            verif_rule=verif_rule,
            instructions=instructions,
            language=language,
            mode=mode,
            dossier=dossier,
        )
    else:
        sections = [
            f"{fictional_warning_banner}IN THE {court_hdr}\n{banner}\nJurisdiction: {template.jurisdiction}\nReference: {case_ref} | Matter: {case.title}",
            f"CAUSE TITLE / PARTIES:\n{parties_block}",
        ]
        if instructions and instructions.strip() and template.document_type != "Police Custody Objections":
            sections.append(f"INSTRUCTING ADVOCATE BRIEF:\n{instructions.strip()[:1200]}")

        if template.document_type not in {"Legal Notice", "Police Custody Objections", "Affidavit"}:
            sections.append(f"SYNOPSIS:\n{syn_anchor}")
        if mode != "concise" and template.document_type not in {"Memorandum of Understanding", "Agreement"}:
            sections.append(f"LIST OF DATES & CHRONOLOGY:\n{chronology_block}")
        if template.document_type in {"Property Partition Suit", "Writ Petition", "Consumer Complaint", "Civil Petition", "Appeal Petition"}:
            sections.append(
                f"JURISDICTION, MAINTAINABILITY & LIMITATION:\n"
                f"Forum stated: {court_hdr} ({template.jurisdiction}). Counsel must independently verify territorial jurisdiction, "
                f"pecuniary valuation, maintainability, and limitation expiry prior to filing [VERIFY JURISDICTION & LIMITATION]."
            )

        sections.append(f"{opening}\n\nMATERIAL FACTS OF THE CASE:\n" + "\n\n".join(fact_paras))
        if allegs or disputed or template.document_type in {"Regular Bail Petition", "Anticipatory Bail Petition", "Police Custody Objections", "Counter Affidavit", "Written Statement"}:
            sections.append(f"OPPOSING ALLEGATIONS & DISPUTED POINTS (FOR ADJUDICATION):\n{allegs_block}")

        sections.append(f"APPLICABLE STATUTORY PROVISIONS:\n{laws_block}")
        sections.append("GROUNDS & LEGAL SUBMISSIONS:\n" + "\n\n".join(grounds_paras))
        sections.append(f"DOCUMENTARY EVIDENCE & ANNEXURE SCHEDULE:\n{annexure_block}")

        if interim_text and template.document_type != "Legal Notice":
            sections.append(f"INTERIM RELIEF SOUGHT:\n{interim_text}")

        prayer_label = "DEMAND & CURE PERIOD:" if template.document_type == "Legal Notice" else "PRAYER:"
        sections.append(f"{prayer_label}\n{prayer_text}")
        sections.append(
            f"VERIFICATION ({verif_rule}):\n"
            f"Verified at [VERIFY PLACE] on [VERIFY DATE] that factual statements drawn from authorized records "
            f"correspond to the documents examined and legal submissions are made on instructions of Counsel.\n\n"
            f"Advocate for {profile['applicant_role'] if profile else 'Applicant'} [VERIFY ADVOCATE NAME, ENROLLMENT NO. & SIGNATURE]\n"
            f"Language: {language} | Drafting Mode: {mode}"
        )

    if style_meta:
        sections.insert(1, f"[Applied structural style: {style_meta['name']} — prior client facts excluded]")

    content = "\n\n".join(sections)

    # Separate internal review metadata (NEVER silently merged into court copy unless mode == comprehensive_review)
    internal_review = {
        "drafting_mode": mode,
        "missing_information": dossier.get("missing_information", []),
        "fictional_sources_present": dossier.get("fictional_sources_present", False),
        "potential_counterarguments": _build_counterarguments(template.document_type, dossier),
        "contradictions": dossier["legal_info"].get("contradictions", []),
        "engine_source": "template_processing_with_plki_retrieval" if approved_sources else "template_processing",
        "disclaimer": "Deterministic structured drafting output (offline mode — no external LLM invoked). Advocate review mandatory.",
    }
    if mode == "comprehensive_review":
        review_appendix = (
            "\n\n=== INTERNAL ADVOCATE REVIEW NOTES (REMOVE BEFORE FILING) ===\n"
            + "Missing Info Items: "
            + ("; ".join(m["item"] for m in internal_review["missing_information"][:6]) or "None flagged")
            + "\nPotential Counterarguments (Hypothetical):\n"
            + "\n".join(f"  - {ca}" for ca in internal_review["potential_counterarguments"][:4])
        )
        content += review_appendix
    if approved_sources and mode != "concise":
        trace_entries = []
        for s in approved_sources[:6]:
            lbl = s.get("label") or f"ref#{s.get('ref_id')}"
            title_s = s.get("title") or f"Reference #{s.get('ref_id')}"
            trace_entries.append(
                f"[{lbl}] {title_s} (p.{s.get('page', 1)}, para {s.get('para', 1)}, rev {s.get('revision', 1)})\n"
                f"  Case Fact: {default_fact_anchor[:180]}\n"
                f"  Legal Reasoning: Authority applied directly to record facts supported by {default_ev_name}.\n"
                f"  Relief Connection: Supports prayer sought in {case_ref}."
            )
        content += (
            "\n\n=== INTERNAL AUTHORITY TRACE (DETACH BEFORE COURT FILING) ===\n"
            + "\n\n".join(trace_entries)
        )

    flags = [
        f"Phase 3C proceeding-specific template: {template.template_id} ({mode}).",
        f"Engine: {internal_review['engine_source']} — qualified advocate review is mandatory before filing.",
    ]
    if dossier.get("fictional_sources_present"):
        flags.append("WARNING: Fictional training source detected — replace with verified primary authority before court filing.")
    if not docs:
        flags.append("No authorized case documents uploaded; supplement factual matrix from originals.")
    return title, content, flags, internal_review


def _build_counterarguments(document_type: str, dossier: dict[str, Any]) -> list[str]:
    prof = _PROCEEDING_PROFILES.get(document_type)
    if prof and prof.get("counterarguments"):
        base = list(prof["counterarguments"])
    else:
        base = {
            "Regular Bail Petition": [
                "Hypothetical prosecution objection: gravity of alleged offence and risk of influencing witnesses if released prior to chargesheet.",
                "Hypothetical prosecution objection: necessity of custodial verification of financial trail or third-party bank records.",
            ],
            "Anticipatory Bail Petition": [
                "Hypothetical prosecution objection: custodial interrogation may be claimed necessary to trace original documents or electronic devices.",
                "Hypothetical objection: applicability of statutory bars under special enactments must be ruled out.",
            ],
            "Police Custody Objections": [
                "Hypothetical prosecution contention: confronting the accused with seized materials may reveal further undisclosed links.",
            ],
            "Property Partition Suit": [
                "Hypothetical defence contention: claim of prior oral family settlement, limitation/ouster, or non-joinder of necessary co-sharers.",
            ],
            "Maintenance Petition": [
                "Hypothetical respondent contention: disputed income figures, independent earning capacity, or sufficiency of prior transfers.",
            ],
            "Writ Petition": [
                "Hypothetical respondent contention: availability of efficacious alternate statutory remedy or disputed questions of fact.",
            ],
        }.get(
            document_type,
            [
                "Hypothetical opposing contention: maintainability, limitation, burden of proof, and completeness of documentary corroboration.",
            ],
        )
    if dossier["legal_info"].get("contradictions"):
        base.append("Record contradiction noted: opposing counsel is likely to cross-examine on conflicting dates/amounts in uploaded documents.")
    return base


def evaluate_draft_quality(
    *,
    case: Case,
    draft_text: str,
    template: LegalTemplateDefinition,
    dossier: dict[str, Any],
    approved_sources: list[dict[str, Any]],
    review_status: str,
) -> dict[str, Any]:
    """14-point transparent rule-based Draft Quality Review (NOT win probability or legal correctness)."""
    text = draft_text or ""
    lower = text.lower()
    placeholders = pending_fields(text)
    checks: list[dict[str, Any]] = []

    def add_check(cid: str, label: str, passed: bool, severity: str, message: str, jump: str = "") -> None:
        checks.append(
            {"id": cid, "label": label, "passed": passed, "severity": severity, "message": message, "jump_token": jump}
        )

    dates_in_draft = _DATE_RE.findall(text)
    add_check("factual_completeness", "Factual Completeness", bool(len(dossier["facts"]["established_from_documents"]) >= 1 or case.description), "high", "Material facts grounded in authorized records or case description." if (dossier["facts"]["established_from_documents"] or case.description) else "Add verified material facts from case documents.")
    add_check("chronological_consistency", "Chronological Consistency", bool(dates_in_draft), "medium", f"Found {len(dates_in_draft)} date reference(s) in draft." if dates_in_draft else "No concrete event dates detected in draft.", dates_in_draft[0] if dates_in_draft else "")
    add_check("party_consistency", "Party Information Consistency", bool(not case.client_name or case.client_name.lower() in lower), "high", "Client name matches case record." if (not case.client_name or case.client_name.lower() in lower) else f"Client name '{case.client_name}' missing or inconsistent in draft.")
    ev_linked = sum(1 for e in dossier["evidence"] if e["document_name"].lower() in lower)
    add_check("evidence_coverage", "Evidence Coverage", bool(not dossier["evidence"] or ev_linked >= 1), "medium", f"Referenced {ev_linked}/{len(dossier['evidence'])} authorized case document(s)." if dossier["evidence"] else "No case documents uploaded yet.")
    add_check("legal_ground_coverage", "Legal Ground Coverage", bool(re.search(r"\bground|submission|statut|section\b", lower)), "high", "Legal grounds / submissions section present." if re.search(r"\bground|submission|statut|section\b", lower) else "Legal grounds appear missing.")

    cit_res = validate_draft_citations(text, approved_sources) if approved_sources else {"unverified_citations": [], "hallucination_risk": "low", "total_markers_found": 0}
    add_check("citation_traceability", "Citation Traceability", len(cit_res["unverified_citations"]) == 0, "high", "All PLKI [S#] / tracked citations trace to authorized retrieved sources." if not cit_res["unverified_citations"] else f"Unverified citation(s) flagged: {', '.join(cit_res['unverified_citations'][:4])}", cit_res["unverified_citations"][0] if cit_res["unverified_citations"] else "")

    cliches_found = [c for c in _OVERUSED_CLICHES if re.search(c, lower)]
    add_check("unsupported_claims", "Unsupported / Cliché Claims", len(cliches_found) == 0, "medium", "No bare unsupported clichés detected." if not cliches_found else f"Review potentially unsupported phrase(s): {', '.join(cliches_found)}")
    add_check("contradictions", "Contradictions", len(dossier["legal_info"].get("contradictions") or []) == 0, "high", "No unresolved cross-document contradictions flagged." if not dossier["legal_info"].get("contradictions") else f"{len(dossier['legal_info']['contradictions'])} contradiction(s) detected in case records.")

    paras = [re.sub(r"\s+", " ", p.strip().lower()) for p in text.split("\n\n") if len(p.strip()) > 60]
    dups = [p for p, cnt in Counter(paras).items() if cnt > 1]
    add_check("repetition", "Repeated Paragraphs", len(dups) == 0, "low", "No exact duplicate paragraphs detected." if not dups else f"Found {len(dups)} repeated paragraph(s).")
    add_check("placeholders", "Unresolved Placeholders", len(placeholders) == 0, "medium", "All bracketed placeholders resolved." if not placeholders else f"{len(placeholders)} unresolved placeholder(s) remaining.", placeholders[0] if placeholders else "")
    add_check("prayer_completeness", "Prayer / Operative Clause Completeness", bool(re.search(r"prayer|demand|relief sought|in witness whereof|solemnly affirm|recommended procedural next steps|conclusion, strategic options|operative clauses|reservation of rights", lower)), "high", "Relief / operative clause present." if re.search(r"prayer|demand|relief sought|in witness whereof|solemnly affirm|recommended procedural next steps|conclusion, strategic options|operative clauses|reservation of rights", lower) else "Prayer / operative relief section missing.")
    add_check("formatting_consistency", "Formatting Consistency", bool(len(text.strip()) >= 200 and "\n" in text), "low", "Structured multi-section layout present." if len(text.strip()) >= 200 else "Draft appears unusually short.")
    add_check("fictional_authority_guard", "Authorized & Real Authority Check", not dossier.get("fictional_sources_present"), "high", "No fictional training authorities flagged." if not dossier.get("fictional_sources_present") else "Fictional training reference(s) present — replace before real court filing.")
    add_check("lawyer_approval", "Lawyer Approval Status", review_status == "approved", "high", "Approved by authorized advocate." if review_status == "approved" else f"Pending qualified advocate approval (current: {review_status}).")

    passed_count = sum(1 for c in checks if c["passed"])
    score_pct = round((passed_count / len(checks)) * 100)
    return {
        "checks": checks,
        "passed_count": passed_count,
        "total_checks": len(checks),
        "structural_readiness_pct": score_pct,
        "disclaimer": (
            "Structural checklist percentage reflects automated completeness & traceability rules ONLY. "
            "It is NOT a win probability, bail probability, or certification of legal correctness."
        ),
    }


def run_drafting_tool(
    *,
    tool: str,
    draft_text: str,
    selected_text: str | None,
    target_section: str | None,
    instructions: str | None,
    language: str,
    dossier: dict[str, Any],
    approved_sources: list[dict[str, Any]],
    compare_text: str | None = None,
    document_type: str = "Petition",
) -> dict[str, Any]:
    """Execute any of the 10 intelligent drafting tools locally without fabricating facts or citations."""
    snippet = (selected_text or "").strip()
    if not snippet and draft_text:
        paras = [p.strip() for p in draft_text.split("\n\n") if len(p.strip()) > 30]
        snippet = paras[0] if paras else draft_text[:400]

    sources_out = [
        {"title": s.get("title"), "label": s.get("label"), "page": s.get("page"), "para": s.get("para"), "origin": s.get("origin")}
        for s in approved_sources[:5]
    ]
    warnings: list[str] = []
    if dossier.get("fictional_sources_present"):
        warnings.append("One or more approved references are marked as fictional training material.")

    ev_ref = (
        f"{dossier['evidence'][0]['annexure_id']} ({dossier['evidence'][0]['document_name']})"
        if dossier["evidence"]
        else "the verified case records to be annexed"
    )
    fact_ref = (
        dossier["facts"]["established_from_documents"][0]["statement"][:220]
        if dossier["facts"]["established_from_documents"]
        else "[VERIFY SUPPORTING FACT FROM ORIGINAL RECORD]"
    )

    if tool == "strengthen_argument":
        auth_line = ""
        if approved_sources:
            s0 = approved_sources[0]
            auth_line = f" This position is further reinforced by lawyer-approved reference [{s0.get('label')}] {s0.get('title')} (p.{s0.get('page', 1)}, para {s0.get('para', 1)})."
        suggested = (
            f"{snippet.rstrip('.')}. In particular, the record evidenced by {ev_ref} demonstrates that {fact_ref}.{auth_line} "
            f"Accordingly, the submission rests on traceable case material rather than bare assertion and supports the relief prayed for."
        )
        explanation = "Connected the selected paragraph to traceable case evidence and (where approved) an authorized PLKI reference without inventing new facts."
        engine = "retrieval_extraction" if approved_sources else "local_rule_based"

    elif tool == "expand_paragraph":
        extra_ev = "; ".join(f"{e['annexure_id']} ({e['document_name']})" for e in dossier["evidence"][:3]) or "[ATTACH SUPPORTING ANNEXURES]"
        suggested = (
            f"{snippet.rstrip('.')}. For clarity of the record, Counsel submits that this factual circumstance should be read "
            f"in conjunction with the available documentary material ({extra_ev}). "
            f"{'Relevant recorded date(s): ' + ', '.join(dossier['dates_found'][:4]) + '. ' if dossier['dates_found'] else 'Exact supporting dates remain to be inserted by Counsel [VERIFY DATE]. '}"
            f"No additional factual assertion is introduced beyond the authorized case record."
        )
        explanation = "Expanded the paragraph with available documentary annexures and extracted dates only — zero fabricated facts."
        engine = "local_rule_based"

    elif tool == "find_weaknesses":
        issues: list[str] = []
        if not dossier["evidence"]:
            issues.append("No documentary annexures uploaded to corroborate factual claims.")
        if not dossier["dates_found"]:
            issues.append("No concrete dates detected in case records.")
        if dossier["legal_info"].get("contradictions"):
            issues.append(f"{len(dossier['legal_info']['contradictions'])} cross-document contradiction(s) flagged.")
        for c in _OVERUSED_CLICHES:
            if re.search(c, draft_text, re.I):
                issues.append(f"Unsupported cliché phrase detected: '{c}'.")
        pfields = pending_fields(draft_text)
        if pfields:
            issues.append(f"{len(pfields)} unresolved placeholder(s): {', '.join(pfields[:4])}.")
        if not approved_sources:
            issues.append("No lawyer-approved PLKI authorities incorporated.")
        suggested = "\n".join(f"- {x}" for x in issues) if issues else "- No structural weaknesses flagged by local rule checks (qualified advocate review still required)."
        explanation = "Audited draft against case evidence, dates, contradictions, clichés, placeholders, and authority coverage."
        engine = "local_rule_based"

    elif tool == "improve_legal_language":
        improved = snippet
        for pat, rep in [
            (r"\bcan't\b", "cannot"),
            (r"\bwon't\b", "shall not"),
            (r"\bdidn't\b", "did not"),
            (r"\ba lot of\b", "substantial"),
            (r"\bvery clear\b", "evident on the face of the record"),
            (r"\bsaid that\b", "stated that"),
            (r"\bbecause of\b", "on account of"),
            (r"\bas soon as possible\b", "forthwith"),
        ]:
            improved = re.sub(pat, rep, improved, flags=re.I)
        if improved == snippet:
            improved = f"It is respectfully submitted that {snippet[0].lower() + snippet[1:] if len(snippet) > 1 else snippet}"
        suggested = improved
        explanation = "Formalized contractions and informal expressions into clear, professional legal English while preserving original meaning."
        engine = "local_rule_based"

    elif tool == "check_missing_grounds":
        hints = (_PROCEEDING_PROFILES.get(document_type) or {}).get("missing_grounds_hints") or [
            ("Jurisdiction & Maintainability", "Confirm factual basis connecting the dispute to this forum."),
            ("Documentary Corroboration", "Tie each legal ground to a numbered annexure."),
        ]
        lines = [f"- {h}: {g}" for h, g in hints if h.lower().split()[0] not in draft_text.lower()]
        suggested = "\n".join(lines) if lines else "- Core proceeding-specific grounds appear addressed. Counsel should still review case-specific nuances."
        explanation = f"Compared draft text against recommended legal grounds checklist for {document_type}."
        engine = "local_rule_based"

    elif tool == "generate_counterarguments":
        cas = _build_counterarguments(document_type, dossier)
        suggested = "HYPOTHETICAL OPPOSING ARGUMENTS (NOT ACTUAL SUBMISSIONS):\n" + "\n".join(f"- {c}" for c in cas)
        explanation = "Identified plausible opposing arguments for lawyer preparation — clearly separated from actual opposite-side pleadings."
        engine = "local_rule_based"

    elif tool == "validate_citations":
        res = validate_draft_citations(draft_text, approved_sources)
        lines = [
            f"Markers found: {res['total_markers_found']} | Hallucination risk: {res['hallucination_risk'].upper()}",
            f"Verified against retrieved authorized sources: {len(res['verified_citations'])}",
            f"Unverified markers: {', '.join(res['unverified_citations']) if res['unverified_citations'] else 'None'}",
        ]
        if res["outdated_warnings"]:
            lines.append("Outdated warnings: " + "; ".join(res["outdated_warnings"]))
        if dossier.get("fictional_sources_present"):
            lines.append("Fictional training reference warning: Do NOT rely as real authority.")
        lines.append("Note: External live legal reporter APIs are disabled; current-law verification may be incomplete.")
        suggested = "\n".join(lines)
        explanation = "Checked every citation & [S#] marker strictly against authorized retrieved sources."
        engine = "local_rule_based"

    elif tool == "explain_draft":
        if language.lower().startswith("tel"):
            suggested = (
                f"సరళమైన వివరణ (స్థానిక సారాంశం): ఈ పేరాగ్రాఫ్ న్యాయస్థానం ముందు కేసు వాస్తవాలను మరియు "
                f"కోరుతున్న ఉపశమనాన్ని స్పష్టంగా తెలియజేస్తుంది. దయచేసి అర్ధం మరియు చట్టపరమైన పదాలను న్యాయవాది ద్వారా ధృవీకరించండి.\n\nOriginal: {snippet[:300]}"
            )
            warnings.append("Telugu plain-language summary generated by local template helper (no external LLM invoked).")
        elif language.lower().startswith("hin"):
            suggested = (
                f"सरल व्याख्या (स्थानीय सारांश): यह अनुच्छेद न्यायालय के समक्ष मामले के तथ्यों और मांगी गई राहत को "
                f"स्पष्ट करता है। कृपया कानूनी शब्दावली और सटीकता का अधिवक्ता से सत्यापन कराएं।\n\nOriginal: {snippet[:300]}"
            )
            warnings.append("Hindi plain-language summary generated by local template helper (no external LLM invoked).")
        else:
            sents = _extract_sentences(snippet, max_items=4)
            suggested = (
                "Plain-language summary of selected paragraph:\n"
                + "\n".join(f"• {s}" for s in sents)
                + "\n(This offline explanation restates key points simply for client/junior comprehension.)"
            )
        explanation = f"Provided plain-language explanation ({language}) without altering legal text."
        engine = "template_processing"

    elif tool == "regenerate_section":
        sec_name = (target_section or "Selected Section").strip()
        note = (instructions or "").strip()
        suggested = (
            f"{sec_name.upper()}:\n"
            f"On the verified record ({fact_ref}), supported by {ev_ref}, "
            + (f"and addressing Counsel's instruction ({note}), " if note else "")
            + f"it is respectfully submitted that the submissions under {sec_name} merit consideration strictly on the documented facts without modifying unrelated paragraphs."
        )
        explanation = f"Regenerated only '{sec_name}' using current case facts while preserving all unrelated manual edits."
        engine = "local_rule_based"

    elif tool == "compare_drafts":
        other = (compare_text or "").splitlines()
        cur = (draft_text or "").splitlines()
        diff = "\n".join(difflib.unified_diff(other, cur, fromfile="Previous / Baseline", tofile="Current Draft", lineterm=""))
        suggested = diff or "(No textual differences detected.)"
        explanation = "Computed exact line-by-line unified diff between comparison text and current draft."
        engine = "local_rule_based"

    else:
        raise ValueError(f"Unknown drafting tool: {tool}")

    return {
        "tool": tool,
        "original_text": snippet,
        "suggested_text": suggested,
        "explanation": explanation,
        "supporting_sources": sources_out,
        "warnings": warnings,
        "engine_source": engine,
    }


def build_internal_source_report_docx(
    *,
    draft: AIDraft,
    case: Case,
    quality: dict[str, Any],
    source_refs: list[dict[str, Any]],
) -> bytes:
    """Export a separate internal lawyer review report (never merged into court filing copy)."""
    doc = docx.Document()
    doc.add_heading("INTERNAL LAWYER SOURCE & QUALITY REVIEW REPORT", level=0)
    p = doc.add_paragraph(
        f"CONFIDENTIAL — FOR ADVOCATE REVIEW ONLY (DO NOT FILE IN COURT)\n"
        f"Case: {case.title} (#{case.case_id}) | Ref: {case.case_number or 'N/A'}\n"
        f"Draft: {draft.title} (v{draft.current_version}) | Status: {draft.review_status}\n"
        f"Structural Checklist: {quality['passed_count']}/{quality['total_checks']} ({quality['structural_readiness_pct']}%)"
    )
    p.runs[0].font.size = Pt(9.5)
    doc.add_paragraph(quality["disclaimer"])

    doc.add_heading("14-Point Quality Review", level=1)
    tbl = doc.add_table(rows=1, cols=4)
    tbl.style = "Table Grid"
    for i, lbl in enumerate(("Check", "Status", "Severity", "Details")):
        tbl.rows[0].cells[i].text = lbl
    for chk in quality["checks"]:
        r = tbl.add_row().cells
        r[0].text = chk["label"]
        r[1].text = "PASS" if chk["passed"] else "REVIEW"
        r[2].text = chk["severity"].upper()
        r[3].text = chk["message"]

    doc.add_heading("Traceable Source Register", level=1)
    for sr in source_refs:
        doc.add_paragraph(
            f"[{sr.get('source_type')}] {sr.get('source_name')} (p.{sr.get('page_no', 1)}) "
            f"— {sr.get('verification_status')}: {str(sr.get('claim_text', ''))[:260]}"
        )

    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()
