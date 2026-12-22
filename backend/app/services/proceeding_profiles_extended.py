"""Phase 3C.1: Extended Specialized Proceeding Profiles & Domain-Authentic Section Composers.

Upgrades all 18 previously generic-fallback registered templates so that 30/30 supported
Indian legal document types have genuinely distinct composition, validation checklists,
legal reasoning framing, party roles, procedural stage, and appropriate operative clauses.
"""

from __future__ import annotations

import re
from typing import Any

from app.db.models import Case
from app.services.draft_template_service import LegalTemplateDefinition

EXTENDED_PROCEEDING_PROFILES: dict[str, dict[str, Any]] = {
    "Counter Affidavit": {
        "domain": "responsive_counter",
        "archetype": "responsive",
        "title_banner": "COUNTER AFFIDAVIT FILED ON BEHALF OF THE RESPONDENT(S)",
        "applicant_role": "Deponent / Respondent",
        "opponent_role": "Petitioner / Applicant",
        "procedural_stage": "Opposite-party sworn response pending hearing",
        "verif_rule": "Solemn Affirmation & Sworn Verification Before Oath Commissioner",
        "prayer_label": "PRAYER FOR DISMISSAL:",
        "checks": [
            ("required", "Opposing petition / notice reference being answered", lambda c, b: bool(c.case_number or re.search(r"petition|writ|application|case|notice", b, re.I))),
            ("required", "Preliminary objections (maintainability / suppression / alternate remedy)", lambda c, b: bool(re.search(r"maintainab|objection|suppress|alternate\s+remedy|limitation|jurisdiction", b, re.I))),
            ("required", "Para-wise rebuttal / denial backed by record", lambda c, b: bool(re.search(r"deni|disput|contrary|refut|rebut|record|order", b, re.I))),
            ("recommended", "Deponent authority / designation to swear affidavit", lambda c, b: bool(re.search(r"deponent|authorized|officer|director|respondent", b, re.I))),
            ("legal_verification", "Verify each adverse allegation is specifically traversed (never deemed admitted)", lambda c, b: False),
        ],
        "prayer_default": (
            "In light of the preliminary objections, sworn factual clarifications, and documentary record in {case_ref}, "
            "it is most respectfully prayed that this Hon'ble Court may be pleased to dismiss the opposing petition/application "
            "with costs, and pass such further orders as justice demands."
        ),
        "interim_default": "Decline any interim relief or vacate any ad-interim order obtained without full disclosure pending final disposal.",
        "missing_grounds_hints": [
            ("Preliminary objection on maintainability", "Address jurisdiction, limitation, locus standi, or availability of efficacious alternate remedy before entering merits."),
            ("Para-wise specific traverse", "Avoid omnibus denials; tie each disputed opposing allegation to a specific authorized record entry."),
            ("Suppression of material facts", "Identify only documented omissions substantiated by annexures — never assume bad faith without record support."),
        ],
        "counterarguments": [
            "Hypothetical petitioner rejoinder: assertion that preliminary objections are technical and merits warrant adjudication.",
            "Hypothetical petitioner rejoinder: dispute regarding authenticity or interpretation of annexed counter-documents.",
        ],
    },
    "Affidavit": {
        "domain": "sworn_affidavit",
        "archetype": "sworn_affidavit",
        "title_banner": "SOLEMN AFFIDAVIT ON OATH",
        "applicant_role": "Deponent",
        "opponent_role": "Concerned Forum / Party",
        "procedural_stage": "Sworn evidentiary / procedural filing",
        "verif_rule": "Notary / Oath Commissioner Jurat & Verification",
        "prayer_label": "SOLEMN STATEMENT & VERIFICATION:",
        "checks": [
            ("required", "Deponent full identity (name, age, parentage, occupation & address)", lambda c, b: bool(c.client_name and re.search(r"aged|s/o|d/o|w/o|resident|deponent", b, re.I))),
            ("required", "Purpose / main proceeding to which Affidavit relates", lambda c, b: bool(c.case_number or re.search(r"matter|suit|petition|proceeding|verification|purpose", b, re.I))),
            ("required", "Clear separation of personal knowledge vs information from records", lambda c, b: bool(re.search(r"record|knowledge|belie|document|verif", b, re.I))),
            ("recommended", "Notary / Oath Commissioner attestation details", lambda c, b: bool(re.search(r"notary|oath\s+commissioner|attest|sworn", b, re.I))),
            ("legal_verification", "Verify deponent competence and Order XIX Rule 3 CPC compliance (no legal arguments as sworn fact)", lambda c, b: False),
        ],
        "prayer_default": (
            "The statements contained herein are solemnly affirmed for the purposes of {case_ref} solely to the extent "
            "supported by personal knowledge and verified records examined by the Deponent."
        ),
        "interim_default": "",
        "missing_grounds_hints": [
            ("Source-of-knowledge demarcation", "Explicitly distinguish paragraphs affirmed from personal knowledge from those drawn from official/documentary records."),
            ("Exclusion of legal submissions", "Keep argumentative legal propositions out of sworn factual paragraphs per evidentiary affidavit practice."),
        ],
        "counterarguments": [
            "Hypothetical evidentiary objection: hearsay, lack of personal knowledge, or improper verification under Order XIX Rule 3 CPC.",
        ],
    },
    "Written Statement": {
        "domain": "civil_written_statement",
        "archetype": "responsive",
        "title_banner": "WRITTEN STATEMENT ON BEHALF OF THE DEFENDANT(S) (ORDER VIII CPC)",
        "applicant_role": "Defendant(s)",
        "opponent_role": "Plaintiff",
        "procedural_stage": "Civil suit defence pleading stage",
        "verif_rule": "Order VI Rule 15 CPC Verification & Accompanying Affidavit",
        "prayer_label": "PRAYER:",
        "checks": [
            ("required", "Suit reference & filing timeline check (Order VIII Rule 1 CPC)", lambda c, b: bool(c.case_number and re.search(r"suit|os|cs|order|date|20\d\d", b, re.I))),
            ("required", "Specific para-wise denial / admission of plaint averments (Order VIII Rules 3–5 CPC)", lambda c, b: bool(re.search(r"deni|admit|disput|plaint|breach|claim", b, re.I))),
            ("required", "Preliminary legal defences (limitation, jurisdiction, non-joinder, cause of action)", lambda c, b: bool(re.search(r"limitation|jurisdiction|maintainab|cause\s+of\s+action|non-joinder|estoppel", b, re.I))),
            ("recommended", "Set-off / counter-claim particulars, if any", lambda c, b: bool(re.search(r"set[- ]off|counter[- ]claim|adjust|part[- ]payment", b, re.I))),
            ("legal_verification", "Verify filing within statutory 30/90/120-day CPC/Commercial Courts window (never invent deadline)", lambda c, b: False),
        ],
        "prayer_default": (
            "It is therefore most respectfully prayed that this Hon'ble Court may be pleased to dismiss the Plaintiff's suit "
            "in {case_ref} with exemplary costs in favour of the Defendant(s), and grant such other relief as deemed fit."
        ),
        "interim_default": "",
        "missing_grounds_hints": [
            ("Order VIII Rule 3–5 CPC specificity", "Evasive denials may be treated as admissions; address each material plaint allegation individually against the record."),
            ("Bar of limitation & maintainability", "Examine whether the claim is barred by the Limitation Act or lacks a disclosed cause of action under Order VII Rule 11 CPC."),
            ("Absence of quantified proof", "Challenge uncorroborated damages or claims lacking invoices, agreements, or ledger proof."),
        ],
        "counterarguments": [
            "Hypothetical plaintiff replication: claim of acknowledgment extending limitation or waiver of contractual preconditions.",
        ],
    },
    "Memorandum of Understanding": {
        "domain": "commercial_mou",
        "archetype": "commercial",
        "title_banner": "MEMORANDUM OF UNDERSTANDING (DRAFT FOR ADVOCATE REVIEW)",
        "applicant_role": "First Party",
        "opponent_role": "Second Party",
        "procedural_stage": "Pre-contractual commercial negotiation / execution",
        "verif_rule": "Authorized Signatory Execution & Independent Witness Attestation",
        "prayer_label": "BINDING EFFECT & EXECUTION:",
        "checks": [
            ("required", "Full legal names & entity status of First and Second Parties", lambda c, b: bool(c.client_name and re.search(r"party|company|pvt|llp|firm|partner|exports|buyer|seller|vendor", b, re.I))),
            ("required", "Purpose, commercial scope & deliverables", lambda c, b: bool(re.search(r"scope|deliver|supply|service|agreement|contract|project|purpose", b, re.I))),
            ("required", "Financial terms / consideration or non-binding intent statement", lambda c, b: bool(re.search(r"rs\.?|inr|₹|payment|price|consideration|non-binding|binding", b, re.I))),
            ("recommended", "Effective date, term duration & termination cure window", lambda c, b: bool(re.search(r"term|duration|month|year|terminat|effective|date", b, re.I))),
            ("recommended", "Governing law, confidentiality & dispute resolution seat", lambda c, b: bool(re.search(r"arbitrat|confidential|jurisdiction|governing\s+law|dispute", b, re.I))),
            ("legal_verification", "Clarify whether MoU clauses are legally binding vs non-binding intent & check stamp duty applicability", lambda c, b: False),
        ],
        "prayer_default": (
            "IN WITNESS WHEREOF, the Parties record their mutual understanding in relation to {case_ref} subject to "
            "final legal review, execution of definitive agreements where required, and applicable Indian stamp law."
        ),
        "interim_default": "",
        "missing_grounds_hints": [
            ("Binding vs non-binding demarcation", "Explicitly identify which clauses (e.g., confidentiality, exclusivity, dispute resolution) bind immediately versus aspirational commercial terms."),
            ("Exit & refund mechanism", "Specify written notice cure period, termination triggers, and settlement of accrued amounts without leaving ambiguity."),
        ],
        "counterarguments": [
            "Hypothetical commercial risk: ambiguity over enforceability of an MoU lacking consideration or definitive terms under the Indian Contract Act.",
        ],
    },
    "Agreement": {
        "domain": "commercial_agreement",
        "archetype": "commercial",
        "title_banner": "DEFINITIVE COMMERCIAL AGREEMENT (DRAFT FOR LEGAL REVIEW)",
        "applicant_role": "First Party",
        "opponent_role": "Second Party",
        "procedural_stage": "Contract drafting & review prior to execution",
        "verif_rule": "Authorized Signatory Execution, Stamp Duty & Witness Block",
        "prayer_label": "EXECUTION & ENTIRE AGREEMENT:",
        "checks": [
            ("required", "Identified contracting parties & authorized representatives", lambda c, b: bool(c.client_name and re.search(r"party|company|pvt|llp|firm|contract|agreement|exports|client", b, re.I))),
            ("required", "Consideration, payment schedule & tax/GST allocation", lambda c, b: bool(re.search(r"rs\.?|inr|₹|consideration|payment|invoice|gst|fee", b, re.I))),
            ("required", "Mutual obligations, performance milestones & delivery timelines", lambda c, b: bool(re.search(r"deliver|milestone|supply|service|perform|obligation|breach", b, re.I))),
            ("recommended", "Indemnity, limitation of liability & force majeure clauses", lambda c, b: bool(re.search(r"indemn|liabilit|force\s+majeure|warrant", b, re.I))),
            ("recommended", "Termination, cure period, notice & arbitration/forum clause", lambda c, b: bool(re.search(r"terminat|notice|cure|arbitrat|jurisdiction|dispute", b, re.I))),
            ("legal_verification", "Verify state stamp duty, registration requirement (if immovable property > Rs. 100), and Section 10/23 Contract Act validity", lambda c, b: False),
        ],
        "prayer_default": (
            "IN WITNESS WHEREOF, the Parties execute this Agreement in respect of {case_ref} through their duly "
            "authorized signatories on the date written below, subject to applicable stamp duty and registration laws."
        ),
        "interim_default": "",
        "missing_grounds_hints": [
            ("Risk allocation & cap on liability", "Verify mutual warranties, indemnity carve-outs, and whether consequential damages are excluded."),
            ("Termination for breach & cure notice", "Link breach remedies clearly to written cure notice and documented delivery acceptance milestones."),
        ],
        "counterarguments": [
            "Hypothetical contractual challenge: restraint of trade (Sec. 27 Contract Act), unreasonable penalty clauses (Sec. 74), or unstamped instrument inadmissibility.",
        ],
    },
    "Case Summary": {
        "domain": "advisory_summary",
        "archetype": "advisory",
        "title_banner": "CONFIDENTIAL CASE SUMMARY & PREPARATION BRIEF (INTERNAL USE)",
        "applicant_role": "Instructing Counsel / Client",
        "opponent_role": "Opposing Side",
        "procedural_stage": "Internal case briefing & strategy synthesis",
        "verif_rule": "Internal Advocate Review Sign-Off (Not for Court Filing)",
        "prayer_label": "RECOMMENDED PROCEDURAL NEXT STEPS:",
        "checks": [
            ("required", "Case title, number, forum & current status", lambda c, b: bool(c.case_number and c.court_name)),
            ("required", "Material facts & chronological timeline", lambda c, b: bool(re.search(r"\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{4}-\d{2}-\d{2}", b))),
            ("required", "Uploaded documentary evidence inventory", lambda c, b: bool(re.search(r"\.pdf|\.docx|agreement|deed|fir|notice|order|receipt", b, re.I))),
            ("recommended", "Open gaps, contradictions & missing records", lambda c, b: bool(re.search(r"gap|missing|disput|alleg|contradict|refus", b, re.I))),
            ("legal_verification", "Confirm no confidential client notes are forwarded outside authorized case team", lambda c, b: False),
        ],
        "prayer_default": (
            "Recommended next actions for {case_ref}: (1) verify all original documentary annexures against extracted summaries; "
            "(2) obtain missing factual clarifications and dates from the client; (3) validate statutory limitation and forum rules "
            "prior to finalizing any court filing."
        ),
        "interim_default": "",
        "missing_grounds_hints": [
            ("Fact vs allegation matrix", "Keep undisputed documentary entries strictly separated from rival allegations pending proof."),
            ("Actionable evidence checklist", "Highlight missing certified copies, notices, or financial statements needed before drafting pleadings."),
        ],
        "counterarguments": [
            "Hypothetical vulnerability: adverse dates, missing acknowledgments, or unverified oral assertions requiring corroboration.",
        ],
    },
    "Legal Opinion": {
        "domain": "advisory_opinion",
        "archetype": "advisory",
        "title_banner": "PRIVILEGED & CONFIDENTIAL LEGAL OPINION (SUBJECT TO COUNSEL REVIEW)",
        "applicant_role": "Advocate Rendering Opinion",
        "opponent_role": "Client / Recipient",
        "procedural_stage": "Advisory evaluation prior to litigation or transaction",
        "verif_rule": "Advocate Signature, Date & Scope Limitations",
        "prayer_label": "CONCLUSION, STRATEGIC OPTIONS & CAVEATS:",
        "checks": [
            ("required", "Specific legal questions presented by client", lambda c, b: bool(re.search(r"issue|question|breach|dispute|order|liability|remedy|claim", b, re.I))),
            ("required", "Documents & factual assumptions relied upon", lambda c, b: bool(re.search(r"deed|agreement|notice|order|record|fir|pdf", b, re.I))),
            ("recommended", "Statutory provisions & judicial authorities considered", lambda c, b: bool(re.search(r"section|sec\.?|article|act|bns|bnss|cpc|contract|constitution", b, re.I))),
            ("recommended", "Balanced assessment of risks, counterarguments & caveats", lambda c, b: bool(re.search(r"risk|limitation|disput|caveat|oppos|challenge", b, re.I))),
            ("legal_verification", "Verify current-law status & judicial overrulings independently (no live reporter API enabled)", lambda c, b: False),
        ],
        "prayer_default": (
            "Conclusion for {case_ref}: Based strictly on the records examined, Counsel advises evaluating documented strengths "
            "against procedural risks, limitation, and evidentiary gaps before committing to litigation. This draft opinion is "
            "NOT a guarantee of outcome and requires independent advocate approval."
        ),
        "interim_default": "",
        "missing_grounds_hints": [
            ("Explicit assumptions & exclusions", "State clearly which factual assertions remain unverified by original documents."),
            ("Balanced legal risk assessment", "Outline both viable remedies and realistic opposing defences rather than one-sided advocacy."),
        ],
        "counterarguments": [
            "Hypothetical opposing position: alternative contractual interpretation, statutory bar, or evidentiary burden on the client.",
        ],
    },
    "Reply": {
        "domain": "notice_reply",
        "archetype": "responsive",
        "title_banner": "REPLY TO LEGAL NOTICE / SHOW-CAUSE NOTICE (WITHOUT PREJUDICE)",
        "applicant_role": "Noticee / Client",
        "opponent_role": "Sender / Authority",
        "procedural_stage": "Pre-litigation / administrative reply stage",
        "verif_rule": "Advocate Sign-Off, Dispatch Mode (RPAD/Email) & Record Proof",
        "prayer_label": "RESERVATION OF RIGHTS & DEMAND TO WITHDRAW:",
        "checks": [
            ("required", "Reference & date of incoming notice being answered", lambda c, b: bool(re.search(r"notice|letter|dated|received|show[- ]cause", b, re.I))),
            ("required", "Specific rebuttal of each factual claim or demand", lambda c, b: bool(re.search(r"deni|disput|paid|perform|breach|refut|contrary", b, re.I))),
            ("recommended", "Supporting receipts, correspondence & proof of dispatch", lambda c, b: bool(re.search(r"receipt|rtgs|email|invoice|proof|agreement|acknowl", b, re.I))),
            ("legal_verification", "Verify statutory reply window (e.g., Sec. 138 NI Act 15-day window or show-cause deadline) without inventing dates", lambda c, b: False),
        ],
        "prayer_default": (
            "Accordingly, on behalf of our client in {case_ref}, the unfounded claims/demands stated in the incoming notice "
            "are denied and required to be withdrawn. Our client expressly reserves all civil, criminal, and equitable rights "
            "and remedies, and issues this Reply strictly without prejudice."
        ),
        "interim_default": "",
        "missing_grounds_hints": [
            ("Non-waiver & without-prejudice posture", "Preserve limitation, jurisdictional, and substantive defences without making unintended admissions."),
            ("Documented performance / part-payment", "Cite exact receipts, invoices, or emails disproving alleged default."),
        ],
        "counterarguments": [
            "Hypothetical sender escalation: subsequent suit, complaint, or statutory proceeding relying on notice timeline.",
        ],
    },
    "Custom Document": {
        "domain": "custom_instrument",
        "archetype": "custom",
        "title_banner": "CUSTOM LEGAL INSTRUMENT (TAILORED FOR ADVOCATE REVIEW)",
        "applicant_role": "Client / Party",
        "opponent_role": "Counterparty / Forum",
        "procedural_stage": "Tailored legal drafting per explicit instructions",
        "verif_rule": "Advocate Verification of Custom Structure, Forum & Execution Rules",
        "prayer_label": "OPERATIVE CLAUSES / RELIEF SOUGHT:",
        "checks": [
            ("required", "Explicit drafting purpose & intended recipient/forum", lambda c, b: bool(re.search(r"purpose|notice|agreement|petition|letter|dispute|order|claim", b, re.I))),
            ("required", "Identified parties & material facts from authorized records", lambda c, b: bool(c.client_name and (c.description or re.search(r"dated|record|agreement", b, re.I)))),
            ("recommended", "Required custom sections & applicable statutory framework", lambda c, b: bool(re.search(r"section|clause|act|term|relief|ground", b, re.I))),
            ("legal_verification", "Verify instrument type, stamp duty, court fee & procedural execution formalities with Counsel", lambda c, b: False),
        ],
        "prayer_default": (
            "The operative provisions and requested relief in relation to {case_ref} take effect solely as confirmed "
            "and finalized by instructing Counsel upon verification of all attached schedules and legal requirements."
        ),
        "interim_default": "",
        "missing_grounds_hints": [
            ("Clarity of operative purpose", "Confirm whether the instrument is judicial, quasi-judicial, contractual, or advisory so correct formal language is finalized."),
            ("Execution & attachment completeness", "Ensure every referenced annexure or schedule is numbered and attached prior to dispatch or filing."),
        ],
        "counterarguments": [
            "Hypothetical formal defect: incorrect forum caption, missing execution formalities, or ambiguous operative obligation.",
        ],
    },
    "Criminal Petition": {
        "domain": "criminal_inherent",
        "archetype": "litigation",
        "title_banner": "CRIMINAL PETITION (SECTION 528 BNSS, 2023 — INHERENT JURISDICTION)",
        "applicant_role": "Petitioner / Accused",
        "opponent_role": "Respondent / State & Complainant",
        "procedural_stage": "High Court criminal petition / quashing / procedural challenge",
        "verif_rule": "High Court Criminal Petition Affidavit & Verification",
        "prayer_label": "PRAYER:",
        "checks": [
            ("required", "FIR / Crime / CC number, police station & impugned proceeding", lambda c, b: bool(c.case_number or re.search(r"fir|crime|cc|chargesheet|order|proceedings", b, re.I))),
            ("required", "Specific legal basis invoking inherent jurisdiction (abuse of process / civil dispute)", lambda c, b: bool(re.search(r"civil|abuse|section|bns|bnss|quash|order|dispute|breach", b, re.I))),
            ("recommended", "Status of investigation / chargesheet / trial stage", lambda c, b: bool(re.search(r"chargesheet|trial|investigation|cognizance|summon|remand", b, re.I))),
            ("recommended", "Prior petitions or alternative remedies exhausted", lambda c, b: bool(re.search(r"prior|previous|earlier|remedy|revision", b, re.I))),
            ("legal_verification", "Confirm maintainability under Section 528 BNSS (formerly Sec. 482 CrPC) & non-suppression of pending petitions", lambda c, b: False),
        ],
        "prayer_default": (
            "It is most respectfully prayed that this Hon'ble Court may be pleased to exercise its inherent jurisdiction "
            "and quash/set aside the impugned criminal proceedings in {case_ref} insofar as they concern the Petitioner, "
            "and pass such further orders as the ends of justice require."
        ),
        "interim_default": "Grant interim stay of further coercive proceedings/personal appearance pending disposal of the Criminal Petition.",
        "missing_grounds_hints": [
            ("Civil complexion vs criminal intent", "Explain using documentary records why an uncontroverted contractual/civil breach does not disclose essential criminal ingredients."),
            ("Preventing abuse of process", "Demonstrate concrete prejudice from continuing proceedings where the record itself negates the alleged offence."),
        ],
        "counterarguments": [
            "Hypothetical State objection: disputed factual defences ordinarily belong at trial and inherent powers are exercised sparingly.",
        ],
    },
    "Civil Petition": {
        "domain": "civil_petition",
        "archetype": "litigation",
        "title_banner": "CIVIL PETITION / ORIGINAL CIVIL PLEADING (CPC)",
        "applicant_role": "Petitioner / Plaintiff",
        "opponent_role": "Respondent / Defendant",
        "procedural_stage": "Original civil proceeding / adjudication",
        "verif_rule": "Order VI Rule 15 CPC Verification & Supporting Affidavit",
        "prayer_label": "MAIN PRAYER:",
        "checks": [
            ("required", "Specific cause of action & date it arose", lambda c, b: bool(re.search(r"breach|refus|disput|order|dated|cause|notice", b, re.I))),
            ("required", "Territorial & pecuniary jurisdiction basis", lambda c, b: bool(c.court_name or re.search(r"jurisdiction|value|rs\.?|inr|₹", b, re.I))),
            ("required", "Concrete relief sought & documentary proof", lambda c, b: bool(re.search(r"agreement|deed|invoice|receipt|notice|record|pdf", b, re.I))),
            ("recommended", "Valuation & court fee statement", lambda c, b: bool(re.search(r"court\s+fee|valuation|stamp", b, re.I))),
            ("legal_verification", "Verify Limitation Act period and whether pre-institution mediation (Commercial Courts Sec. 12A) applies", lambda c, b: False),
        ],
        "prayer_default": (
            "It is most respectfully prayed that this Hon'ble Court may be pleased to allow the present Civil Petition "
            "in {case_ref}, grant the substantive civil relief sought on verified facts, and award costs of the proceeding."
        ),
        "interim_default": "Grant appropriate interlocutory protection preserving the subject matter of the dispute pending final decree.",
        "missing_grounds_hints": [
            ("Material fact & breach linkage", "Connect each breached contractual or statutory obligation directly to documentary proof and accrued prejudice."),
            ("Jurisdiction, valuation & limitation", "Confirm court fee, pecuniary slab, and absence of statutory bar prior to filing."),
        ],
        "counterarguments": [
            "Hypothetical defence objection: maintainability, non-joinder, limitation, or contractual arbitration clause (Sec. 8 Arbitration Act).",
        ],
    },
    "Appeal Petition": {
        "domain": "appellate_memorandum",
        "archetype": "appellate_revisional",
        "title_banner": "MEMORANDUM OF APPEAL (CHALLENGING IMPUGNED JUDGMENT / ORDER)",
        "applicant_role": "Appellant",
        "opponent_role": "Respondent",
        "procedural_stage": "Appellate challenge against lower court/authority order",
        "verif_rule": "Appellant & Counsel Verification + Certified Copy Checklist",
        "prayer_label": "PRAYER IN APPEAL:",
        "checks": [
            ("required", "Impugned judgment/decree/order date & court/authority passed by", lambda c, b: bool(re.search(r"order|judgment|decree|impugned|dated|passed", b, re.I))),
            ("required", "Specific findings of error of law or fact challenged", lambda c, b: bool(re.search(r"err|without\s+hearing|arbitrar|evidence|contrary|misread|violation", b, re.I))),
            ("recommended", "Certified copy availability & appeal limitation check", lambda c, b: bool(re.search(r"certified|copy|limitation|condon|delay|days", b, re.I))),
            ("recommended", "Trial court record / exhibit citations", lambda c, b: bool(re.search(r"exhibit|record|pw|dw|document|pdf|annexure", b, re.I))),
            ("legal_verification", "Confirm appeal maintainability, forum hierarchy, court fee, and exact statutory limitation period (never invent deadline)", lambda c, b: False),
        ],
        "prayer_default": (
            "It is most respectfully prayed that this Hon'ble Appellate Court may be pleased to allow the present Appeal, "
            "set aside/modify the impugned judgment/order in {case_ref}, and grant consequential relief with costs."
        ),
        "interim_default": "Stay operation and execution of the impugned judgment/order pending final disposal of the present Appeal.",
        "missing_grounds_hints": [
            ("Specific error in impugned finding", "Identify exact paragraphs or omissions where the forum below ignored material documentary evidence or applied wrong law."),
            ("Statutory limitation & condonation", "If filed beyond ordinary limitation, prepare a separate delay condonation application with verified cause."),
        ],
        "counterarguments": [
            "Hypothetical respondent contention: concurrent findings of fact, limitation bar, or lack of substantial question of law (in Second Appeal).",
        ],
    },
    "Family Court Petition": {
        "domain": "family_general",
        "archetype": "litigation",
        "title_banner": "FAMILY COURT PETITION (FAMILY COURTS ACT, 1984)",
        "applicant_role": "Petitioner",
        "opponent_role": "Respondent",
        "procedural_stage": "Family Court original proceeding (conciliation-sensitive)",
        "verif_rule": "Family Court Verification & Privacy Safeguards",
        "prayer_label": "PRAYER:",
        "checks": [
            ("required", "Relationship details, marriage date & ordinary residence", lambda c, b: bool(re.search(r"marri|spouse|family|child|resid|wife|husband|dependent", b, re.I))),
            ("required", "Nature of matrimonial / family dispute & specific relief sought", lambda c, b: bool(re.search(r"disput|separat|support|custod|restitut|neglect|relief|order", b, re.I))),
            ("recommended", "Details of any pending connected family/criminal proceedings", lambda c, b: bool(re.search(r"pending|mc|fc|dv|connected|prior", b, re.I))),
            ("legal_verification", "Ensure privacy masking of minor children & confirm territorial jurisdiction under Family Courts Act / personal law", lambda c, b: False),
        ],
        "prayer_default": (
            "It is most respectfully prayed that this Hon'ble Family Court may be pleased to adjudicate the dispute in {case_ref} "
            "keeping equity, family welfare, and statutory rights foremost, and grant the relief prayed for."
        ),
        "interim_default": "Pass appropriate interim protective, financial, or visitation arrangements pending conciliation and final adjudication.",
        "missing_grounds_hints": [
            ("Conciliation readiness", "Note willingness to participate in court-mandated Family Court counselling/mediation where appropriate."),
            ("Restrained, dignified pleading tone", "Present verifiable factual events cleanly without sensationalized or unsubstantiated accusations."),
        ],
        "counterarguments": [
            "Hypothetical opposing contention: territorial jurisdiction objection, competing family narratives, or cross-petition for alternate relief.",
        ],
    },
    "Divorce Petition": {
        "domain": "family_divorce",
        "archetype": "litigation",
        "title_banner": "PETITION FOR DISSOLUTION OF MARRIAGE (DIVORCE)",
        "applicant_role": "Petitioner",
        "opponent_role": "Respondent",
        "procedural_stage": "Matrimonial dissolution pleading stage",
        "verif_rule": "Statutory Non-Collusion Verification & Accompanying Affidavit",
        "prayer_label": "PRAYER FOR DECREE OF DIVORCE:",
        "checks": [
            ("required", "Date, place & applicable personal law of marriage solemnization", lambda c, b: bool(re.search(r"marri|solemniz|hindu|special\s+marriage|christian|muslim|dated", b, re.I))),
            ("required", "Last resided together & separation chronology", lambda c, b: bool(re.search(r"resid|separat|since|cohabit|desert|cruel", b, re.I))),
            ("required", "Specific statutory ground pleaded with factual particulars", lambda c, b: bool(re.search(r"cruel|desert|consent|mutual|irretriev|ground|adulter|section", b, re.I))),
            ("recommended", "Children, custody, alimony / maintenance & stridhan disclosures", lambda c, b: bool(re.search(r"child|minor|custod|alimony|mainten|stridhan|tuition", b, re.I))),
            ("legal_verification", "Verify non-collusion, statutory cooling-off/separation period, and bar of condonation/delay under applicable personal law", lambda c, b: False),
        ],
        "prayer_default": (
            "It is most respectfully prayed that this Hon'ble Family Court may be pleased to pass a decree dissolving the "
            "marriage between the parties in {case_ref} on the pleaded statutory ground(s), together with appropriate "
            "ancillary directions regarding custody, maintenance, and litigation expenses as established on record."
        ),
        "interim_default": "Grant interim directions protecting minor child schooling/visitation and essential interim sustenance pending disposal.",
        "missing_grounds_hints": [
            ("Particularized statutory grounds", "Tie every alleged matrimonial incident to specific dates and circumstances rather than vague generalizations."),
            ("Absence of collusion / unnecessary delay", "Address statutory requirements confirming the petition is not collusive and explain any delay prior to filing."),
        ],
        "counterarguments": [
            "Hypothetical defence contention: condonation, lack of corroboration, counter-allegations, or plea for restitution of conjugal rights.",
        ],
    },
    "Interim Application": {
        "domain": "interlocutory_ia",
        "archetype": "litigation",
        "title_banner": "INTERLOCUTORY / INTERIM APPLICATION (PENDING MAIN PROCEEDING)",
        "applicant_role": "Applicant / Petitioner",
        "opponent_role": "Respondent",
        "procedural_stage": "Interlocutory stage within main pending proceeding",
        "verif_rule": "Supporting Affidavit of Urgency & Verification",
        "prayer_label": "INTERIM PRAYER:",
        "checks": [
            ("required", "Main suit / petition number & linkage to current IA", lambda c, b: bool(c.case_number or re.search(r"suit|petition|os|wp|cs|main\s+matter|pending", b, re.I))),
            ("required", "Specific interlocutory direction sought pending final hearing", lambda c, b: bool(re.search(r"interim|stay|direct|protect|release|status\s+quo|urgent|order", b, re.I))),
            ("required", "Immediate prejudice / urgency if relief is deferred", lambda c, b: bool(re.search(r"urgent|irreparab|prejudic|loss|cancel|threat|pending|immediate", b, re.I))),
            ("recommended", "Narrowly tailored bond / undertaking offered", lambda c, b: bool(re.search(r"undertak|bond|cooperat|condition|subject\s+to", b, re.I))),
            ("legal_verification", "Ensure interim relief does not seek final decree prematurely except in recognized exceptional circumstances", lambda c, b: False),
        ],
        "prayer_default": (
            "For the reasons stated in the accompanying affidavit, it is most respectfully prayed that pending final disposal "
            "of the main proceeding in {case_ref}, this Hon'ble Court may be pleased to pass the urgent interlocutory order "
            "specifically sought herein to preserve the parties' rights and prevent irreversible prejudice."
        ),
        "interim_default": "Grant ex-parte ad-interim status quo / protective directions returnable on an urgent date.",
        "missing_grounds_hints": [
            ("Connection to main proceeding", "Keep the interim application narrowly confined to protecting the efficacy of the final relief claimed in the main matter."),
            ("Demonstrated urgency", "Explain concretely what irreversible event will occur before final hearing without immediate judicial intervention."),
        ],
        "counterarguments": [
            "Hypothetical objection: granting interim relief would virtually decree the main suit without trial or lacks urgency.",
        ],
    },
    "Injunction Application": {
        "domain": "civil_injunction_o39",
        "archetype": "litigation",
        "title_banner": "APPLICATION FOR TEMPORARY INJUNCTION (ORDER XXXIX RULES 1 & 2 CPC)",
        "applicant_role": "Petitioner / Plaintiff",
        "opponent_role": "Respondent / Defendant",
        "procedural_stage": "Interlocutory injunction stage in civil suit",
        "verif_rule": "Supporting Affidavit & Schedule Verification",
        "prayer_label": "PRAYER FOR TEMPORARY INJUNCTION:",
        "checks": [
            ("required", "Subject property / right threatened with alienation, damage, or breach", lambda c, b: bool(re.search(r"property|survey|plot|alienat|sale|encumb|breach|threat|possess", b, re.I))),
            ("required", "Prima facie case backed by documentary title/agreement", lambda c, b: bool(re.search(r"deed|agreement|title|notice|encumbrance|receipt|record|pdf", b, re.I))),
            ("required", "Specific act sought to be restrained", lambda c, b: bool(re.search(r"restrain|injunct|alienat|interfere|cancel|stay|status\s+quo", b, re.I))),
            ("recommended", "Balance of convenience & irreparable injury facts", lambda c, b: bool(re.search(r"balance|convenience|irreparab|loss|injury|third[- ]party", b, re.I))),
            ("legal_verification", "Verify Order XXXIX Rule 3 CPC notice requirement if seeking ex-parte ad-interim injunction", lambda c, b: False),
        ],
        "prayer_default": (
            "It is most respectfully prayed that this Hon'ble Court may be pleased to grant a Temporary Injunction under "
            "Order XXXIX Rules 1 and 2 CPC restraining the Respondent(s) in {case_ref} from alienating, encumbering, "
            "interfering with possession, or creating third-party rights pending disposal of the suit."
        ),
        "interim_default": "Grant ad-interim ex-parte status quo protection until service of notice and hearing of the opposite party.",
        "missing_grounds_hints": [
            ("Triad Element 1 — Prima Facie Case", "Tie documented title, possession, or binding contractual right directly to the threat requiring restraint."),
            ("Triad Element 2 — Balance of Convenience", "Show why maintaining status quo causes far less hardship than permitting unilateral alteration pending suit."),
            ("Triad Element 3 — Irreparable Injury", "Explain why monetary compensation would be inadequate if third-party rights or irreversible harm arise."),
        ],
        "counterarguments": [
            "Hypothetical objection: adequate remedy in damages (Sec. 41(h) Specific Relief Act), suppression of facts, or absence of actual imminent threat.",
        ],
    },
    "Criminal Revision Petition": {
        "domain": "criminal_revision",
        "archetype": "appellate_revisional",
        "title_banner": "CRIMINAL REVISION PETITION (SECTIONS 438 & 442 BNSS, 2023)",
        "applicant_role": "Revision Petitioner",
        "opponent_role": "Respondent / State",
        "procedural_stage": "Revisional scrutiny of subordinate criminal court order",
        "verif_rule": "Revision Affidavit & Impugned Order Copy Checklist",
        "prayer_label": "PRAYER IN REVISION:",
        "checks": [
            ("required", "Impugned subordinate court order, date & case reference", lambda c, b: bool(re.search(r"order|dated|impugned|magistrate|sessions|jmfc|cr|fir", b, re.I))),
            ("required", "Correctness, legality, or propriety defect (not mere factual disagreement)", lambda c, b: bool(re.search(r"illegal|improper|jurisdiction|without\s+hearing|arbitrar|error|procedure|record", b, re.I))),
            ("recommended", "Confirmation impugned order is final / intermediate (not barred interlocutory)", lambda c, b: bool(re.search(r"final|intermediate|interlocutory|maintainab|438|397", b, re.I))),
            ("legal_verification", "Verify revisional bar under Sec. 438(2) BNSS (interlocutory orders) & second-revision bar under Sec. 438(3) BNSS", lambda c, b: False),
        ],
        "prayer_default": (
            "It is most respectfully prayed that this Hon'ble Court may be pleased to call for the records of {case_ref}, "
            "examine the legality and propriety of the impugned order, and set aside/modify the same in accordance with law."
        ),
        "interim_default": "Stay operation of the impugned order pending calling of records and final disposal of the Criminal Revision Petition.",
        "missing_grounds_hints": [
            ("Jurisdictional / procedural error focus", "Frame grounds around patent illegality, procedural breach, or non-consideration of record rather than routine re-appreciation of evidence."),
            ("Maintainability past interlocutory bar", "Address why the impugned order substantially determines rights and is revisable under Section 438 BNSS."),
        ],
        "counterarguments": [
            "Hypothetical State objection: order is purely interlocutory (barred under Sec. 438(2) BNSS) or falls within discretionary magistrate authority.",
        ],
    },
    "Discharge Petition": {
        "domain": "criminal_discharge",
        "archetype": "appellate_revisional",
        "title_banner": "APPLICATION FOR DISCHARGE (SECTION 250 / 262 BNSS, 2023)",
        "applicant_role": "Accused / Applicant",
        "opponent_role": "State / Prosecution",
        "procedural_stage": "Pre-charge scrutiny under BNSS",
        "verif_rule": "Counsel Submission & Record Cross-Reference Verification",
        "prayer_label": "PRAYER FOR DISCHARGE:",
        "checks": [
            ("required", "Chargesheet / final report & specific offences alleged", lambda c, b: bool(re.search(r"chargesheet|final\s+report|section|bns|ipc|fir|offence|charge", b, re.I))),
            ("required", "Missing essential ingredient(s) even on prosecution record taken at face value", lambda c, b: bool(re.search(r"record|ingredient|cheating|intent|receipt|paid|seiz|groundless|no\s+prima\s+facie", b, re.I))),
            ("recommended", "Specific statements/documents relied on in final report", lambda c, b: bool(re.search(r"panchanama|witness|document|pdf|receipt|statement|annexure", b, re.I))),
            ("legal_verification", "Confirm statutory stage (Sec. 250 Sessions / Sec. 262 Warrant Trial BNSS) before framing of charge", lambda c, b: False),
        ],
        "prayer_default": (
            "In view of the absence of sufficient grounds or grave suspicion arising from the prosecution record in {case_ref}, "
            "it is most respectfully prayed that this Hon'ble Court may be pleased to discharge the Applicant/Accused "
            "of the alleged offences in accordance with law."
        ),
        "interim_default": "Defer framing of formal charges pending hearing and reasoned orders on the present Discharge Application.",
        "missing_grounds_hints": [
            ("Lack of grave suspicion on prosecution record", "Argue strictly from the final report and annexed records without relying on contested external defence evidence."),
            ("Missing statutory ingredient", "Demonstrate which essential element (e.g., dishonest inception, entrustment, overt act) is completely absent on the record."),
        ],
        "counterarguments": [
            "Hypothetical prosecution objection: at charge stage only prima facie grave suspicion is required, and probative weight is reserved for trial.",
        ],
    },
}


def build_archetype_sections(
    *,
    profile: dict[str, Any],
    template: LegalTemplateDefinition,
    case: Case,
    court_hdr: str,
    case_ref: str,
    fictional_warning_banner: str,
    parties_block: str,
    opening: str,
    syn_anchor: str,
    chronology_block: str,
    fact_paras: list[str],
    allegs_block: str,
    laws_block: str,
    grounds_paras: list[str],
    annexure_block: str,
    interim_text: str,
    prayer_text: str,
    verif_rule: str,
    instructions: str | None,
    language: str,
    mode: str,
    dossier: dict[str, Any],
) -> list[str]:
    """Assemble genuinely distinct, legally authentic section flows per document archetype."""
    arch = profile.get("archetype", "litigation")
    banner = profile["title_banner"]
    app_role = profile.get("applicant_role", "Applicant")
    prayer_label = profile.get("prayer_label", "PRAYER:")
    stage = profile.get("procedural_stage", "Draft preparation")
    facts_joined = "\n\n".join(fact_paras)
    grounds_joined = "\n\n".join(grounds_paras)
    dates_summary = ", ".join(dossier.get("dates_found")[:6]) or "[VERIFY DATES]"
    amounts_summary = ", ".join(dossier.get("amounts_found")[:4]) or "[VERIFY AMOUNTS / NA]"

    if arch == "commercial":
        secs = [
            f"{fictional_warning_banner}{banner}\nInstrument Reference: {case_ref} | Matter: {case.title}\nGoverning Framework: {template.jurisdiction} | Stage: {stage}",
            f"1. CONTRACTING PARTIES:\n{parties_block}",
            f"2. RECITALS & COMMERCIAL BACKGROUND:\n{facts_joined}",
            f"3. SCOPE, DELIVERABLES & MUTUAL OBLIGATIONS:\nRecorded commercial context: {syn_anchor}\nKey dates recorded: {dates_summary} | Key value references: {amounts_summary}\n"
            + (f"Specific commercial brief: {instructions.strip()[:900]}\n" if instructions and instructions.strip() else "")
            + "- Exact delivery milestones, quality benchmarks, and acceptance criteria: [VERIFY COMMERCIAL SCHEDULE].",
            f"4. CONSIDERATION, PAYMENT & STATUTORY COMPLIANCE:\n{laws_block}\n- Tax/GST allocation, invoice timelines, and bank mode: [VERIFY PAYMENT & STAMP DUTY TERMS].",
            f"5. KEY LEGAL TERMS, RISK ALLOCATION & DISPUTE RESOLUTION:\n{grounds_joined}\n"
            "- Confidentiality, Intellectual Property, Indemnity & Liability Cap: [VERIFY FINAL COMMERCIAL TERMS].\n"
            "- Termination, Cure Notice Period & Force Majeure: [VERIFY NOTICE WINDOW & FORCE MAJEURE EVENTS].\n"
            f"- Governing Law & Dispute Resolution Seat: Laws of India; Seat/Forum [VERIFY SEAT / ARBITRATION CLAUSE].",
            f"6. SCHEDULES & ATTACHED DOCUMENTS:\n{annexure_block}",
            f"7. {prayer_label}\n{prayer_text}\n\n"
            f"FIRST PARTY: [AUTHORIZED SIGNATORY, DESIGNATION & SEAL] | DATE: [VERIFY DATE] | PLACE: [VERIFY PLACE]\n"
            f"SECOND PARTY: [AUTHORIZED SIGNATORY, DESIGNATION & SEAL] | WITNESS 1 & WITNESS 2: [VERIFY WITNESSES]\n"
            f"Verification Rule: {verif_rule} | Language: {language} | Mode: {mode}",
        ]
        return secs

    if arch == "advisory":
        is_opinion = template.document_type == "Legal Opinion"
        hdr_q = "2. QUESTIONS PRESENTED & ASSUMPTIONS:" if is_opinion else "2. PROCEDURAL POSTURE & CASE SNAPSHOT:"
        secs = [
            f"{fictional_warning_banner}{banner}\nMatter: {case.title} | Ref: {case_ref}\nForum / Context: {court_hdr} ({template.jurisdiction}) | Stage: {stage}",
            f"1. EXECUTIVE SUMMARY & PARTIES:\n{parties_block}\nKey overview: {syn_anchor}",
            f"{hdr_q}\nForum: {court_hdr} | Dates detected: {dates_summary} | Financial figures: {amounts_summary}\n"
            + (f"Counsel brief / query: {instructions.strip()[:900]}\n" if instructions and instructions.strip() else "")
            + "Assumptions: Strictly confined to authorized documents inspected below; unverified statements remain conditional.",
            f"3. CHRONOLOGY OF MATERIAL EVENTS:\n{chronology_block}",
            f"4. RECORD FACTS vs ALLEGATIONS:\n{facts_joined}\n\nDisputed / Alleged Points:\n{allegs_block}",
            f"5. APPLICABLE STATUTORY FRAMEWORK:\n{laws_block}",
            f"6. {'LEGAL ANALYSIS, AUTHORITIES & RISK ASSESSMENT' if is_opinion else 'KEY ISSUES, EVIDENCE GAPS & OBSERVATIONS'}:\n{grounds_joined}",
            f"7. EVIDENCE & DOCUMENT INVENTORY:\n{annexure_block}",
            f"8. {prayer_label}\n{prayer_text}\n\n"
            f"Prepared by: {app_role} [VERIFY ADVOCATE NAME & ENROLLMENT NO.] | Date: [VERIFY DATE]\n"
            f"Notice: {verif_rule} | Language: {language} | Mode: {mode}",
        ]
        return secs

    if arch == "sworn_affidavit":
        return [
            f"{fictional_warning_banner}IN THE {court_hdr}\n{banner}\nMatter: {case.title} | Ref: {case_ref} | Jurisdiction: {template.jurisdiction}",
            f"DEPONENT PARTICULARS:\nI, {case.client_name or '[DEPONENT FULL NAME]'}, [AGE], [S/O, D/O OR W/O], [OCCUPATION], residing at [VERIFY ADDRESS], do hereby solemnly affirm and state on oath as follows:",
            f"1. AUTHORITY & PURPOSE:\nThis Affidavit is sworn in connection with {case_ref} ({stage})."
            + (f" Instructing note: {instructions.strip()[:600]}" if instructions and instructions.strip() else ""),
            f"2. SWORN FACTUAL STATEMENTS (SOURCE-DEMARCATED):\n{facts_joined}",
            f"3. EVIDENTIARY CLARIFICATIONS & DOCUMENTARY RECORD:\n{grounds_joined}",
            f"4. ANNEXURES REFERRED TO ON OATH:\n{annexure_block}",
            f"5. {prayer_label}\n{prayer_text}\n\n"
            f"VERIFICATION ({verif_rule}):\n"
            f"Verified at [VERIFY PLACE] on [VERIFY DATE] that the paragraphs derived from personal knowledge are true to my knowledge "
            f"and those based on official/documentary records are believed true upon inspection. Nothing material has been concealed.\n\n"
            f"DEPONENT [SIGNATURE]  |  SWORN BEFORE ME: [NOTARY / OATH COMMISSIONER SEAL & REG. NO.]\n"
            f"Language: {language} | Mode: {mode}",
        ]

    if arch == "responsive":
        resp_title = (
            "PRELIMINARY OBJECTIONS & NON-WAIVER:"
            if template.document_type in {"Counter Affidavit", "Written Statement"}
            else "WITHOUT-PREJUDICE STAND & PRELIMINARY OBJECTIONS:"
        )
        para_title = (
            "PARA-WISE TRAVERSE & SPECIFIC DENIALS (ORDER VIII RULES 3–5 CPC):"
            if template.document_type == "Written Statement"
            else "PARA-WISE REBUTTAL OF OPPOSING CLAIMS & ALLEGATIONS:"
        )
        secs = [
            f"{fictional_warning_banner}IN THE {court_hdr}\n{banner}\nMatter: {case.title} | Ref: {case_ref}\nJurisdiction: {template.jurisdiction} | Stage: {stage}",
            f"CAUSE TITLE / PARTIES:\n{parties_block}",
            f"{resp_title}\n{opening}\n- All objections regarding maintainability, territorial/pecuniary jurisdiction, limitation, and suppression of facts are expressly reserved.",
        ]
        if mode != "concise":
            secs.append(f"LIST OF DATES & CHRONOLOGY:\n{chronology_block}")
        secs.extend([
            f"TRUE FACTS FROM AUTHORIZED RECORDS:\n{facts_joined}",
            f"{para_title}\n{allegs_block}",
            f"APPLICABLE LEGAL PROVISIONS:\n{laws_block}",
            f"SPECIFIC DEFENCES & LEGAL SUBMISSIONS:\n{grounds_joined}",
            f"DOCUMENTARY REBUTTAL & ANNEXURES:\n{annexure_block}",
        ])
        if interim_text:
            secs.append(f"OBJECTION TO INTERIM RELIEF:\n{interim_text}")
        secs.extend([
            f"{prayer_label}\n{prayer_text}",
            f"VERIFICATION ({verif_rule}):\nVerified at [VERIFY PLACE] on [VERIFY DATE].\n"
            f"{app_role} / Advocate [VERIFY ADVOCATE NAME, ENROLLMENT NO. & SIGNATURE]\n"
            f"Language: {language} | Mode: {mode}",
        ])
        return secs

    if arch == "appellate_revisional":
        std_hdr = (
            "STATUTORY DISCHARGE STANDARD (PRE-CHARGE SCRUTINY):"
            if template.document_type == "Discharge Petition"
            else "IMPUGNED ORDER, LIMITATION & STANDARD OF REVIEW:"
        )
        secs = [
            f"{fictional_warning_banner}IN THE {court_hdr}\n{banner}\nMatter: {case.title} | Ref: {case_ref}\nJurisdiction: {template.jurisdiction} | Stage: {stage}",
            f"CAUSE TITLE / PARTIES:\n{parties_block}",
            f"{std_hdr}\nDates on record: {dates_summary} | Impugned proceeding/order details: [VERIFY IMPUGNED ORDER DATE & CERTIFIED COPY].\n"
            "Limitation & maintainability must be independently confirmed against certified copy receipt dates [VERIFY LIMITATION].",
        ]
        if mode != "concise":
            secs.append(f"CHRONOLOGY OF PROCEEDINGS:\n{chronology_block}")
        secs.extend([
            f"SYNOPSIS:\n{syn_anchor}",
            f"RELEVANT RECORD FACTS:\n{facts_joined}",
            f"PROSECUTION / OPPOSING FINDINGS CHALLENGED:\n{allegs_block}",
            f"APPLICABLE STATUTORY PROVISIONS:\n{laws_block}",
            f"GROUNDS OF CHALLENGE:\n{grounds_joined}",
            f"RECORD EXHIBITS & ANNEXURE SCHEDULE:\n{annexure_block}",
        ])
        if interim_text:
            secs.append(f"INTERIM PROTECTION / STAY SOUGHT:\n{interim_text}")
        secs.extend([
            f"{prayer_label}\n{prayer_text}",
            f"VERIFICATION ({verif_rule}):\nVerified at [VERIFY PLACE] on [VERIFY DATE].\n"
            f"Advocate for {app_role} [VERIFY ADVOCATE NAME, ENROLLMENT NO. & SIGNATURE]\n"
            f"Language: {language} | Mode: {mode}",
        ])
        return secs

    if arch == "custom":
        req_secs = ", ".join(template.required_sections)
        return [
            f"{fictional_warning_banner}IN THE {court_hdr}\n{banner}\nMatter: {case.title} | Ref: {case_ref}\nJurisdiction: {template.jurisdiction} | Stage: {stage}",
            f"PARTIES:\n{parties_block}",
            f"CUSTOM STRUCTURE & MANDATE:\nRequested sections: {req_secs}\n"
            + (f"Instructing Counsel Mandate:\n{instructions.strip()[:1200]}" if instructions and instructions.strip() else "Mandate: [SPECIFY CUSTOM DOCUMENT OBJECTIVE]"),
            f"FACTUAL MATRIX & CHRONOLOGY:\n{facts_joined}\n\nChronology:\n{chronology_block}",
            f"APPLICABLE PROVISIONS:\n{laws_block}",
            f"SUBSTANTIVE SUBMISSIONS & CLAUSES:\n{grounds_joined}",
            f"SCHEDULES & ANNEXURES:\n{annexure_block}",
            f"{prayer_label}\n{prayer_text}",
            f"VERIFICATION ({verif_rule}):\nVerified at [VERIFY PLACE] on [VERIFY DATE].\n"
            f"Advocate for {app_role} [VERIFY ADVOCATE NAME, ENROLLMENT NO. & SIGNATURE]\n"
            f"Language: {language} | Mode: {mode}",
        ]

    # arch == "litigation" (Criminal Petition, Civil Petition, Family Court Petition, Divorce Petition, Interim App, Injunction App)
    extra_block = ""
    if template.document_type == "Injunction Application":
        extra_block = (
            "ORDER XXXIX RULE 1–2 CPC TRIAD CHECKLIST:\n"
            "  - Prima Facie Case: Linked to documented title/agreement below.\n"
            "  - Balance of Convenience: Preserving status quo prevents unilateral prejudice.\n"
            "  - Irreparable Injury: Assess whether third-party rights or non-compensable harm are threatened [VERIFY]."
        )
    elif template.document_type in {"Family Court Petition", "Divorce Petition"}:
        extra_block = (
            "CONCILIATION, PRIVACY & STATUTORY COMPLIANCE:\n"
            "  - Non-collusion, territorial residence, and conciliation readiness to be verified with client [VERIFY].\n"
            "  - Mask minor child identifiers in public/filing annexures as directed by Family Court practice."
        )
    elif template.document_type == "Interim Application":
        extra_block = (
            f"LINKAGE TO MAIN PROCEEDING:\n"
            f"  - Filed inside main matter {case_ref}; urgent protective relief is confined strictly to preserving efficacy of final adjudication."
        )
    else:
        extra_block = (
            f"JURISDICTION, MAINTAINABILITY & LIMITATION:\n"
            f"  - Forum: {court_hdr} ({template.jurisdiction}). Independently verify territorial/pecuniary jurisdiction and statutory limitation [VERIFY JURISDICTION & LIMITATION]."
        )

    secs = [
        f"{fictional_warning_banner}IN THE {court_hdr}\n{banner}\nJurisdiction: {template.jurisdiction} | Stage: {stage}\nReference: {case_ref} | Matter: {case.title}",
        f"CAUSE TITLE / PARTIES:\n{parties_block}",
    ]
    if instructions and instructions.strip():
        secs.append(f"INSTRUCTING ADVOCATE BRIEF:\n{instructions.strip()[:1200]}")
    secs.append(f"SYNOPSIS:\n{syn_anchor}")
    if mode != "concise":
        secs.append(f"LIST OF DATES & CHRONOLOGY:\n{chronology_block}")
    secs.append(extra_block)
    secs.append(f"{opening}\n\nMATERIAL FACTS OF THE CASE:\n{facts_joined}")
    if allegs_block and "No separate opposing allegations" not in allegs_block:
        secs.append(f"OPPOSING ALLEGATIONS & DISPUTED POINTS:\n{allegs_block}")
    secs.extend([
        f"APPLICABLE STATUTORY PROVISIONS:\n{laws_block}",
        f"GROUNDS & LEGAL SUBMISSIONS:\n{grounds_joined}",
        f"DOCUMENTARY EVIDENCE & ANNEXURE SCHEDULE:\n{annexure_block}",
    ])
    if interim_text:
        secs.append(f"INTERIM RELIEF SOUGHT:\n{interim_text}")
    secs.extend([
        f"{prayer_label}\n{prayer_text}",
        f"VERIFICATION ({verif_rule}):\nVerified at [VERIFY PLACE] on [VERIFY DATE].\n"
        f"Advocate for {app_role} [VERIFY ADVOCATE NAME, ENROLLMENT NO. & SIGNATURE]\n"
        f"Language: {language} | Mode: {mode}",
    ])
    return secs
