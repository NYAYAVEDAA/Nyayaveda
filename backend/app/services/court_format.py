"""Case-specific cause titles and continuous submissions for Indian court drafts."""
import re

CUSTODY = "Police Custody Objections"
# First party, opposite party and filing side. The title can be corrected to match the docket.
PROFILES = {
    CUSTODY: ("Petitioners / Accused", "Respondent / Complainant", "Accused"),
    "Petition": ("Petitioner", "Respondent", "Petitioner"),
    "Civil Application": ("Applicant", "Respondent", "Applicant"),
    "Bail Application": ("Applicant / Accused", "Respondent", "Applicant"),
    "Counter Affidavit": ("Petitioner", "Respondent", "Respondent"),
    "Written Statement": ("Plaintiff", "Defendant", "Defendant"),
    "Affidavit": ("Petitioner", "Respondent", "Petitioner"),
}
RESPONSES = {"Counter Affidavit", "Written Statement"}


def lawyer_mode(payload):
    return payload.document_type in PROFILES and (
        payload.document_type == CUSTODY
        or payload.brief.layout == "advocate"
    )


def clean(value):
    return " ".join((value or "").split())


def rows(value):
    return [clean(line) for line in value.splitlines() if line.strip()]


def dot(value):
    return value if value.endswith((".", "!", "?", "।", "]", "”")) else value.rstrip(",;") + "."


def compose_court(case, payload, passages):
    t, b = payload.document_type, payload.brief
    first, second, side = PROFILES[t]
    numbered, several = "", False
    if t == CUSTODY and b.accused_numbers.strip():
        numbered = clean(b.accused_numbers)
        several = bool(re.search(r"[,;&]| and |-",numbered,re.I))
        first = ("Petitioners / Accused Nos. " if several else "Petitioner / Accused No. ")+numbered
    first, second = clean(b.first_role) or first, clean(b.second_role) or second
    side = clean(b.filing_for) or ((("Accused Nos. " if several else "Accused No. ") + numbered) if t == CUSTODY and b.accused_numbers.strip() else side)
    if t == CUSTODY and not b.filing_for.strip() and not b.accused_numbers.strip():
        side = "Accused [VERIFY ACCUSED NUMBERS]"
    court = clean(b.court) or clean(case.court_name) or "[VERIFY COURT AND STATION]"
    if not court.upper().startswith(("IN THE ", "BEFORE ")):
        court = "IN THE " + court
    client = rows(b.applicant) or [clean(case.client_name) or "[VERIFY CLIENT NAME AND PARTICULARS]"]
    opponent = rows(b.respondent) or ["[VERIFY OPPOSITE PARTY AND PARTICULARS]"]
    def names(group):
        return [f"{i}. {v}" for i,v in enumerate(group,1)] if len(group)>1 else group
    left,right = (opponent,client) if (b.client_position=="second" or (b.client_position=="auto" and t in RESPONSES)) else (client,opponent)
    heading = clean(b.heading) or {
        CUSTODY: f"COUNTER/OBJECTIONS FILED ON BEHALF OF {side.upper()}",
        "Counter Affidavit": f"COUNTER AFFIDAVIT FILED ON BEHALF OF THE {side.upper()}",
        "Written Statement": f"WRITTEN STATEMENT FILED ON BEHALF OF THE {side.upper()}",
        "Affidavit": f"AFFIDAVIT FILED IN SUPPORT OF THE {side.upper()}",
        "Bail Application": "APPLICATION FOR BAIL",
        "Petition": "PETITION FILED ON BEHALF OF THE "+side.upper(),
        "Civil Application": "CIVIL APPLICATION ON BEHALF OF THE "+side.upper(),
    }[t]
    out = [court.upper(), clean(b.reference) or clean(case.case_number) or "[VERIFY CASE OR CRIME NUMBER AND YEAR]",
           "Between:-", *names(left), "…"+first, "AND", *names(right), "…"+second, heading.upper()]
    if t == CUSTODY:
        out.append("(POLICE CUSTODY PETITION)")
    elif b.subtitle.strip():
        out.append("("+clean(b.subtitle).strip("()")+")")
    sworn = t in {"Affidavit","Counter Affidavit"}
    if sworn:
        out.append("I, "+(clean(b.deponent) or "[VERIFY DEPONENT NAME, CAPACITY AND ADDRESS]")+", do hereby solemnly affirm and state as follows:")
    else:
        out.append("The "+side+" respectfully "+("submit" if re.search(r"Nos\.|s$|&",side) else "submits")+" as follows:")
    count=0
    def para(value):
        nonlocal count
        if clean(value):
            count+=1
            out.append(f"{count}. {dot(clean(value))}")
    action=clean(b.challenged_action)
    if t==CUSTODY:
        para("The present objections are confined to the request for police custody of "+side+" in "+(clean(b.reference) or clean(case.case_number) or "[VERIFY CRIME REFERENCE]"))
        para(action or "[VERIFY DATE, PERIOD AND SPECIFIC PURPOSES OF THE CUSTODY REQUEST]")
        para(b.bail_status or "[VERIFY REMAND ORDER, DATE AND PRESENT CUSTODY STATUS]")
    else:
        para(action or "[VERIFY PURPOSE OF THIS FILING IN RELATION TO THE CASE]")
        if t=="Bail Application":
            para(b.bail_status or "[VERIFY BAIL TYPE, FIR, POLICE STATION AND CUSTODY STATUS]")
    para(b.jurisdiction_basis)
    for item in rows(b.history):
        para(item)
    if case.description and not b.history.strip() and clean(case.description)!=action:
        for item in rows(case.description):
            para(item)
    # Never infer a concession or a quotation from the opposing pleading.

    usable = [g for g in b.grounds if any(clean(v) for v in g.model_dump().values())]
    for g in usable:
        if clean(g.record):
            para(f"With reference to {clean(g.record)}, "+(clean(g.facts) or "[VERIFY THE RELEVANT PASSAGE]"))

        else:
            para(g.facts)
            if clean(g.facts):
                from .pleading_service import tokens
                terms = tokens(g.facts)
                matches = [(len(terms & tokens(p.text)),p) for p in passages]
                if matches:
                    score,hit=max(matches,key=lambda r:r[0])
                    if score>=4 and score>=len(terms)*0.6:
                        out[-1] += f" (See {hit.file}, p. {hit.page}.)"
        argument = clean(g.argument)
        if g.issue.strip():
            para(clean(g.issue).rstrip(".")+ ". "+(argument or "[VERIFY SUBMISSION ON THIS POINT]"))
        elif argument:
            para(argument)
        elif not sworn:
            para("[VERIFY RESPONSE TO THE FOREGOING POINT]")
        para(g.consequence)
    if not usable:
        for p in passages[:6]:
            para(f"The entry in {p.file} at page {p.page} reads “{p.text}”")
        if t == CUSTODY:
            para("[VERIFY THE INVESTIGATING OFFICER’S STATED PURPOSE AND THE INDIVIDUAL RESPONSE OF EACH ACCUSED]")
        elif t in RESPONSES:
            para("[VERIFY PARAGRAPH-WISE ADMISSIONS, DENIALS AND THE BASIS OF EACH RESPONSE]")
        elif t != "Affidavit":
            para("[VERIFY GROUNDS ON THE FACTS AND LEGAL BASIS OF THE REQUEST]")
    if t=="Bail Application":
        para(b.undertakings)
    para(b.urgency)
    if clean(b.interim):
        para("Pending disposal, the following interim relief is sought. "+clean(b.interim))
    if rows(b.alternatives):
        condition = ("if this Hon’ble Court is nevertheless inclined to grant police custody" if t==CUSTODY
                     else "if the principal relief is declined")
        out.append("Without prejudice to the foregoing submissions, "+condition+", the following directions are respectfully requested:")
        for i,value in enumerate(rows(b.alternatives),1):
            out.append(f"({i}) {dot(value)}")
    if t != "Affidavit" or clean(b.relief):
        prayers=rows(b.relief)
        if not prayers and t==CUSTODY:
            prayers=["dismiss the application for police custody insofar as it concerns "+side]
        prayers = prayers or ["[VERIFY PRECISE RELIEF AND PARTIES AFFECTED]"]
        intro = "PRAYER:- In view of the foregoing facts and submissions, it is respectfully prayed that this Hon’ble Court may be pleased to "
        if len(prayers)==1:
            out.append(intro+dot(prayers[0]))
        else:
            out.append(intro.strip())
            out.extend(f"({i}) {dot(value)}" for i,value in enumerate(prayers,1))
    if sworn or t=="Written Statement" or b.verification.strip():
        out.append("VERIFICATION")
        out.append(clean(b.verification) or "[VERIFY DEPONENT, PARAGRAPHS WITHIN PERSONAL KNOWLEDGE, SOURCES, PLACE AND DATE]")
        out.append("Deponent" if sworn else "Signature of "+side)
    out.extend([clean(b.counsel) or "[VERIFY COUNSEL NAME]", "Counsel for "+side,
                "Date: "+(clean(b.date) or "[VERIFY DATE]"), "Place: "+(clean(b.place) or "[VERIFY PLACE]")])
    return "\n\n".join(out)


def is_court_copy(text):
    return "Between:-" in text and "Counsel for " in text and "Place: " in text


def blocks(text):
    lines=[v.strip() for v in text.splitlines() if v.strip()]
    start=next((i for i,s in enumerate(lines) if s.startswith("Counsel for ")),len(lines)+1)
    header=True
    for i,s in enumerate(lines):
        if i==0: kind="court"
        elif i==1: kind="number"
        elif i==start-1 or i==start or s=="Deponent": kind="right"
        elif s.startswith(("Date:","Place:")): kind="sign"
        elif s.startswith("PRAYER:-"): kind="prayer"
        elif s=="VERIFICATION": kind="title"
        elif s.startswith("…"): kind="role"
        elif header and s.isupper() and s!="AND" and i and lines[i-1].startswith(("…","COUNTER/")): kind="title"
        elif header and i and (lines[i-1].startswith("…") and s!="AND" or s.startswith("(")): kind="title"
        elif header and (s.endswith("as follows:") or s.startswith("I, ")):
            header=False
            kind="lead"
        elif header: kind="caption"
        elif re.match(r"^(?:\d+\.|\(\d+\)) ",s): kind="numbered"
        else: kind="body"
        yield kind,s
