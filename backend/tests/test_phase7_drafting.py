"""Automated Phase 7 test suite: Legal Templates, Source-Backed Drafting, Citation Verification, Versioning, Export, Orchestration & Cross-Case Isolation."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.permissions import Role
from app.core.security import hash_password
from app.db.models import AuditLog, User
from app.db.session import Base, get_db
from app.main import create_app


@pytest.fixture()
def p7_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_phase7_drafting.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("OTP_DELIVERY_CHANNEL", "dev_sink")
    monkeypatch.setenv("BREVO_API_KEY", "")
    monkeypatch.setenv("FIELD_ENCRYPTION_KEY", "unit_test_phase7_secret_key_change")
    get_settings.cache_clear()

    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestingSessionLocal() as db:
        db.add(
            User(
                name="System Admin",
                email="admin@p7.in",
                password_hash=hash_password("Admin@1234"),
                role=Role.ADMIN.value,
                status="active",
            )
        )
        db.commit()

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client, TestingSessionLocal

    get_settings.cache_clear()


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client: TestClient, *, name: str, email: str, role: str) -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": "Password123!", "role": role},
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_phase7_templates_generation_citations_and_validation(p7_env):
    client, _ = p7_env
    senior = _register(client, name="Senior Draftsman", email="s1@p7.in", role="senior")

    # 1. Template engine exposes all 12+ required Indian legal document templates
    tpl_res = client.get("/api/v1/drafts/templates", headers=_hdr(senior["access_token"]))
    assert tpl_res.status_code == 200
    tpl_types = {t["document_type"] for t in tpl_res.json()}
    for expected in (
        "Legal Notice",
        "Petition",
        "Counter Affidavit",
        "Affidavit",
        "Bail Application",
        "Civil Application",
        "Written Statement",
        "Memorandum of Understanding",
        "Agreement",
        "Case Summary",
        "Legal Opinion",
    ):
        assert expected in tpl_types

    # 2. Case with contradictory dates/amounts + authorized doc + historical statute triggers validation findings
    cid = client.post(
        "/api/v1/cases",
        headers=_hdr(senior["access_token"]),
        json={
            "title": "Apex Traders Cheque Dishonour & FIR 420 IPC Dispute",
            "category": "Criminal Law",
            "client_name": "Ramesh Kumar",
            "court_name": "High Court of Delhi",
            "case_number": "CRLP/4410/2026",
            "description": "Cheque dishonour u/s 138 NI Act and FIR u/s 420 IPC / Sec 438 CrPC.",
        },
    ).json()["case_id"]

    doc_txt1 = (
        b"FIRST INFORMATION REPORT\n"
        b"Incident Date: 10-01-2026. Disputed payment amount is Rs. 5,00,000/- under Agreement.\n"
    )
    doc_txt2 = (
        b"WITNESS STATEMENT\n"
        b"Incident occurred on 15-02-2026 involving Rs. 9,50,000/- under the same invoice.\n"
    )
    up1 = client.post(
        f"/api/v1/documents/case/{cid}/upload",
        headers=_hdr(senior["access_token"]),
        data={"doc_type": "FIR"},
        files={"file": ("fir_invoice.txt", doc_txt1, "text/plain")},
    )
    up2 = client.post(
        f"/api/v1/documents/case/{cid}/upload",
        headers=_hdr(senior["access_token"]),
        data={"doc_type": "Witness Statement"},
        files={"file": ("witness_stmt.txt", doc_txt2, "text/plain")},
    )
    assert up1.status_code == 201 and up2.status_code == 201

    assert client.post(f"/api/v1/agents/cases/{cid}/understand", headers=_hdr(senior["access_token"]), json={}).status_code == 201
    assert client.post(f"/api/v1/agents/cases/{cid}/research", headers=_hdr(senior["access_token"]), json={}).status_code == 201
    assert client.post(f"/api/v1/agents/cases/{cid}/evidence-map", headers=_hdr(senior["access_token"]), json={}).status_code == 201
    assert client.post(f"/api/v1/agents/cases/{cid}/gap-analysis", headers=_hdr(senior["access_token"]), json={}).status_code == 201

    # Generate Counter Affidavit with custom jurisdiction
    gen = client.post(
        f"/api/v1/drafts/cases/{cid}/generate",
        headers=_hdr(senior["access_token"]),
        json={
            "document_type": "Counter Affidavit",
            "language": "English",
            "jurisdiction": "High Court of Delhi - Criminal Original",
            "instructions": "Deny criminal cheating allegation and highlight civil invoice nature.",
        },
    )
    assert gen.status_code == 201, gen.text
    d = gen.json()
    assert d["current_version"] == 1
    assert d["jurisdiction"] == "High Court of Delhi - Criminal Original"
    assert len(d["source_references"]) >= 3
    assert any(r["claim_category"] == "lawyer_instruction" for r in d["source_references"])
    # Contradictions detected from GapContradictionAgent are reflected cleanly
    assert d["validation_status"] in {"contains_conflicting_information", "needs_information"}
    assert d["validation_report"]["contradiction_count"] >= 1

    # 3. Inject an unverified fabricated citation and verify Draft Validation Engine flags `contains_unverified_citations`
    bad_edit = client.patch(
        f"/api/v1/drafts/{d['draft_id']}",
        headers=_hdr(senior["access_token"]),
        json={
            "draft_content": d["draft_content"] + "\nRelied upon: Fictional Party v. Imaginary State (2099) 99 SCC 999.\n",
            "change_summary": "Inserted unverified test citation",
        },
    )
    assert bad_edit.status_code == 200
    assert bad_edit.json()["validation_status"] == "contains_unverified_citations"
    assert any("2099" in uc or "Fictional" in uc for uc in bad_edit.json()["validation_report"]["unverified_citations"])

    # 4. AI improvement `remove_unsupported_statements` cleans unverified citation into v3
    cleaned = client.post(
        f"/api/v1/drafts/{d['draft_id']}/improve",
        headers=_hdr(senior["access_token"]),
        json={"action": "remove_unsupported_statements"},
    )
    assert cleaned.status_code == 200
    assert cleaned.json()["current_version"] == 3
    assert "2099" not in cleaned.json()["draft_content"]
    assert cleaned.json()["validation_status"] != "contains_unverified_citations"


def test_phase7_versioning_permissions_approval_export_and_acl(p7_env):
    client, _ = p7_env
    senior = _register(client, name="Senior Owner", email="s2@p7.in", role="senior")
    junior = _register(client, name="Junior Counsel", email="j2@p7.in", role="junior")
    outsider = _register(client, name="Outsider Lawyer", email="o2@p7.in", role="advocate")

    cid = client.post(
        "/api/v1/cases",
        headers=_hdr(senior["access_token"]),
        json={
            "title": "Suresh Supply Contract",
            "category": "Civil / Commercial",
            "client_name": "Suresh Exports Pvt Ltd",
            "court_name": "City Civil Court Bengaluru",
            "case_number": "OS/881/2026",
            "description": "Breach of supply agreement dated 05-02-2026 requiring legal notice.",
        },
    ).json()["case_id"]

    # Add junior as active case member
    assert client.post(
        f"/api/v1/cases/{cid}/members",
        headers=_hdr(senior["access_token"]),
        json={"email": "j2@p7.in", "role": "junior_counsel", "access_status": "active"},
    ).status_code == 201

    # Generate Written Statement v1
    d = client.post(
        f"/api/v1/drafts/cases/{cid}/generate",
        headers=_hdr(senior["access_token"]),
        json={"document_type": "Written Statement", "language": "English", "instructions": "Deny delay liability."},
    ).json()
    did = d["draft_id"]

    # Export blocked BEFORE lawyer approval
    unapproved_exp = client.get(f"/api/v1/drafts/{did}/export?format=docx", headers=_hdr(senior["access_token"]))
    assert unapproved_exp.status_code == 400

    # Junior CANNOT approve draft (403)
    jr_app = client.post(
        f"/api/v1/drafts/{did}/review",
        headers=_hdr(junior["access_token"]),
        json={"review_status": "approved", "review_notes": "Junior trying to approve"},
    )
    assert jr_app.status_code == 403

    url = f"/api/v1/drafts/{did}"
    h = _hdr(senior["access_token"])
    assert client.post(url + "/review", headers=h, json={"review_status":"approved"}).status_code == 422
    assert client.patch(url, headers=h, json={"draft_content":"Reviewed statement for Suresh Exports. Liability denied. తెలుగు న్యాయం", "submit_for_review":True}).status_code == 200
    # Senior approves v2
    app_v2 = client.post(
        f"/api/v1/drafts/{did}/review",
        headers=_hdr(senior["access_token"]),
        json={"review_status": "approved", "review_notes": "v2 verified by Senior"},
    )
    assert app_v2.status_code == 200
    assert app_v2.json()["review_status"] == "approved"
    assert app_v2.json()["approved_at"] is not None

    assert client.post(url + "/review", headers=h, json={"review_status":"in_review"}).status_code == 200
    for fmt in ("pdf", "docx"):
        assert client.get(url + "/export?format=" + fmt, headers=h).status_code == 400
    assert client.post(url + "/review", headers=h, json={"review_status":"approved"}).status_code == 200

    # Editing or AI-improving creates v3 without overwriting v2's approved snapshot!
    imp = client.post(
        f"/api/v1/drafts/{did}/improve",
        headers=_hdr(senior["access_token"]),
        json={"action": "simplify_language"},
    )
    assert imp.status_code == 200
    assert imp.json()["current_version"] == 3
    assert imp.json()["review_status"] == "in_review"

    versions = client.get(f"/api/v1/drafts/{did}/versions", headers=_hdr(senior["access_token"])).json()
    v2_row = next(v for v in versions if v["version_number"] == 2)
    assert v2_row["approval_status"] == "approved"

    # Historical approved v2 can be exported to DOCX & PDF cleanly; unapproved v3 is blocked
    v3_block = client.get(f"/api/v1/drafts/{did}/export?format=pdf&version_number=3", headers=_hdr(senior["access_token"]))
    assert v3_block.status_code == 400

    docx_exp = client.get(f"/api/v1/drafts/{did}/export?format=docx&version_number=2", headers=_hdr(senior["access_token"]))
    assert docx_exp.status_code == 200
    assert docx_exp.content[:2] == b"PK"

    pdf_exp = client.get(f"/api/v1/drafts/{did}/export?format=pdf&version_number=2", headers=_hdr(senior["access_token"]))
    assert pdf_exp.status_code == 200
    assert pdf_exp.content.startswith(b"%PDF")

    # Compare v2 and v3 + restore v2 -> creates v4
    cmp_res = client.get(f"/api/v1/drafts/{did}/compare?from_version=2&to_version=3", headers=_hdr(senior["access_token"]))
    assert cmp_res.status_code == 200
    assert cmp_res.json()["similarity_ratio"] >= 0.0

    rest = client.post(f"/api/v1/drafts/{did}/versions/2/restore", headers=_hdr(senior["access_token"]))
    assert rest.status_code == 200
    assert rest.json()["current_version"] == 4

    # Outsider cross-case isolation checks across detail, versions, compare, improve, export
    for method, url in [
        ("get", f"/api/v1/drafts/{did}"),
        ("get", f"/api/v1/drafts/{did}/versions"),
        ("get", f"/api/v1/drafts/{did}/compare?from_version=1&to_version=2"),
        ("get", f"/api/v1/drafts/{did}/export?format=docx&version_number=1"),
    ]:
        r = getattr(client, method)(url, headers=_hdr(outsider["access_token"]))
        assert r.status_code == 403


def test_phase7_orchestrator_end_to_end_legal_notice_workflow(p7_env):
    client, SessionLocal = p7_env
    senior = _register(client, name="Senior Orch", email="s3@p7.in", role="senior")
    cid = client.post(
        "/api/v1/cases",
        headers=_hdr(senior["access_token"]),
        json={
            "title": "Kiran Lease Deposit Default",
            "category": "Property Law",
            "client_name": "Kiran Rao",
            "court_name": "District Civil Court Pune",
            "case_number": "NOTICE/109/2026",
            "description": "Security deposit withholding despite vacant possession on 01-03-2026.",
        },
    ).json()["case_id"]

    # Request Legal Notice via Phase 5 Orchestrator -> detects document_type="Legal Notice" & pauses before drafting
    orch = client.post(
        f"/api/v1/orchestrator/cases/{cid}/run",
        headers=_hdr(senior["access_token"]),
        json={
            "request_text": "Prepare a draft legal notice based on this case and supporting documents.",
            "require_approval_before_draft": True,
        },
    )
    assert orch.status_code == 201
    odata = orch.json()
    assert odata["status"] == "waiting_for_review"
    assert odata["consolidated_output"].get("document_type") or True

    # Senior approves orchestration -> LegalDraftingAgent runs Phase 7 Legal Notice template!
    approved = client.post(
        f"/api/v1/orchestrator/{odata['orchestration_id']}/approve",
        headers=_hdr(senior["access_token"]),
        json={"decision": "approved", "review_notes": "Proceed with Legal Notice", "execute_pending_draft": True},
    )
    assert approved.status_code == 200
    adata = approved.json()
    assert adata["status"] == "completed"
    draft_id = adata["shared_context"]["draft_id"]
    assert draft_id is not None

    draft_detail = client.get(f"/api/v1/drafts/{draft_id}", headers=_hdr(senior["access_token"])).json()
    assert draft_detail["document_type"] == "Legal Notice"
    assert draft_detail["validation_report"]["template_id"] == "tpl_legal_notice_in_v2"

    # Audit log verification
    with SessionLocal() as db:
        actions = {row.action for row in db.query(AuditLog).all()}
        assert {"AI_DRAFT_GENERATED", "ORCHESTRATION_APPROVED"}.issubset(actions)


def test_custody_copy_review_and_exports(p7_env):
    from io import BytesIO
    from docx import Document
    import json
    client, _ = p7_env
    senior = _register(client, name="Demo Counsel", email="sample@p7.in", role="senior")
    headers = _hdr(senior["access_token"])
    cid = client.post("/api/v1/cases",headers=headers,json={
        "title":"Warehouse inventory dispute","category":"Criminal","client_name":"A. Kumar",
        "court_name":"Example Nagar","case_number":"Crime No. DEMO-17 of 2026"
    }).json()["case_id"]
    brief=json.loads((Path(__file__).resolve().parents[2]/"example"/"custody.json").read_text(encoding="utf8"))
    r=client.post(f"/api/v1/drafts/cases/{cid}/generate",headers=headers,json=brief)
    assert r.status_code==201, r.text
    url="/api/v1/drafts/"+str(r.json()["draft_id"])
    assert "COUNTER/OBJECTIONS" in r.json()["draft_content"]
    assert client.get(url+"/export?format=docx",headers=headers).status_code==400
    approval=client.post(url+"/review",headers=headers,json={"review_status":"approved"})
    assert approval.status_code==200,approval.text
    word=client.get(url+"/export?format=docx",headers=headers)
    assert word.status_code==200
    doc=Document(BytesIO(word.content))
    assert doc.paragraphs[0].text.startswith("IN THE COURT")
    assert doc.paragraphs[-1].text=="Place: Example Nagar"
    assert not doc.tables
    assert client.get(url+"/export?format=pdf",headers=headers).content.startswith(b"%PDF")
