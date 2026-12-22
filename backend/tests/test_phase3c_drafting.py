"""Phase 3C — Advanced Professional Legal Drafting Intelligence Acceptance Suite.

Covers:
- Proceeding-specific structures (Bail vs Partition vs Custody vs Maintenance vs Writ vs Notice)
- Zero mechanical internal labels leaked into court prose
- Structured case dossier & 4-tier missing information detection
- Approved PLKI integration (included) vs unapproved / outsider / revoked (excluded)
- Fictional training authority guard & banner
- All 4 drafting modes (concise, standard_professional, detailed_advocate, comprehensive_review)
- All 10 intelligent drafting tools (incl. regenerate_section edit preservation & EN/TE/HI explain_draft)
- Honest engine_source labels (never claims external LLM when offline)
- 14-point transparent Draft Quality Review + disclaimer
- Encrypted backend autosave: create, restore, conflict 409, cross-user isolation, delete, ciphertext-at-rest
- Edit invalidates approval; DOCX/PDF export gates; separate internal review report DOCX
"""

from __future__ import annotations

import json
from io import BytesIO
from uuid import uuid4

import docx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.encryption import encrypt_text
from app.db.models import Case, Document, DraftAutosave, DraftVersion, User
from app.db.session import SessionLocal
from app.main import app
from app.services.draft_template_service import list_templates

API = "/api/v1"


@pytest.fixture(scope="module")
def p3c_env():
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
            users: dict[str, tuple[int, dict[str, str]]] = {}
            for key, role in (
                ("senior", "senior"),
                ("junior", "junior"),
                ("outsider", "advocate"),
            ):
                email = f"p3c_{key}_{uuid4().hex[:8]}@example.com"
                r = client.post(
                    f"{API}/auth/register",
                    json={"role": role, "name": f"P3C {key.title()}", "email": email, "password": "OnlyTest@8792"},
                )
                assert r.status_code == 201, r.text
                with SessionLocal() as db:
                    uid = db.scalar(select(User.user_id).filter_by(email=email))
                users[key] = (uid, {"Authorization": f"Bearer {r.json()['access_token']}"})
                client.cookies.clear()

            with SessionLocal() as db:
                bail_case = Case(
                    title="State vs Synthetic Rajesh Rao",
                    category="Criminal",
                    court_name="Sessions Court Hyderabad",
                    case_number="FIR 901/2026",
                    client_name="Rajesh Rao",
                    description="Regular bail application. Arrested on 10-03-2026 under Section 318 BNS. Ledger already seized under panchanama.",
                    owner_id=users["senior"][0],
                )
                partition_case = Case(
                    title="Meera vs Suresh Family Partition",
                    category="Civil",
                    court_name="Civil Judge Court Secunderabad",
                    case_number="OS 412/2026",
                    client_name="Meera Devi",
                    description="Ancestral Survey No. 88/2 extent 2.5 acres. Legal notice demanding partition refused on 15-02-2026.",
                    owner_id=users["senior"][0],
                )
                db.add_all([bail_case, partition_case])
                db.flush()

                bail_doc = Document(
                    case_id=bail_case.case_id,
                    owner_id=users["senior"][0],
                    file_name="panchanama_seizure_2026.pdf",
                    type="Evidence",
                    file_path="synthetic://panchanama",
                    extracted_text=encrypt_text(
                        "On 10-03-2026 the police arrested Rajesh Rao and seized the original accounting ledger and laptop under panchanama. "
                        "The complainant alleged Rs. 4,50,000 commercial shortfall. Accused denied dishonest intention."
                    ),
                )
                part_doc = Document(
                    case_id=partition_case.case_id,
                    owner_id=users["senior"][0],
                    file_name="title_deed_survey_88.pdf",
                    type="Property Deed",
                    file_path="synthetic://deed",
                    extracted_text=encrypt_text(
                        "Registered Sale Deed No. 1122/1998 establishes joint ancestral holding of Survey No. 88/2 measuring 2.5 acres. "
                        "Defendant Suresh refused demand notice dated 15-02-2026 and claimed oral relinquishment."
                    ),
                )
                db.add_all([bail_doc, part_doc])
                db.commit()
                bail_id = bail_case.case_id
                part_id = partition_case.case_id

            # Senior creates: (1) fictional approved PLKI ref, (2) unapproved private note
            fictional = client.post(
                f"{API}/knowledge",
                headers=users["senior"][1],
                data={
                    "metadata": json.dumps({
                        "title": "FICTIONAL TRAINING JUDGMENT — Liberty Test (2026) Synth 101",
                        "category": "Judgment",
                        "standing": "Reviewed",
                    }),
                    "note": "FICTIONAL TRAINING DOCUMENT — NOT A REAL COURT AUTHORITY. Where documentary records are already seized, prolonged pre-trial custody requires specific justification.",
                },
            )
            assert fictional.status_code == 200, fictional.text
            fictional_ref_id = fictional.json()["id"]
            fictional_rev = fictional.json()["revision"]

            unapproved = client.post(
                f"{API}/knowledge",
                headers=users["senior"][1],
                data={
                    "metadata": json.dumps({"title": "Unapproved Private Strategy Scratchpad", "category": "Note"}),
                    "note": "SECRET_UNAPPROVED_TOKEN_9944 should never appear unless explicitly approved.",
                },
            )
            assert unapproved.status_code == 200, unapproved.text
            unapproved_ref_id = unapproved.json()["id"]

            outsider_note = client.post(
                f"{API}/knowledge",
                headers=users["outsider"][1],
                data={
                    "metadata": json.dumps({"title": "Outsider Confidential Note", "category": "Note"}),
                    "note": "OUTSIDER_SECRET_TOKEN_7788 must never leak to another advocate.",
                },
            )
            assert outsider_note.status_code == 200, outsider_note.text
            outsider_ref_id = outsider_note.json()["id"]

            # Approve fictional ref on bail_case
            app_r = client.post(
                f"{API}/knowledge/cases/{bail_id}/approvals",
                headers=users["senior"][1],
                json={"ref_id": fictional_ref_id, "revision": fictional_rev, "purpose": "drafting"},
            )
            assert app_r.status_code == 200, app_r.text
            approval_id = app_r.json()["approval_id"]

            yield {
                "client": client,
                "users": users,
                "bail_id": bail_id,
                "part_id": part_id,
                "fictional_ref_id": fictional_ref_id,
                "approval_id": approval_id,
                "unapproved_ref_id": unapproved_ref_id,
                "outsider_ref_id": outsider_ref_id,
            }


def test_proceeding_specific_structures_and_zero_mechanical_labels(p3c_env):
    client = p3c_env["client"]
    hdr = p3c_env["users"]["senior"][1]

    bail = client.post(
        f"{API}/drafts/cases/{p3c_env['bail_id']}/generate",
        headers=hdr,
        json={"document_type": "Regular Bail Petition", "drafting_mode": "standard_professional"},
    )
    assert bail.status_code == 201, bail.text
    bail_data = bail.json()
    bail_text = bail_data["draft_content"]

    part = client.post(
        f"{API}/drafts/cases/{p3c_env['part_id']}/generate",
        headers=hdr,
        json={"document_type": "Property Partition Suit", "drafting_mode": "standard_professional"},
    )
    assert part.status_code == 201, part.text
    part_text = part.json()["draft_content"]

    # Proceeding-specific banners & structures
    assert "REGULAR BAIL" in bail_text.upper()
    assert "PARTITION" in part_text.upper()
    assert "PRELIMINARY DECREE" in part_text.upper()
    assert "FIR 901/2026" in bail_text
    assert "Survey No. 88/2" in part_text or "88/2" in part_text
    assert "panchanama_seizure_2026.pdf" in bail_text
    assert "title_deed_survey_88.pdf" in part_text

    # No mechanical labels leaked into court-facing body (before any internal trace appendix)
    bail_court_body = bail_text.split("=== INTERNAL", 1)[0]
    part_court_body = part_text.split("=== INTERNAL", 1)[0]
    for leaked in ("- Case Fact:", "- Supporting Evidence:", "- Relief Connection:", "- Approved Authority ["):
        assert leaked not in bail_court_body, f"Mechanical label leaked into court prose: {leaked}"
        assert leaked not in part_court_body, f"Mechanical label leaked into court prose: {leaked}"
    # Also ensure plain labels stay OUT of Grounds & Submissions prose
    for lbl in ("Case Fact:", "Supporting Evidence:", "Relief Connection:"):
        assert lbl not in bail_court_body, f"Internal label leaked into court prose: {lbl}"

    # Fictional authority guard present in bail draft (which has fictional PLKI ref approved)
    assert "FICTIONAL TRAINING REFERENCE" in bail_text.upper()
    # Unapproved & outsider secrets MUST NOT appear
    assert "SECRET_UNAPPROVED_TOKEN_9944" not in bail_text
    assert "OUTSIDER_SECRET_TOKEN_7788" not in bail_text

    # Save bail draft id for downstream checks
    p3c_env["bail_draft_id"] = bail_data["draft_id"]
    p3c_env["part_draft_id"] = part.json()["draft_id"]


def test_all_four_drafting_modes_and_30_templates(p3c_env):
    templates = list_templates()
    assert len(templates) >= 30

    client = p3c_env["client"]
    hdr = p3c_env["users"]["senior"][1]
    lengths = {}
    for mode in ("concise", "standard_professional", "detailed_advocate", "comprehensive_review"):
        r = client.post(
            f"{API}/drafts/cases/{p3c_env['bail_id']}/generate",
            headers=hdr,
            json={"document_type": "Regular Bail Petition", "drafting_mode": mode},
        )
        assert r.status_code == 201, f"{mode}: {r.text}"
        txt = r.json()["draft_content"]
        lengths[mode] = len(txt)
        if mode == "comprehensive_review":
            assert "INTERNAL ADVOCATE REVIEW NOTES" in txt
        else:
            assert "INTERNAL ADVOCATE REVIEW NOTES" not in txt
    assert lengths["concise"] <= lengths["comprehensive_review"]


def test_case_intelligence_and_4_tier_missing_info(p3c_env):
    client = p3c_env["client"]
    hdr = p3c_env["users"]["senior"][1]
    r = client.get(
        f"{API}/drafts/cases/{p3c_env['bail_id']}/intelligence",
        headers=hdr,
        params={"document_type": "Regular Bail Petition"},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["engine_source"] == "local_rule_based_extraction"
    assert data["fictional_sources_present"] is True
    assert "established_from_documents" in data["facts"]
    assert "allegations" in data["facts"]
    tiers = {m["tier"] for m in data["missing_information"]}
    assert "legal_verification" in tiers


def test_all_ten_drafting_tools_honest_engine_and_languages(p3c_env):
    client = p3c_env["client"]
    hdr = p3c_env["users"]["senior"][1]
    did = p3c_env["bail_draft_id"]

    tools = [
        "strengthen_argument",
        "expand_paragraph",
        "find_weaknesses",
        "improve_legal_language",
        "check_missing_grounds",
        "generate_counterarguments",
        "validate_citations",
        "explain_draft",
        "regenerate_section",
        "compare_drafts",
    ]
    for tool in tools:
        payload = {
            "tool": tool,
            "selected_text": "The accused can't be kept in custody because of seized records.",
            "target_section": "GROUNDS",
            "instructions": "Highlight seizure panchanama",
            "language": "English",
            "compare_text": "Baseline text\nLine 2",
        }
        r = client.post(f"{API}/drafts/{did}/tools", headers=hdr, json=payload)
        assert r.status_code == 200, f"{tool}: {r.text}"
        out = r.json()
        assert out["tool"] == tool
        assert out["suggested_text"].strip()
        assert out["engine_source"] in {"local_rule_based", "retrieval_extraction", "template_processing"}
        assert "openrouter" not in out["engine_source"].lower()
        if tool == "improve_legal_language":
            assert "cannot" in out["suggested_text"].lower()
        if tool == "generate_counterarguments":
            assert "HYPOTHETICAL" in out["suggested_text"].upper()

    # Multilingual explain_draft (Telugu & Hindi)
    for lang, marker in (("Telugu", "సరళమైన వివరణ"), ("Hindi", "सरल व्याख्या")):
        r = client.post(
            f"{API}/drafts/{did}/tools",
            headers=hdr,
            json={"tool": "explain_draft", "selected_text": "Bail prayer text.", "language": lang},
        )
        assert r.status_code == 200, r.text
        assert marker in r.json()["suggested_text"]


def test_14_point_quality_review_and_internal_report_export(p3c_env):
    client = p3c_env["client"]
    hdr = p3c_env["users"]["senior"][1]
    did = p3c_env["bail_draft_id"]

    q = client.get(f"{API}/drafts/{did}/quality", headers=hdr)
    assert q.status_code == 200, q.text
    qdata = q.json()
    assert qdata["total_checks"] == 14
    assert len(qdata["checks"]) == 14
    assert "not a win probability" in qdata["disclaimer"].lower()
    # Fictional authority guard check must fail when fictional source is attached
    fict_chk = next(c for c in qdata["checks"] if c["id"] == "fictional_authority_guard")
    assert fict_chk["passed"] is False

    rep = client.get(f"{API}/drafts/{did}/export-report", headers=hdr)
    assert rep.status_code == 200, rep.text
    assert "openxmlformats" in rep.headers["content-type"]
    d = docx.Document(BytesIO(rep.content))
    full_txt = "\n".join(p.text for p in d.paragraphs)
    assert "INTERNAL LAWYER SOURCE & QUALITY REVIEW REPORT" in full_txt
    assert "DO NOT FILE IN COURT" in full_txt


def test_encrypted_backend_autosave_isolation_conflict_and_versions(p3c_env):
    client = p3c_env["client"]
    sr_hdr = p3c_env["users"]["senior"][1]
    out_hdr = p3c_env["users"]["outsider"][1]
    did = p3c_env["part_draft_id"]
    secret_marker = "CONFIDENTIAL_WORKING_EDIT_88219"

    # Initial autosave returns null (200)
    g0 = client.get(f"{API}/drafts/{did}/autosave", headers=sr_hdr)
    assert g0.status_code == 200
    assert g0.json() is None

    # Save encrypted autosave
    p1 = client.put(
        f"{API}/drafts/{did}/autosave",
        headers=sr_hdr,
        json={"draft_content": f"Working text {secret_marker}", "base_version_number": 1, "expected_revision_seq": 0},
    )
    assert p1.status_code == 200, p1.text
    assert p1.json()["revision_seq"] == 1

    # Verify ciphertext at rest in database (NO plaintext secret stored!)
    with SessionLocal() as db:
        row = db.scalar(select(DraftAutosave).where(DraftAutosave.draft_id == did))
        assert row is not None
        assert secret_marker not in row.encrypted_content
        # Immutable draft_versions count still 1
        v_count = len(list(db.scalars(select(DraftVersion).where(DraftVersion.draft_id == did)).all()))
        assert v_count == 1

    # Restore autosave returns decrypted text
    g1 = client.get(f"{API}/drafts/{did}/autosave", headers=sr_hdr)
    assert g1.status_code == 200
    assert secret_marker in g1.json()["draft_content"]

    # Optimistic conflict (stale expected_revision_seq=0) returns 409
    conflict = client.put(
        f"{API}/drafts/{did}/autosave",
        headers=sr_hdr,
        json={"draft_content": "Stale overwrite attempt", "base_version_number": 1, "expected_revision_seq": 0},
    )
    assert conflict.status_code == 409

    # Cross-user outsider cannot read or overwrite autosave
    assert client.get(f"{API}/drafts/{did}/autosave", headers=out_hdr).status_code in (403, 404)
    assert (
        client.put(
            f"{API}/drafts/{did}/autosave",
            headers=out_hdr,
            json={"draft_content": "Unauthorized", "base_version_number": 1},
        ).status_code
        in (403, 404)
    )

    # Delete autosave cleans up
    d1 = client.delete(f"{API}/drafts/{did}/autosave", headers=sr_hdr)
    assert d1.status_code == 200
    assert d1.json()["deleted"] is True


def test_revoked_plki_ref_excluded_and_edit_invalidates_approval(p3c_env):
    client = p3c_env["client"]
    hdr = p3c_env["users"]["senior"][1]

    # Revoke fictional ref from bail case
    rv = client.delete(
        f"{API}/knowledge/cases/{p3c_env['bail_id']}/approvals/{p3c_env['approval_id']}",
        headers=hdr,
    )
    assert rv.status_code in (200, 204), rv.text

    # Regenerate: revoked ref must NOT appear!
    r2 = client.post(
        f"{API}/drafts/cases/{p3c_env['bail_id']}/generate",
        headers=hdr,
        json={"document_type": "Regular Bail Petition", "drafting_mode": "concise"},
    )
    assert r2.status_code == 201, r2.text
    assert "Liberty Test (2026) Synth 101" not in r2.json()["draft_content"]

    # Clean draft with no placeholders can be approved, and manual edit invalidates approval
    clean_did = r2.json()["draft_id"]
    clean_text = r2.json()["draft_content"].replace("[VERIFY PLACE]", "Hyderabad").replace("[VERIFY DATE]", "15-03-2026").replace("[VERIFY ADVOCATE NAME, ENROLLMENT NO. & SIGNATURE]", "Adv. Synthetic, TS/100/2020").replace("[VERIFY STATUTORY PROVISIONS BEFORE FILING]", "Section 480 BNSS").replace("[VERIFY APPLICABLE STATUTORY PROVISIONS BEFORE FILING]", "Section 480 BNSS")
    import re
    clean_text = re.sub(r"\[[^\]]+\]", "Verified Entry", clean_text)
    ed = client.patch(
        f"{API}/drafts/{clean_did}",
        headers=hdr,
        json={"draft_content": clean_text, "change_summary": "Resolved placeholders"},
    )
    assert ed.status_code == 200, ed.text
    ap = client.post(f"{API}/drafts/{clean_did}/review", headers=hdr, json={"review_status": "approved"})
    assert ap.status_code == 200, ap.text
    assert ap.json()["review_status"] == "approved"

    # Subsequent edit MUST invalidate approval
    ed2 = client.patch(
        f"{API}/drafts/{clean_did}",
        headers=hdr,
        json={"draft_content": clean_text + "\nPost-approval edit.", "change_summary": "Edited"},
    )
    assert ed2.status_code == 200, ed2.text
    assert ed2.json()["review_status"] != "approved"
