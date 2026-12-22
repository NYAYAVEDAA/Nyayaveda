"""Phase 4 Legal Document Classification, Structured Entity Extraction, and Page-Aware Timeline Parsing."""

from datetime import datetime
import re

_PAGE_RE = re.compile(r"\[Page (\d+)\]")

_DOC_TYPE_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("FIR", re.compile(r"\bfirst information report\b|\bfir\s*(?:no\.?|number)?\b|\bcrime\s*no\b", re.I)),
    ("Police Report", re.compile(r"\bcharge\s*sheet\b|\bpolice\s*report\b|\bpanchnama\b|\bcase\s*diary\b|\binvestigating\s*officer\b", re.I)),
    ("Witness Statement", re.compile(r"\bwitness\s*statement\b|\bstatement\s*under\s*section\s*(?:161|180)\b|\bdeposition\b", re.I)),
    ("Legal Notice", re.compile(r"\blegal\s*notice\b|\bdemand\s*notice\b|\bstatutory\s*notice\b|\bsection\s*138\b.*\bnotice\b", re.I)),
    ("Court Judgment", re.compile(r"\bjudgment\b|\bpronounced\s+in\s+open\s+court\b|\bhon'?ble\s+justice\b|\border\s+dated\b", re.I)),
    ("Agreement / Contract", re.compile(r"\bagreement\b|\bcontract\b|\bmemorandum\s+of\s+understanding\b|\blease\s*deed\b|\bindemnity\b", re.I)),
    ("Affidavit", re.compile(r"\baffidavit\b|\bsolemnly\s+affirm\b|\bdeponent\b", re.I)),
    ("Petition", re.compile(r"\bpetition\b|\bapplication\s+for\b|\bmost\s+respectfully\s+showeth\b|\bwrit\s+petition\b|\bprayer\b", re.I)),
    ("Evidence Document", re.compile(r"\breceipt\b|\binvoice\b|\bbank\s*statement\b|\bleger\b|\bledger\b|\breturn\s*memo\b|\bcertificate\b", re.I)),
]

_ROLE_LABELS: list[tuple[str, str]] = [
    (r"(?:Plaintiff|Plaintiffs)", "plaintiffs"),
    (r"(?:Defendant|Defendants)", "defendants"),
    (r"(?:Petitioner|Applicant|Petitioners|Applicants)", "petitioners"),
    (r"(?:Respondent|Opposite\s+Party|Respondents)", "respondents"),
    (r"(?:Accused(?:\s+Person)?)", "accused"),
    (r"(?:Complainant|Informant)", "complainants"),
    (r"(?:Advocate|Counsel|Ld\.\s*Counsel)", "advocates"),
    (r"(?:Witness|PW-\d+|DW-\d+)", "witnesses"),
]

_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6,
    "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

_DATE_RE = re.compile(
    r"\b(?:\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|\d{4}-\d{2}-\d{2}|"
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2},?\s+\d{4})\b",
    re.I,
)


def parse_page_segments(text: str) -> list[tuple[int, str]]:
    """Return [(page_no, segment_text), ...] preserving [Page N] boundaries."""
    if not (text or "").strip():
        return []
    parts = re.split(r"(\[Page \d+\])", text.strip())
    pages: list[tuple[int, str]] = []
    cur_page = 1
    for part in parts:
        m = _PAGE_RE.match(part.strip())
        if m:
            cur_page = int(m.group(1))
            continue
        cleaned = part.strip()
        if cleaned:
            pages.append((cur_page, cleaned))
    return pages


def parse_iso_date(date_str: str) -> str | None:
    """Convert common Indian/ISO legal date strings into YYYY-MM-DD when unambiguous."""
    s = (date_str or "").strip().replace(",", "")
    m_iso = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
    if m_iso:
        return s
    m_dmy = re.match(r"^(\d{1,2})[-/](\d{1,2})[-/](\d{2,4})$", s)
    if m_dmy:
        d, m, y = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
        if y < 100:
            y += 2000
        if 1 <= m <= 12 and 1 <= d <= 31:
            try:
                return datetime(y, m, d).strftime("%Y-%m-%d")
            except ValueError:
                return None
    m_txt = re.match(r"^([A-Za-z]+)\s+(\d{1,2})\s+(\d{4})$", s)
    if m_txt:
        mon = _MONTHS.get(m_txt.group(1).lower())
        d, y = int(m_txt.group(2)), int(m_txt.group(3))
        if mon and 1 <= d <= 31:
            try:
                return datetime(y, mon, d).strftime("%Y-%m-%d")
            except ValueError:
                return None
    return None


def classify_legal_document(text: str, file_name: str, declared_type: str | None = None) -> tuple[str, str | None]:
    """Identify the legal document category and extract document title (or None if unavailable)."""
    combined = f"{file_name}\n{text[:4000]}"
    detected_type = declared_type.strip() if declared_type and declared_type.strip() not in {"", "Other"} else "Legal Record"
    for label, pat in _DOC_TYPE_RULES:
        if pat.search(combined):
            detected_type = label
            break

    title: str | None = None
    for line in (text or "").splitlines():
        s = line.strip()
        if not s or _PAGE_RE.match(s):
            continue
        if 4 <= len(s) <= 120:
            title = s
            break
    return detected_type, title


def _dedup_clean(items: list[str], limit: int = 15) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in items:
        val = re.sub(r"\s+", " ", raw).strip(" .,:;-")
        if val and val.lower() not in seen:
            seen.add(val.lower())
            out.append(val)
        if len(out) >= limit:
            break
    return out


def extract_legal_entities(text: str, file_name: str) -> dict:
    """Extract structured legal entities cleanly; returns empty lists / None instead of guessing."""
    result: dict = {
        "plaintiffs": [],
        "defendants": [],
        "petitioners": [],
        "respondents": [],
        "accused": [],
        "complainants": [],
        "advocates": [],
        "witnesses": [],
        "organizations": [],
        "case_numbers": [],
        "fir_numbers": [],
        "court_names": [],
        "locations": [],
        "dates": [],
        "financial_amounts": [],
        "legal_provisions": [],
        "document_references": [file_name],
    }
    if not (text or "").strip():
        return result

    for label_pat, bucket in _ROLE_LABELS:
        pat = re.compile(
            rf"\b{label_pat}\s*(?:\(\s*[^)]+\s*\))?\s*[:\-]\s*([A-Z][A-Za-z.\s,&]{{1,60}})",
            re.MULTILINE,
        )
        for m in pat.finditer(text):
            name = m.group(1).splitlines()[0].strip()
            name = re.split(
                r"\s+(?:vs\.?|v\.|aged|r/o|s/o|w/o|Accused|Defendant|Respondent|Witness|Complainant|Petitioner|Applicant|Advocate|Plaintiff|FIR\s+No|Court\s+of|Section)\b",
                name,
                flags=re.I,
            )[0].strip()
            if len(name) >= 2:
                result[bucket].append(name)

    # Organizations (Companies, Banks, Police Stations, Authorities)
    orgs = re.findall(
        r"\b[A-Z][A-Za-z0-9&.\s]{2,45}(?:Pvt\.?\s*Ltd\.?|Ltd\.?|LLP|Bank|Police\s+Station|Corporation|Chambers|Authority)\b",
        text,
    )
    result["organizations"] = _dedup_clean(orgs)

    # FIR Numbers & Case Numbers
    firs = re.findall(r"\b(?:FIR|Crime)\s*(?:No\.?|Number)?\s*[:#-]?\s*[A-Za-z0-9/-]{2,25}", text, re.I)
    result["fir_numbers"] = _dedup_clean(firs)

    cases = re.findall(
        r"\b(?:CRLP|CRL\.?P|CRL\.?A|WP|W\.P\.|C\.?S\.?|O\.?S\.?|SLP|CC|C\.C\.|ARB\.?P)\s*(?:No\.?)?\s*[A-Za-z0-9./-]{2,25}",
        text,
        re.I,
    )
    result["case_numbers"] = _dedup_clean(cases)

    # Court Names
    courts = re.findall(
        r"\b(?:Supreme\s+Court\s+of\s+India|High\s+Court\s+of\s+[A-Za-z\s]{3,35}|"
        r"Court\s+of\s+(?:the\s+)?[A-Za-z\s]{3,40}(?:Judge|Magistrate)|Sessions\s+Court|District\s+Court|NCLT|NCLAT)\b",
        text,
        re.I,
    )
    result["court_names"] = _dedup_clean(courts)

    # Locations (explicit 'at <City>' or 'Police Station <Place>' or known Indian jurisdiction clues)
    locs = re.findall(
        r"\b(?:at|in|Jurisdiction(?:\s+of)?|PS|District)\s*[:\-]?\s*([A-Z][a-z]{2,25}(?:\s+[A-Z][a-z]{2,20})?)",
        text,
    )
    result["locations"] = _dedup_clean([l for l in locs if l.lower() not in {"the", "court", "india", "view"}])

    result["dates"] = _dedup_clean([m.group(0) for m in _DATE_RE.finditer(text)], limit=20)
    amounts = re.findall(r"(?:Rs\.?|INR|₹)\s*[0-9][0-9,]*(?:\.\d{1,2})?", text, re.I)
    result["financial_amounts"] = _dedup_clean(amounts)

    provs = re.findall(
        r"\b(?:Section|Sec\.?|Article|Rule|Order)\s+\d+[A-Za-z0-9()/-]*"
        r"(?:\s+(?:of\s+(?:the\s+)?)?(?:IPC|BNS|CrPC|BNSS|BSA|CPC|NI\s+Act|Evidence\s+Act|Constitution|TPA|Contract\s+Act))?",
        text,
        re.I,
    )
    result["legal_provisions"] = _dedup_clean(provs, limit=20)

    for bucket in (
        "plaintiffs", "defendants", "petitioners", "respondents",
        "accused", "complainants", "advocates", "witnesses",
    ):
        result[bucket] = _dedup_clean(result[bucket])

    return result
