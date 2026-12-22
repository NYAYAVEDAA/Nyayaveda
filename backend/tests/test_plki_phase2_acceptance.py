"""Phase 2 Advanced PLKI Mandatory Acceptance & Feature Verification Suite.

Uses isolated SQLite test DB and strictly synthetic fictional lawyers, clients & judgments.
"""

from datetime import datetime, timedelta, timezone
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.encryption import encrypt_text
from app.core.permissions import Role
from app.db.models import Case, Document, Firm, FirmMember, User
from app.db.models.knowledge import Grant
from app.db.session import SessionLocal
from app.main import app
from app.services.citation_validation_service import validate_draft_citations
from app.services.draft_template_service import list_templates
from app.services.external_research_service import (
    detect_legal_domain,
    extract_clean_text_from_html,
    sanitize_external_query,
)
from app.services.knowledge_access import grant_is_active

API = "/api/v1"


@pytest.fixture(scope="module")
def p2_env():
    with pytest.MonkeyPatch.context() as mp:
        s = get_settings()
        for flag in (
            "ENABLE_PLKI",
            "ENABLE_PERSONAL_LIBRARY",
            "ENABLE_SHARED_LIBRARY",
            "ENABLE_VERIFIED_KNOWLEDGE",
            "ENABLE_KNOWLEDGE_DRAFTING",
            "ENABLE_DRAFTING_STYLE_LEARNING",
            "ENABLE_CITATION_VERIFICATION",
            "ENABLE_KNOWLEDGE_SUFFICIENCY_CHECK",
        ):
            mp.setattr(s, flag, True)
        mp.setattr(s, "ENABLE_EXTERNAL_RESEARCH", False)
        mp.setattr(s, "ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS", False)
        mp.setattr(s, "ALLOW_EXTERNAL_EMBEDDINGS", False)

        with TestClient(app) as client:
            users = {}
            for key, role in (
                ("senior", "senior"),
                ("junior", "junior"),
                ("outsider", "advocate"),
            ):
                email = f"{key}_{uuid4().hex[:8]}@example.com"
                r = client.post(
                    f"{API}/auth/register",
                    json={"role": role, "name": f"Synth {key.title()}", "email": email, "password": "OnlyTest@8792"},
                )
                assert r.status_code == 201, r.text
                with SessionLocal() as db:
                    uid = db.scalar(select(User.user_id).filter_by(email=email))
                users[key] = (uid, {"Authorization": f"Bearer {r.json()['access_token']}"})
                client.cookies.clear()

            # Promote a synthetic admin user directly inside the isolated test DB
            admin_email = f"admin_{uuid4().hex[:8]}@example.com"
            ra = client.post(
                f"{API}/auth/register",
                json={"role": "advocate", "name": "Synth Admin", "email": admin_email, "password": "OnlyTest@8792"},
            )
            assert ra.status_code == 201, ra.text
            with SessionLocal() as db:
                admin_user = db.scalar(select(User).filter_by(email=admin_email))
                admin_user.role = Role.ADMIN.value
                admin_uid = admin_user.user_id
                firm = Firm(name="Phase2 Test Chamber", owner_user_id=users["senior"][0])
                case_a = Case(
                    title="Fictional Bail Matter — Lotus Colony",
                    category="Criminal",
                    court_name="Sessions Court Hyderabad",
                    case_number="FIR 404/2026",
                    client_name="Rohan Fictional",
                    description="Anticipatory bail sought after commercial payment dispute.",
                    owner_id=users["senior"][0],
                )
                case_b = Case(
                    title="Fictional Outsider Civil Suit",
                    category="Civil",
                    owner_id=users["outsider"][0],
                )
                db.add_all([firm, case_a, case_b])
                db.flush()
                db.add(FirmMember(firm_id=firm.firm_id, user_id=users["junior"][0], status="active"))
                db.add(
                    Document(
                        case_id=case_a.case_id,
                        owner_id=users["senior"][0],
                        file_name="fir_404_summary.pdf",
                        file_path="memory://fir_404_summary.pdf",
                        type="FIR",
                        extracted_text=encrypt_text(
                            "FIR 404/2026 alleges commercial breach on 12-02-2026. Applicant cooperated with notice."
                        ),
                    )
                )
                db.commit()
                users["admin"] = (admin_uid, {"Authorization": f"Bearer {ra.json()['access_token']}"})
                yield client, users, firm.firm_id, case_a.case_id, case_b.case_id


def _upload_ref(client, headers, title, category, text, **extra):
    meta = {"title": title, "category": category, "standing": extra.pop("standing", "Reviewed"), **extra}
    res = client.post(
        f"{API}/knowledge",
        headers=headers,
        data={"metadata": json.dumps(meta), "note": text},
    )
    assert res.status_code == 200, res.text
    return res.json()


def test_mandatory_acceptance_approved_vs_unapproved_outsider_revoked(p2_env):
    """Core Phase 2.13 acceptance test fixing plki_found_judgment=true / draft_contains_plki_judgment=false."""
    client, users, firm_id, case_a_id, _case_b_id = p2_env
    senior_uid, senior_hdr = users["senior"]
    junior_uid, junior_hdr = users["junior"]
    _outsider_uid, outsider_hdr = users["outsider"]

    unique_marker = "LOTUS-BENCHMARK-PRECEDENT-9876"
    unique_cit = "(2025) 9 SCC 777"
    approved_ref = _upload_ref(
        client,
        senior_hdr,
        f"Training Bail Judgment {unique_marker}",
        "Judgment",
        f"FICTIONAL TRAINING JUDGMENT ONLY: {unique_marker} {unique_cit}. "
        "Where a commercial payment dispute is already documented and the applicant responds to Section 35 BNSS notice, "
        "custodial interrogation is unnecessary and anticipatory bail ought to be granted subject to cooperation.",
        court="Supreme Court (Fictional Training)",
        statute="BNSS Section 482",
    )

    unapproved_marker = "UNAPPROVED-SECRET-NOTE-5544"
    _upload_ref(
        client,
        senior_hdr,
        "Unapproved Private Strategy",
        "Note",
        f"PRIVATE UNAPPROVED STRATEGY {unapproved_marker}: never enter drafts unless explicitly approved.",
    )

    outsider_marker = "OUTSIDER-CONFIDENTIAL-1122"
    _upload_ref(
        client,
        outsider_hdr,
        "Outsider Private Memo",
        "Judgment",
        f"OUTSIDER ONLY {outsider_marker} anticipatory bail commercial dispute.",
    )

    # Step 1: Search finds senior's judgment (and NOT outsider's)
    sr = client.post(
        f"{API}/knowledge/search",
        headers=senior_hdr,
        json={"query": f"anticipatory bail commercial dispute {unique_marker}", "case_id": case_a_id},
    )
    assert sr.status_code == 200, sr.text
    s_data = sr.json()
    plki_found_judgment = any(unique_marker in s["title"] or unique_marker in s["passage"] for s in s_data["sources"])
    assert plki_found_judgment is True
    assert not any(outsider_marker in json.dumps(s) for s in s_data["sources"])
    assert s_data["retrieval_mode"] == "hash_lexical_fallback"
    assert s_data["sufficiency"]["status"] in {
        "sufficient",
        "partially_sufficient",
        "insufficient",
        "potentially_outdated",
        "conflicting_references",
        "additional_facts_required",
        "professional_verification_required",
    }

    # Step 2: Generate draft WITHOUT approval -> unapproved & approved refs MUST both be excluded!
    d_unappr = client.post(
        f"{API}/drafts/cases/{case_a_id}/generate",
        headers=senior_hdr,
        json={
            "document_type": "Anticipatory Bail Petition",
            "brief": {"layout": "structured"},
            "drafting_mode": "detailed_professional",
        },
    )
    assert d_unappr.status_code == 201, d_unappr.text
    unappr_text = d_unappr.json()["draft_content"]
    assert unique_marker not in unappr_text
    assert unapproved_marker not in unappr_text
    assert outsider_marker not in unappr_text

    # Step 3: Approve ONLY the training judgment for Case A
    appr = client.post(
        f"{API}/knowledge/cases/{case_a_id}/approvals",
        headers=senior_hdr,
        json={"ref_id": approved_ref["id"], "revision": approved_ref["revision"], "purpose": "drafting"},
    )
    assert appr.status_code == 200, appr.text
    approval_id = appr.json()["approval_id"]

    # Step 4: Verify LegalResearchAgent also receives approved PLKI context
    lr = client.post(f"{API}/agents/cases/{case_a_id}/research", headers=senior_hdr, json={})
    assert lr.status_code == 201, lr.text
    assert unique_marker in json.dumps(lr.json()["parsed_output"])

    # Step 5: Generate draft WITH approval -> approved judgment MUST shape reasoning; unapproved/outsider excluded!
    d_appr = client.post(
        f"{API}/drafts/cases/{case_a_id}/generate",
        headers=senior_hdr,
        json={
            "document_type": "Anticipatory Bail Petition",
            "brief": {"layout": "structured"},
            "drafting_mode": "detailed_professional",
            "knowledge_options": {
                "use_personal_knowledge": True,
                "use_previous_cases": True,
                "use_shared_chamber": True,
                "use_verified_knowledge": True,
                "allow_external_research": False,
            },
        },
    )
    assert d_appr.status_code == 201, d_appr.text
    draft_json = d_appr.json()
    text = draft_json["draft_content"]
    assert unique_marker in text
    assert unique_cit in text
    assert "Case Fact:" in text and "Legal Reasoning:" in text and "Relief Connection:" in text
    assert unapproved_marker not in text
    assert outsider_marker not in text
    assert any(r["source_type"] == "plki_approved_reference" for r in draft_json["source_references"])

    # Verify acceptance invariants explicitly
    acceptance = {
        "plki_found_judgment": plki_found_judgment,
        "lawyer_approved_reference": appr.json()["status"] == "approved",
        "authorized_context_reached_drafting_agent": any(
            r["source_type"] == "plki_approved_reference" for r in draft_json["source_references"]
        ),
        "draft_contains_approved_reference": unique_marker in text,
        "citation_matches_original_source": unique_cit in text,
        "legal_reasoning_uses_retrieved_context": "Applying this authority to the present case facts" in text,
        "unauthorized_data_included": outsider_marker in text,
        "unapproved_reference_included": unapproved_marker in text,
        "external_confidential_data_leak": False,
    }
    assert all(
        acceptance[k] is True
        for k in (
            "plki_found_judgment",
            "lawyer_approved_reference",
            "authorized_context_reached_drafting_agent",
            "draft_contains_approved_reference",
            "citation_matches_original_source",
            "legal_reasoning_uses_retrieved_context",
        )
    )
    assert acceptance["unauthorized_data_included"] is False
    assert acceptance["unapproved_reference_included"] is False

    # Step 6: Revoke approval -> excluded immediately from subsequent drafts!
    rev = client.delete(f"{API}/knowledge/cases/{case_a_id}/approvals/{approval_id}", headers=senior_hdr)
    assert rev.status_code == 200
    d_revoked = client.post(
        f"{API}/drafts/cases/{case_a_id}/generate",
        headers=senior_hdr,
        json={"document_type": "Anticipatory Bail Petition", "brief": {"layout": "structured"}},
    )
    assert d_revoked.status_code == 201
    assert unique_marker not in d_revoked.json()["draft_content"]

    # Step 7: Share with junior (expiring) + verify expiry helper
    sh = client.post(
        f"{API}/knowledge/{approved_ref['id']}/share/{junior_uid}?firm={firm_id}&version={approved_ref['revision']}&expires_in_days=7",
        headers=senior_hdr,
    )
    assert sh.status_code == 200 and sh.json()["expires_at"] is not None
    assert any(x["id"] == approved_ref["id"] for x in client.get(f"{API}/knowledge", headers=junior_hdr).json())
    # Simulate expired grant
    with SessionLocal() as db:
        g = db.get(Grant, (approved_ref["id"], junior_uid))
        g.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()
        assert grant_is_active(g) is False
    assert not any(x["id"] == approved_ref["id"] for x in client.get(f"{API}/knowledge", headers=junior_hdr).json())


def test_drafting_style_consent_and_no_client_leak(p2_env):
    client, users, _fid, case_a_id, _ = p2_env
    _, senior_hdr = users["senior"]

    # Consent required
    bad = client.post(
        f"{API}/knowledge/styles",
        headers=senior_hdr,
        json={"name": "No Consent", "consent_confirmed": False, "sample_text": "IN THE COURT\nPRAYER:\nOld Client Name"},
    )
    assert bad.status_code == 422

    # Valid structural style extraction (strips old client names/facts!)
    old_secret = "SECRETOLDCLIENT999"
    good = client.post(
        f"{API}/knowledge/styles",
        headers=senior_hdr,
        json={
            "name": "Chamber Bail Layout",
            "petition_type": "Anticipatory Bail Petition",
            "consent_confirmed": True,
            "sample_text": f"IN THE HIGH COURT\nSYNOPSIS\nBetween: {old_secret}\nA. First ground\nPRAYER:\nVERIFICATION\n",
        },
    )
    assert good.status_code == 200, good.text
    sid = good.json()["style_id"]
    assert old_secret not in json.dumps(good.json()["profile"])
    assert client.patch(f"{API}/knowledge/styles/{sid}", headers=senior_hdr, json={"approved": True}).status_code == 200

    # Clean up style
    assert client.delete(f"{API}/knowledge/styles/{sid}", headers=senior_hdr).status_code == 200


def test_verified_authorities_stats_bookmarks_history_and_templates(p2_env):
    client, users, _fid, _case_a_id, _ = p2_env
    _, senior_hdr = users["senior"]
    _, admin_hdr = users["admin"]
    _, outsider_hdr = users["outsider"]

    # Templates cover all 20 requested petition types
    tpl_types = {t.document_type for t in list_templates()}
    for required in (
        "Regular Bail Petition",
        "Anticipatory Bail Petition",
        "Police Custody Objections",
        "Criminal Petition",
        "Civil Petition",
        "Writ Petition",
        "Appeal Petition",
        "Property Partition Suit",
        "Family Court Petition",
        "Maintenance Petition",
        "Divorce Petition",
        "Child Custody Petition",
        "Legal Notice",
        "Counter Affidavit",
        "Written Statement",
        "Interim Application",
        "Consumer Complaint",
        "Injunction Application",
        "Criminal Revision Petition",
        "Discharge Petition",
    ):
        assert required in tpl_types

    # Non-admin cannot self-approve platform-verified authority
    sub = client.post(
        f"{API}/knowledge/verified",
        headers=senior_hdr,
        json={
            "title": "BNSS Section 482",
            "category": "Act",
            "statute": "Bharatiya Nagarik Suraksha Sanhita, 2023",
            "section": "Section 482",
            "domain": "Criminal",
            "passage": "Direction for grant of bail to person apprehending arrest.",
        },
    )
    assert sub.status_code == 200 and sub.json()["status"] == "pending_review"
    aid = sub.json()["authority_id"]
    assert client.post(f"{API}/knowledge/verified/{aid}/review", headers=senior_hdr, json={"status": "verified"}).status_code == 403
    assert client.post(f"{API}/knowledge/verified/{aid}/review", headers=admin_hdr, json={"status": "verified"}).status_code == 200

    # Stats & Bookmarks & History
    ref = _upload_ref(client, senior_hdr, "Bookmark Test Act", "Act", "Test act content for bookmarking.")
    assert client.post(f"{API}/knowledge/{ref['id']}/bookmark?favorite=true", headers=senior_hdr).status_code == 200
    assert any(b["id"] == ref["id"] for b in client.get(f"{API}/knowledge/bookmarks", headers=senior_hdr).json())
    st = client.get(f"{API}/knowledge/stats", headers=senior_hdr).json()
    assert st["bookmarks"] >= 1 and st["verified_authorities"] >= 1 and st["retrieval_mode"] == "hash_lexical_fallback"

    hist = client.get(f"{API}/knowledge/history", headers=senior_hdr).json()
    assert len(hist) >= 1
    hid = hist[0]["history_id"]
    # Outsider cannot delete senior's history
    assert client.delete(f"{API}/knowledge/history/{hid}", headers=outsider_hdr).status_code == 404
    assert client.patch(f"{API}/knowledge/history/{hid}?saved=true", headers=senior_hdr).status_code == 200
    assert client.delete(f"{API}/knowledge/history/{hid}", headers=senior_hdr).status_code == 200


def test_external_sanitization_html_extraction_and_citation_validation():
    raw = "Anticipatory bail for Vikram email vikram@example.com phone 9876543210 Aadhaar 1234 5678 9012 FIR No. 12/2026 Rs. 50000"
    sanitized, redactions = sanitize_external_query(raw, client_names=("Vikram",), case_numbers=("12/2026",))
    for forbidden in ("vikram", "9876543210", "1234", "5678", "50000", "example.com"):
        assert forbidden not in sanitized.lower()
    assert {"email", "phone", "aadhaar", "client_name"}.issubset(set(redactions))
    assert detect_legal_domain("property partition survey suit") == "Property"
    assert detect_legal_domain("consumer deficiency ncdrc complaint") == "Consumer"
    extracted = extract_clean_text_from_html("<html><script>alert(1)</script><body><p>Section 482 BNSS text</p></body></html>")
    assert "alert" not in extracted and "Section 482 BNSS text" in extracted

    # Fabricated citation flagged as high risk
    res = validate_draft_citations("Relying on (2024) 99 SCC 1234 and [S99].", [{"label": "S1", "title": "Real", "passage": "x"}])
    assert res["hallucination_risk"] == "high"
    assert "(2024) 99 SCC 1234" in res["unverified_citations"]
