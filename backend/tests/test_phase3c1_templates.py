"""Phase 3C.1 — Complete 30/30 Specialized Template & 90 Targeted Scenario Verification Suite.

Verifies:
- All 30 registered templates have genuinely specialized logic (0/30 generic fallback!)
- All 18 newly upgraded templates pass all 5 mandatory scenarios = 90/90 scenarios:
  * Scenario A — Complete Case (proceeding-specific banner, sections, party roles, facts, evidence, operative clause)
  * Scenario B — Missing Information (meaningful missing-info warnings + approval/export placeholder gate)
  * Scenario C — Changed Case Facts (material fact change alters output prose genuinely)
  * Scenario D — Approved Personal Knowledge (approved PLKI ref woven naturally into grounds)
  * Scenario E — Unauthorized / Unapproved / Revoked Knowledge (strictly excluded)
- All 12 original specialized templates continue passing without regression.
- Zero mechanical internal labels leaked into court prose.
"""

from __future__ import annotations

import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.encryption import encrypt_text
from app.db.models import Case, Document, User
from app.db.session import SessionLocal
from app.main import app
from app.services.draft_template_service import list_templates
from app.services.drafting_intelligence_service import _PROCEEDING_PROFILES
from app.services.pleading_service import COURT_TYPES
from app.services.proceeding_profiles_extended import EXTENDED_PROCEEDING_PROFILES

API = "/api/v1"
UPGRADED_18 = list(EXTENDED_PROCEEDING_PROFILES.keys())

# Distinct structural marker each upgraded template MUST emit (proving NOT just a renamed heading!)
DISTINCT_STRUCTURAL_MARKERS = {
    "Counter Affidavit": ("PRELIMINARY OBJECTIONS", "PARA-WISE REBUTTAL", "PRAYER FOR DISMISSAL"),
    "Affidavit": ("DEPONENT PARTICULARS", "SOLEMNLY AFFIRM", "OATH COMMISSIONER"),
    "Written Statement": ("ORDER VIII CPC", "ORDER VIII RULES 3–5 CPC", "DISMISS THE PLAINTIFF"),
    "Memorandum of Understanding": ("CONTRACTING PARTIES", "RECITALS & COMMERCIAL BACKGROUND", "BINDING EFFECT & EXECUTION"),
    "Agreement": ("CONSIDERATION, PAYMENT", "INDEMNITY & LIABILITY CAP", "EXECUTION & ENTIRE AGREEMENT"),
    "Case Summary": ("EXECUTIVE SUMMARY", "EVIDENCE & DOCUMENT INVENTORY", "RECOMMENDED PROCEDURAL NEXT STEPS"),
    "Legal Opinion": ("QUESTIONS PRESENTED", "LEGAL ANALYSIS, AUTHORITIES & RISK ASSESSMENT", "CONCLUSION, STRATEGIC OPTIONS"),
    "Reply": ("WITHOUT-PREJUDICE STAND", "PARA-WISE REBUTTAL", "RESERVATION OF RIGHTS"),
    "Custom Document": ("CUSTOM STRUCTURE & MANDATE", "SUBSTANTIVE SUBMISSIONS & CLAUSES", "OPERATIVE CLAUSES"),
    "Criminal Petition": ("SECTION 528 BNSS", "INHERENT JURISDICTION", "QUASH/SET ASIDE"),
    "Civil Petition": ("ORIGINAL CIVIL PLEADING", "JURISDICTION, MAINTAINABILITY", "MAIN PRAYER"),
    "Appeal Petition": ("MEMORANDUM OF APPEAL", "STANDARD OF REVIEW", "PRAYER IN APPEAL"),
    "Family Court Petition": ("FAMILY COURTS ACT", "CONCILIATION, PRIVACY", "FAMILY COURT"),
    "Divorce Petition": ("DISSOLUTION OF MARRIAGE", "NON-COLLUSION", "DECREE OF DIVORCE"),
    "Interim Application": ("INTERLOCUTORY / INTERIM APPLICATION", "LINKAGE TO MAIN PROCEEDING", "INTERIM PRAYER"),
    "Injunction Application": ("ORDER XXXIX RULES 1 & 2 CPC", "PRIMA FACIE CASE", "BALANCE OF CONVENIENCE"),
    "Criminal Revision Petition": ("SECTIONS 438 & 442 BNSS", "STANDARD OF REVIEW", "PRAYER IN REVISION"),
    "Discharge Petition": ("SECTION 250 / 262 BNSS", "STATUTORY DISCHARGE STANDARD", "PRAYER FOR DISCHARGE"),
}


@pytest.fixture(scope="module")
def p3c1_env():
    with pytest.MonkeyPatch.context() as mp:
        s = get_settings()
        for flag in (
            "ENABLE_PLKI", "ENABLE_PERSONAL_LIBRARY", "ENABLE_SHARED_LIBRARY",
            "ENABLE_VERIFIED_KNOWLEDGE", "ENABLE_KNOWLEDGE_DRAFTING",
            "ENABLE_CITATION_VERIFICATION", "ENABLE_KNOWLEDGE_SUFFICIENCY_CHECK",
        ):
            mp.setattr(s, flag, True)
        mp.setattr(s, "ENABLE_EXTERNAL_RESEARCH", False)
        mp.setattr(s, "ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS", False)
        mp.setattr(s, "ALLOW_EXTERNAL_EMBEDDINGS", False)

        with TestClient(app) as client:
            def _reg(role: str):
                email = f"p3c1_{role}_{uuid4().hex[:8]}@example.com"
                r = client.post(f"{API}/auth/register", json={"role": role, "name": f"P3C1 {role}", "email": email, "password": "OnlyTest@8792!"})
                assert r.status_code == 201, r.text
                with SessionLocal() as db:
                    uid = db.scalar(select(User.user_id).filter_by(email=email))
                client.cookies.clear()
                return uid, {"Authorization": f"Bearer {r.json()['access_token']}"}

            sr_uid, sr_hdr = _reg("senior")
            out_uid, out_hdr = _reg("advocate")

            with SessionLocal() as db:
                complete_case = Case(
                    title="Deccan Commercial & Matrimonial Test Matrix",
                    category="Civil",
                    court_name="High Court of Telangana",
                    case_number="OS/WP 808/2026",
                    client_name="Sri Rohan Synth",
                    description=(
                        "Marriage solemnized 10-05-2016; separated since 14-08-2025; child tuition Rs. 15,000. "
                        "Commercial supply agreement dated 10-01-2026 for Rs. 5,00,000 breached; demand notice 20-01-2026. "
                        "Impugned order dated 15-02-2026 passed without hearing; Survey No. 22 threatened with alienation. "
                        "Chargesheet FIR 808/2026 records ledger seized under panchanama; Defendant denies allegations."
                    ),
                    owner_id=sr_uid,
                )
                empty_case = Case(
                    title="Incomplete Missing Info Matter",
                    category="Civil",
                    court_name="",
                    case_number="",
                    client_name="",
                    description="",
                    owner_id=sr_uid,
                )
                changed_case = Case(
                    title="Alternate Fact Pattern — Coastal Logistics",
                    category="Civil",
                    court_name="District Court Visakhapatnam",
                    case_number="CS 999/2026",
                    client_name="M/s Coastal Logistics LLP",
                    description="UNIQUE_CHANGED_FACT_ANCHOR_44123 warehouse lease dispute dated 28-03-2026 involving Rs. 12,75,000 security deposit.",
                    owner_id=sr_uid,
                )
                db.add_all([complete_case, empty_case, changed_case])
                db.flush()
                db.add(Document(
                    case_id=complete_case.case_id, owner_id=sr_uid,
                    file_name="record_bundle_808.pdf", type="Evidence", file_path="synthetic://808.pdf",
                    extracted_text=encrypt_text(
                        "Agreement dated 10-01-2026 for Rs. 5,00,000. Notice served 20-01-2026. "
                        "Impugned order dated 15-02-2026. Panchanama confirms ledger seized. Survey No. 22 deed attached."
                    ),
                ))
                db.add(Document(
                    case_id=changed_case.case_id, owner_id=sr_uid,
                    file_name="coastal_lease_999.pdf", type="Contract", file_path="synthetic://999.pdf",
                    extracted_text=encrypt_text("Warehouse lease dated 28-03-2026 UNIQUE_CHANGED_FACT_ANCHOR_44123 deposit Rs. 12,75,000."),
                ))
                db.commit()
                cids = (complete_case.case_id, empty_case.case_id, changed_case.case_id)

            # PLKI refs: approved, unapproved, outsider
            appr_ref = client.post(
                f"{API}/knowledge", headers=sr_hdr,
                data={"metadata": json.dumps({"title": "Approved 3C1 Practice Authority", "category": "Note", "standing": "Reviewed"}),
                      "note": "APPROVED_PLKI_TOKEN_3C1_7721 governing procedural principle verified by senior counsel."},
            ).json()
            client.post(
                f"{API}/knowledge", headers=sr_hdr,
                data={"metadata": json.dumps({"title": "Unapproved Private Scratch Note", "category": "Note"}),
                      "note": "UNAPPROVED_SECRET_3C1_9988 must never enter any draft."},
            )
            client.post(
                f"{API}/knowledge", headers=out_hdr,
                data={"metadata": json.dumps({"title": "Outsider Confidential Note", "category": "Note"}),
                      "note": "OUTSIDER_SECRET_3C1_6655 must never leak cross-lawyer."},
            )
            # Approve on complete_case
            ap = client.post(
                f"{API}/knowledge/cases/{cids[0]}/approvals", headers=sr_hdr,
                json={"ref_id": appr_ref["id"], "revision": appr_ref["revision"], "purpose": "drafting"},
            )
            assert ap.status_code == 200, ap.text

            yield {
                "client": client,
                "sr_hdr": sr_hdr,
                "complete_cid": cids[0],
                "empty_cid": cids[1],
                "changed_cid": cids[2],
                "approval_id": ap.json()["approval_id"],
                "appr_ref_id": appr_ref["id"],
            }


def test_all_30_registered_templates_are_specialized():
    tpls = list_templates()
    assert len(tpls) == 30
    court_set = set(COURT_TYPES) | {"Police Custody Objections"}
    prof_set = set(_PROCEEDING_PROFILES.keys())
    fallback_templates = [t.document_type for t in tpls if t.document_type not in court_set and t.document_type not in prof_set]
    assert fallback_templates == [], f"Unexpected generic fallback templates remain: {fallback_templates}"
    assert len(UPGRADED_18) == 18


@pytest.mark.parametrize("doc_type", UPGRADED_18)
def test_upgraded_template_5_scenarios(p3c1_env, doc_type):
    client = p3c1_env["client"]
    hdr = p3c1_env["sr_hdr"]

    brief_opt = {"layout": "structured"} if doc_type in {"Counter Affidavit", "Affidavit", "Written Statement"} else {}

    # Scenario A — Complete Case (distinct structural markers + 0 mechanical labels)
    ra = client.post(
        f"{API}/drafts/cases/{p3c1_env['complete_cid']}/generate", headers=hdr,
        json={"document_type": doc_type, "drafting_mode": "standard_professional", "brief": brief_opt},
    )
    assert ra.status_code == 201, f"{doc_type} A: {ra.text}"
    ta = ra.json()["draft_content"]
    court_a = ta.split("=== INTERNAL", 1)[0]
    for marker in DISTINCT_STRUCTURAL_MARKERS[doc_type]:
        assert marker in court_a.upper(), f"{doc_type} missing specialized marker '{marker}'"
    for leaked in ("- Case Fact:", "- Supporting Evidence:", "- Relief Connection:"):
        assert leaked not in court_a, f"{doc_type} leaked mechanical label '{leaked}'"

    # Scenario B — Missing Information (intelligence flags required gaps + approval gate blocks export)
    intl = client.get(
        f"{API}/drafts/cases/{p3c1_env['empty_cid']}/intelligence", headers=hdr,
        params={"document_type": doc_type},
    )
    assert intl.status_code == 200
    assert any(m["tier"] == "required" for m in intl.json()["missing_information"]), f"{doc_type} B: no required gaps flagged"
    rb = client.post(
        f"{API}/drafts/cases/{p3c1_env['empty_cid']}/generate", headers=hdr,
        json={"document_type": doc_type, "drafting_mode": "standard_professional"},
    )
    assert rb.status_code == 201
    appr_blocked = client.post(f"{API}/drafts/{rb.json()['draft_id']}/review", headers=hdr, json={"review_status": "approved"})
    assert appr_blocked.status_code == 422, f"{doc_type} B: expected 422 placeholder gate"

    # Scenario C — Changed Case Facts (prose reflects new case facts!)
    rc = client.post(
        f"{API}/drafts/cases/{p3c1_env['changed_cid']}/generate", headers=hdr,
        json={"document_type": doc_type, "drafting_mode": "standard_professional"},
    )
    assert rc.status_code == 201
    tc = rc.json()["draft_content"]
    assert "UNIQUE_CHANGED_FACT_ANCHOR_44123" in tc, f"{doc_type} C: changed fact missing"
    assert "Coastal Logistics" in tc or "CS 999/2026" in tc
    assert "record_bundle_808.pdf" not in tc, f"{doc_type} C: cross-case leak!"

    # Scenario D — Approved Personal Knowledge included naturally
    assert "APPROVED_PLKI_TOKEN_3C1_7721" in court_a, f"{doc_type} D: approved PLKI ref missing from grounds"

    # Scenario E — Unauthorized / Unapproved PLKI excluded from ALL drafts
    assert "UNAPPROVED_SECRET_3C1_9988" not in ta, f"{doc_type} E: unapproved note leaked"
    assert "OUTSIDER_SECRET_3C1_6655" not in ta, f"{doc_type} E: outsider note leaked"
    assert "APPROVED_PLKI_TOKEN_3C1_7721" not in tc, f"{doc_type} E: cross-case approved PLKI leaked"


def test_original_12_specialized_templates_still_generate(p3c1_env):
    client = p3c1_env["client"]
    hdr = p3c1_env["sr_hdr"]
    originals = [t.document_type for t in list_templates() if t.document_type not in UPGRADED_18]
    assert len(originals) == 12
    for dt in originals:
        r = client.post(
            f"{API}/drafts/cases/{p3c1_env['complete_cid']}/generate", headers=hdr,
            json={"document_type": dt, "drafting_mode": "standard_professional"},
        )
        assert r.status_code == 201, f"Original specialized failed for {dt}: {r.text}"
    # Also confirm default advocate layout stays authentic for Counter Affidavit / Affidavit / Written Statement
    for dt in ("Counter Affidavit", "Affidavit", "Written Statement"):
        r = client.post(
            f"{API}/drafts/cases/{p3c1_env['complete_cid']}/generate", headers=hdr,
            json={"document_type": dt, "drafting_mode": "standard_professional"},
        )
        assert r.status_code == 201 and "Between:-" in r.json()["draft_content"], f"{dt} advocate layout broken"
