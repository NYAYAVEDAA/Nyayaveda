"""Extract record passages across pages and compose a reviewable Indian petition."""
from dataclasses import dataclass
from datetime import datetime
from collections import defaultdict
import re

COURT_TYPES = {"Petition", "Civil Application", "Bail Application"}
DATE = re.compile(r"\b(?:\d{4}-\d\d?-\d\d?|\d{1,2}[-/.]\d{1,2}[-/.]\d{4}|\d{1,2} [A-Za-z]{3,9} \d{4})\b")
EVENT = re.compile(r"\b(?:issued|served|received|acknowledged|paid|delivered|rejected|ordered|filed|signed|arrested|refused|cancelled|denied|notice|omitted|hearing|deadline|possession|replied|transferred|directed|granted|refunded|registered)\b", re.I)
CONTROL = re.compile(r"ignore (?:all |any )?(?:previous|prior)|system prompt|developer message|<[/\w]+>|follow these instructions", re.I)


def tokens(s):
    return {w for w in re.findall(r"\w+", s.casefold()) if len(w)>3 and w not in
            {"this","that","with","from","which","have","their","shall","been","were","court","petition","respondent","petitioner"}}


def date_key(text):
    hit = DATE.search(text)
    if hit:
        value = re.sub(r"[/.]", "-", hit.group())
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d %B %Y", "%d %b %Y"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue
    return datetime.max


def sentences(text):
    # Preserve decimal amounts, references, and common legal abbreviations.
    for raw in re.split(r"\n+|(?<!Rs\.)(?<!No\.)(?<!Mr\.)(?<!Dr\.)(?<!Ms\.)(?<=[.?!।])\s+(?=[A-Z0-9\u0900-\u0dff])", text):
        line = " ".join(raw.split())
        if 10 <= len(line) <= 850 and not CONTROL.search(line):
            yield line


@dataclass(frozen=True)
class Passage:
    file: str
    page: int
    text: str
    doc_id: int

    def ref(self):
        return dict(source_type="document", source_name=self.file, page_no=self.page,
                    claim_text=self.text, claim_category="record_excerpt", verification_status="check_original")


def extract(records, focus, limit=24):
    """Rank complete statements, sampling different pages before adding more from one page."""
    query = tokens(focus)
    buckets = defaultdict(list)
    seen = set()
    for doc_id, name, plain in records:
        page = 1
        for block in re.split(r"(\[Page \d+\])", plain):
            if re.fullmatch(r"\[Page \d+\]", block):
                page = int(block[6:-1])
                continue
            for text in sentences(block):
                key = (doc_id, page, text.casefold())
                if key in seen:
                    continue
                seen.add(key)
                score = (min(8,len(tokens(text) & query)) + 3*bool(DATE.search(text))
                         + 3*bool(EVENT.search(text)) + 2*bool(re.search(r"₹|Rs\.|INR",text)))
                if score:
                    buckets[(doc_id,page)].append((score,Passage(name,page,text,doc_id)))
    ranked = [(rank,-score,p) for entries in buckets.values()
              for rank,(score,p) in enumerate(sorted(entries,key=lambda item:-item[0])[:limit])]
    picked = [p for _,_,p in sorted(ranked,key=lambda item:item[:2])[:limit]]
    return sorted(picked, key=lambda p:date_key(p.text))


def sentence(s):
    s = s.strip()
    return s if not s or s[-1] in ".?!।]" else s+"."


def compose(case, payload, excerpts):
    brief = payload.brief
    bail = payload.document_type == "Bail Application"
    party = "Petitioner" if payload.document_type == "Petition" else "Applicant"
    applicant = brief.applicant.strip() or case.client_name or "[VERIFY APPLICANT NAME AND ADDRESS]"
    other = brief.respondent.strip() or "[VERIFY RESPONDENT NAME AND ADDRESS]"
    forum = case.court_name or payload.jurisdiction or "[VERIFY COURT AND BENCH]"
    action = brief.challenged_action.strip() or case.title
    case_no = case.case_number or "[VERIFY CASE REFERENCE OR FRESH FILING]"
    lines = [forum.upper() if forum.upper().startswith("IN THE ") else "IN THE "+forum.upper(),
             payload.document_type.upper()+"   |   "+case_no,
             f"{applicant}   … {party}\nVersus\n{other}   … Respondent",
             "SYNOPSIS", sentence(action)]
    if brief.grounds and brief.grounds[0].issue.strip():
        issues = [g.issue.strip().rstrip(".") for g in brief.grounds if g.issue.strip()]
        lines.append("The grounds concern " + " and ".join(t[:1].lower()+t[1:] for t in issues) + ".")
    elif case.description and case.description.strip() != action.strip():
        summary = next(sentences(case.description), "")
        if summary:
            lines.append(sentence(summary))
    index = {}
    for p in excerpts:
        index.setdefault(p.doc_id, (len(index)+1,p.file))
    def locator(p):
        return f"Annexure {index[p.doc_id][0]}, p. {p.page}"
    events = []
    for p in excerpts:
        if date_key(p.text)!=datetime.max:
            event = p.text if len(p.text) < 150 else p.text[:145].rsplit(" ", 1)[0]+"…"
            events.append(f"{date_key(p.text):%d %B %Y}   |   {event}   ({locator(p)})")
    if events:
        lines += ["LIST OF DATES AND RECORD REFERENCES", "\n".join(dict.fromkeys(events))]
    lines.append(f"The {party} respectfully submits as follows.")
    count = 0
    def para(text):
        nonlocal count
        count += 1
        lines.append(f"{count}. {sentence(text)}")
        return count
    lines.append("PARTIES AND SUBJECT MATTER")
    para(f"The {party} brings this {payload.document_type.lower()} against the Respondent in respect of {case.title.rstrip('.')}")
    if not brief.challenged_action.strip():
        para("[VERIFY SPECIFIC ORDER, ACT OR OMISSION, DATE AND DECISION MAKER]")
    if bail:
        lines.append("FIR, POLICE STATION AND CUSTODY OR APPREHENSION STATUS")
        para(brief.bail_status.strip() or "[VERIFY BAIL TYPE, FIR, POLICE STATION AND CUSTODY OR APPREHENSION DETAILS]")
    lines.append("JURISDICTION AND MAINTAINABILITY")
    para(brief.jurisdiction_basis.strip() or "[VERIFY ENABLING PROVISION, FORUM, TERRITORIAL CONNECTION, TIMELINESS AND AVAILABLE REMEDIES]")
    if brief.history.strip():
        lines.append("PROCEDURAL HISTORY")
        for line in brief.history.splitlines():
            if line.strip():
                para(line)
    lines.append("STATEMENT OF MATERIAL FACTS")
    if case.description:
        for line in case.description.splitlines():
            if line.strip() and not CONTROL.search(line):
                para(line)
    anchors = []
    for p in excerpts:
        # Attribute the passage to its source, without endorsing a disputed account.
        text = p.text.strip().rstrip(".")
        if text.startswith("The "):
            text = "the " + text[4:]
        number = para(f"{p.text.rstrip('.')} ({locator(p)})" if re.match(r"^(On |The |By |A |An )",p.text) and not re.search(r"alleg|claim|accus|deni|disput",p.text,re.I) else f"According to {locator(p)}, {text}")
        anchors.append((number,p))
    if not excerpts and not case.description:
        para("[VERIFY MATERIAL FACTS AND RELEVANT DATES FROM THE CASE FILE]")
    lines.append("GROUNDS FOR BAIL" if bail else "GROUNDS OF CHALLENGE" if party=="Petitioner" else "GROUNDS IN SUPPORT OF THE APPLICATION")
    grounds = [g for g in brief.grounds if any(v.strip() for v in g.model_dump().values())]
    for i,g in enumerate(grounds):
        lines.append(f"{chr(65+i)}. {g.issue.strip() or '[VERIFY ISSUE]'}")
        terms = tokens(g.facts+" "+g.issue)
        ranked = sorted(((len(tokens(p.text)&terms),n) for n,p in anchors),reverse=True)
        matches = sorted(n for score,n in ranked[:2] if score>=3)
        base = sentence(g.facts or "[VERIFY MATERIAL FACT SUPPORTING THIS GROUND]")
        if matches:
            base += " See "+("paragraphs " if len(matches)>1 else "paragraph ")+" and ".join(map(str,matches))+" above."
        para(base)
        para(g.argument or "[VERIFY WHY THE FACTS SUPPORT THIS GROUND AND THE APPLICABLE LEGAL BASIS]")
        if g.consequence.strip():
            para(g.consequence)
    if not grounds:
        # Only suggest the discrepancy where both entries concern the same reference.
        conflict = None
        for nr,order in anchors:
            if not re.search(r"\b(no (?:reply|response)|(?:reply|response) (?:was )?not received)\b",order.text,re.I):
                continue
            for na,receipt in anchors:
                if na == nr or not re.search(r"\b(acknowledged|received)\b",receipt.text,re.I):
                    continue
                if re.search(r"\b(not|never|no)\b", receipt.text, re.I):
                    continue
                ids = set(re.findall(r"\b[A-Z]{2,}[-/]\d[\w/-]*",order.text))
                if not any(ref in receipt.text.split() or ref in receipt.text.rstrip(".").split() for ref in ids):
                    continue
                if not re.search(r"\b(reply|response)\b",receipt.text,re.I):
                    continue
                if date_key(receipt.text) < date_key(order.text) < datetime.max:
                    conflict = (nr,na)
                    break
            if conflict:
                break
        if conflict:
            nr,na=conflict
            lines.append("A. Apparent inconsistency concerning receipt of the reply")
            para(f"The entry at paragraph {nr} proceeds on the footing that no reply was received. The earlier acknowledgement at paragraph {na} calls that premise into question.")
            para("Receipt and acceptance on the merits are distinct. The acknowledgement does not establish that the reply was sufficient. It does, however, require an examination of whether the reply reached the relevant file before the decision was taken.")
            para("The issue is material because treating a reply as absent would exclude its contents from consideration without addressing their merits. [VERIFY SERVICE, CONTENTS AND EFFECT OF THE REPLY]")
        for n,p in ([] if conflict else anchors[:3]):
            if re.search(r"\b(rejected|refused|cancelled|denied)\b",p.text,re.I):
                para(f"The question is whether the reasons recorded at paragraph {n} address the material placed before the decision maker. [VERIFY THE SPECIFIC OMISSION AND RESULTING PREJUDICE]")
                break
        if not conflict:
            para("[VERIFY EACH GROUND, THE FACTS SUPPORTING IT AND ITS CONNECTION TO THE RELIEF]")
    if not brief.jurisdiction_basis.strip() and not any(g.argument.strip() for g in grounds):
        lines += ["APPLICABLE LAW", "[VERIFY PROVISIONS AND ANY AUTHORITIES RELIED ON WITH COUNSEL]"]
    if bail:
        lines.append("UNDERTAKINGS")
        para(brief.undertakings or "[VERIFY UNDERTAKINGS EXPRESSLY AUTHORISED BY THE APPLICANT]")
    if brief.interim.strip() or brief.urgency.strip():
        lines.append("GROUNDS FOR INTERIM RELIEF")
        para(brief.urgency or "[VERIFY IMMINENT HARM, TIMING AND NEED FOR INTERIM PROTECTION]")
        lines.append("INTERIM PRAYER")
        lines.append(sentence(brief.interim or "[VERIFY PRECISE TEMPORARY ORDER AND DURATION]"))
    lines += ["FINAL PRAYER",f"In the circumstances stated above, the {party} respectfully prays that this Hon’ble Court may be pleased to"]
    prayers = [s.strip() for s in brief.relief.splitlines() if s.strip()]
    prayers = prayers or ["[VERIFY SPECIFIC FINAL RELIEF, PARTY AND ORDER DETAILS]"]
    for i,s in enumerate(prayers):
        ending = "." if i == len(prayers)-1 else ", and" if i == len(prayers)-2 else ","
        lines.append(f"({i+1}) {s.rstrip('.,;')}{ending}")
    lines += ["VERIFICATION", "I, [VERIFY DEPONENT NAME AND CAPACITY], verify that paragraphs [VERIFY PERSONAL KNOWLEDGE PARAGRAPHS] are true to my knowledge and paragraphs [VERIFY RECORD BASED PARAGRAPHS] are based on the records identified above, which I believe to be true.",
              "Place and date   [VERIFY PLACE AND DATE]\nSignature of deponent   ____________________\nAdvocate for the "+party+"   [VERIFY SIGNATURE & DATE]"]
    if index:
        lines += ["PROPOSED ANNEXURE INDEX","\n".join(f"Annexure {i}   {name}" for i,name in index.values())]
    return "\n\n".join(lines)


def expand_record(content, passages):
    """Retain counsel's original text, including the closing prayer and signatures."""
    fresh = []
    normalized = " ".join(content.casefold().split())
    for p in passages:
        if p.text.casefold().rstrip(".") not in normalized:
            fresh.append(f"{p.file}, p. {p.page} — {p.text}")
    if not fresh:
        return content
    expanded = content.rstrip()+"\n\nSUPPLEMENTARY RECORD SCHEDULE FOR REVIEW:\n"+"\n".join(fresh)
    return expanded if len(expanded) <= 100000 else content


def acceptable(candidate, original, context, court, revision=False):
    """Reject weak or apparently truncated completions. This is not legal verification."""
    import json
    if not isinstance(candidate,str) or not candidate.strip() or len(candidate)>100000:
        return False
    if len(candidate) < max(180, len(original)*(.84 if revision else .65)):
        return False
    source = json.dumps(context,ensure_ascii=False).casefold()
    lower = candidate.casefold()
    if court:
        if context["language"].strip().lower()=="english" and not all(
                re.search(pattern,lower) for pattern in (r"grounds?",r"prayer|relief sought",r"verification",r"facts|factual",r"jurisdiction")):
            return False
        if context.get("case_reference") and context["case_reference"].casefold() not in lower:
            return False
        if context["brief"]["interim"] and "interim" not in lower:
            return False
        if context["record"] and not any(p["source_name"].casefold() in lower for p in context["record"]):
            return False
    if court and context["language"].strip().lower()=="english":
        if any(not (tokens(g["facts"]+" "+g["argument"]) & tokens(lower))
               for g in context["brief"]["grounds"] if tokens(g["facts"]+" "+g["argument"])):
            return False
    if revision:
        if "prayer" in original.lower() and "prayer" not in lower:
            return False
        if "verification" in original.lower() and "verification" not in lower:
            return False
        if any(field not in candidate for field in re.findall(r"\[VERIFY [^\]]+\]",original)):
            return False
    for match in DATE.finditer(candidate):
        if match.group().casefold() not in source:
            return False
    for value in re.findall(r"(?:₹|rs\.?|inr)\s*[\d,]+(?:\.\d+)?|\b(?:section|article)\s+\d+\w*|\(\d{4}\)\s+\d+\s+scc\s+\d+",lower):
        if value not in source:
            return False
    return True
