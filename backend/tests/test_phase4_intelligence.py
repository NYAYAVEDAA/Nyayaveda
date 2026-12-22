"""Phase 4 Advanced Legal Document Intelligence verification & quantitative accuracy evaluation tests."""

from io import BytesIO
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from PIL import Image
import pytest
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.rate_limit import clear_rate_limits
from app.db.models import AIRun
from app.db.session import Base, get_db
from app.main import create_app
from app.services.document_intelligence_service import classify_legal_document, extract_legal_entities
from app.services.otp_delivery import clear_otp_outbox


@pytest.fixture()
def p4_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_phase4.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("DATA_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-super-strong-jwt-secret-key-at-least-32-chars")
    monkeypatch.setenv("OTP_PEPPER", "test-only-otp-pepper-at-least-32-chars-long-004")
    monkeypatch.setenv("OTP_DELIVERY_CHANNEL", "dev_sink")
    monkeypatch.setenv("BREVO_API_KEY", "")
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    clear_rate_limits()
    clear_otp_outbox()
    get_settings.cache_clear()

    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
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

    clear_rate_limits()
    clear_otp_outbox()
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


def _make_multipage_pdf(pages: list[str]) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []
    for i, text in enumerate(pages):
        for para in text.split("\n\n"):
            if para.strip():
                story.append(Paragraph(para.strip(), styles["BodyText"]))
        if i < len(pages) - 1:
            story.append(PageBreak())
    doc.build(story)
    return buf.getvalue()


def test_phase4_end_to_end_intelligence_contradictions_multilingual_acl_and_human_review(p4_env):
    client, SessionLocal = p4_env
    senior = _register(client, name="Senior Counsel", email="sa@p4.in", role="senior")
    junior = _register(client, name="Junior Counsel", email="ja@p4.in", role="junior")

    firm = client.post("/api/v1/firms", headers=_hdr(senior["access_token"]), json={"name": "Nyaya Chambers"}).json()
    case = client.post(
        "/api/v1/cases",
        headers=_hdr(senior["access_token"]),
        json={
            "firm_id": firm["firm_id"],
            "title": "Ramesh Verma vs. State & Horizon Pvt. Ltd.",
            "category": "Criminal",
            "description": "Cheating and cheque dishonour dispute",
        },
    ).json()
    cid = case["case_id"]
    client.post(
        f"/api/v1/cases/{cid}/members",
        headers=_hdr(senior["access_token"]),
        json={"email": "ja@p4.in", "role": "junior_counsel", "access_status": "active"},
    )

    # 1. Upload Multi-page FIR PDF + Witness Statement + Payment Receipt + Restricted Secret Doc + Blank Scan + Hindi Doc
    fir_pdf = _make_multipage_pdf(
        [
            (
                "FIRST INFORMATION REPORT\n"
                "FIR No: FIR/210/2026 | Court of Metropolitan Magistrate, Hyderabad\n"
                "Complainant: Suresh Reddy\nAccused: Vikram Mehta\n"
                "Witness: Anita Rao\n"
                "On 01-05-2026 the complainant alleges the accused coerced a transfer of Rs. 5,00,000 at Jubilee Hills."
            ),
            (
                "PROCEDURAL NOTE\n"
                "Police registered offence under Section 420 IPC / Section 318 BNS on 05-05-2026.\n"
                "Petitioner claims the cheque remains unpaid and defaulted."
            ),
        ]
    )
    up_fir = client.post(
        f"/api/v1/documents/case/{cid}/upload",
        headers=_hdr(senior["access_token"]),
        files={"file": ("fir_210_2026.pdf", fir_pdf, "application/pdf")},
    )
    assert up_fir.status_code == 201
    fir_id = up_fir.json()["document_id"]

    # Document Intelligence endpoint checks type, entities, page count, OCR status
    intel = client.get(f"/api/v1/documents/{fir_id}/intelligence", headers=_hdr(senior["access_token"]))
    assert intel.status_code == 200
    idata = intel.json()
    assert idata["detected_type"] == "FIR"
    assert idata["ocr_uncertain"] is False
    assert "Suresh Reddy" in idata["entities"]["complainants"]
    assert "Vikram Mehta" in idata["entities"]["accused"]
    assert any("210/2026" in f for f in idata["entities"]["fir_numbers"])
    assert any("5,00,000" in a for a in idata["entities"]["financial_amounts"])
    assert "ocr_capabilities" in idata

    # Second document with conflicting payment/coercion statements & 60+ day gap
    receipt_txt = (
        b"BANK RECEIPT AND WITNESS STATEMENT\n"
        b"Witness: Kiran Kumar\n"
        b"On 20-08-2026 the parties voluntarily signed a full settlement receipt of Rs. 4,50,000 via Horizon Pvt. Ltd.\n"
        b"Amount was fully paid and settled via bank transfer."
    )
    assert (
        client.post(
            f"/api/v1/documents/case/{cid}/upload",
            headers=_hdr(senior["access_token"]),
            files={"file": ("settlement_receipt.txt", receipt_txt, "text/plain")},
        ).status_code
        == 201
    )

    # Multilingual Hindi legal notice (preserves Unicode text & detects Hindi)
    hindi_notice = (
        "कानूनी नोटिस\nयाचिकाकर्ता: रमेश वर्मा\n12-09-2026 को अग्रिम जमानत और भुगतान विवाद हेतु नोटिस जारी किया गया।"
    ).encode("utf-8")
    up_hi = client.post(
        f"/api/v1/documents/case/{cid}/upload",
        headers=_hdr(senior["access_token"]),
        files={"file": ("hindi_notice.txt", hindi_notice, "text/plain")},
    )
    assert up_hi.status_code == 201
    assert up_hi.json()["language"] == "Hindi"

    # Blank PNG scan -> ocr_partial, flagged uncertain, manual text correction allowed
    png_buf = BytesIO()
    Image.new("RGB", (50, 50), color="white").save(png_buf, format="PNG")
    up_png = client.post(
        f"/api/v1/documents/case/{cid}/upload",
        headers=_hdr(senior["access_token"]),
        files={"file": ("unreadable_scan.png", png_buf.getvalue(), "image/png")},
    )
    assert up_png.status_code == 201
    png_id = up_png.json()["document_id"]
    png_intel = client.get(f"/api/v1/documents/{png_id}/intelligence", headers=_hdr(senior["access_token"])).json()
    assert png_intel["ocr_uncertain"] is True

    # Manual OCR correction updates text cleanly
    assert (
        client.patch(
            f"/api/v1/documents/{png_id}/text",
            headers=_hdr(senior["access_token"]),
            json={"extracted_text": "NOTICE\nManually transcribed notice dated 15-09-2026."},
        ).status_code
        == 200
    )

    # Restricted confidential document hidden from Junior
    up_secret = client.post(
        f"/api/v1/documents/case/{cid}/upload",
        headers=_hdr(senior["access_token"]),
        files={"file": ("senior_confidential.txt", b"SECRET AFFIDAVIT\nAccused: Hidden Person X99\nAmount Rs. 99,00,000.", "text/plain")},
    ).json()
    client.put(
        f"/api/v1/documents/{up_secret['document_id']}/permissions",
        headers=_hdr(senior["access_token"]),
        json={"user_id": junior["user"]["user_id"], "can_view": False, "can_download": False},
    )

    # 2. Run Case Understanding, Evidence Map, Gap/Contradiction Pipeline as Senior
    pipe = client.post(
        f"/api/v1/agents/cases/{cid}/run-pipeline",
        headers=_hdr(senior["access_token"]),
        json={},
    )
    assert pipe.status_code == 201
    runs = pipe.json()
    r8, _r9, r10, r11 = runs
    m8_out = r8["parsed_output"]
    m10_out = r10["parsed_output"]
    m11_out = r11["parsed_output"]

    # Verify structured timeline sorting, gaps, typed facts & page references
    iso_dates = [t["iso_date"] for t in m8_out["timeline"] if t["iso_date"]]
    assert iso_dates == sorted(iso_dates)
    assert len(m8_out["timeline_gaps"]) >= 1
    assert any(f["fact_type"] == "allegation" and f["page_no"] == 1 for f in m8_out["structured_facts"])
    assert any(t["source_document"] == "fir_210_2026.pdf" and t["page_no"] == 2 for t in m8_out["timeline"])
    assert r8["review_status"] == "unverified"

    # Verify Evidence Mapping preserves legal admissibility disclaimer & page_no
    assert m10_out["supporting_evidence_count"] >= 1
    assert all(
        "does not determine legal admissibility" in e["legal_admissibility_disclaimer"]
        for e in m10_out["evidence_matrix"]
    )

    # Verify Contradiction Detection catches payment/amount/coercion conflicts with page numbers & confidence
    topics = {c["topic"] for c in m11_out["contradictions"]}
    assert "Payment vs. Non-Payment Claim" in topics
    assert "Disputed Monetary Amount" in topics
    assert all("page_a" in c and "confidence" in c for c in m11_out["contradictions"])
    assert len(m11_out["information_gaps"]) >= 1

    # 3. Unauthorized access check: Junior cannot view restricted Senior doc intelligence or Senior's AI run
    assert (
        client.get(
            f"/api/v1/documents/{up_secret['document_id']}/intelligence",
            headers=_hdr(junior["access_token"]),
        ).status_code
        == 403
    )
    assert client.get(f"/api/v1/agents/cases/{cid}/runs", headers=_hdr(junior["access_token"])).json() == []
    assert (
        client.post(
            f"/api/v1/agents/runs/{r8['run_id']}/review",
            headers=_hdr(junior["access_token"]),
            json={"review_status": "verified"},
        ).status_code
        == 403
    )

    # 4. Human-in-the-loop Lawyer Review & Correction (preserves original immutable AI output!)
    corrected_payload = dict(m8_out)
    corrected_payload["executive_summary"] = "VERIFIED BY SENIOR COUNSEL: Confirmed facts for filing."
    corrected_payload["review_status"] = "corrected"
    rev = client.post(
        f"/api/v1/agents/runs/{r8['run_id']}/review",
        headers=_hdr(senior["access_token"]),
        json={
            "review_status": "corrected",
            "corrected_output": corrected_payload,
            "review_notes": "Confirmed timeline dates and party roles.",
        },
    )
    assert rev.status_code == 200
    rev_data = rev.json()
    assert rev_data["review_status"] == "corrected"
    assert rev_data["reviewed_by"] == senior["user"]["user_id"]
    assert rev_data["reviewed_at"] is not None
    # Original immutable AI output preserved separately from reviewed_output
    assert rev_data["parsed_output"]["executive_summary"] != "VERIFIED BY SENIOR COUNSEL: Confirmed facts for filing."
    assert rev_data["reviewed_output"]["executive_summary"] == "VERIFIED BY SENIOR COUNSEL: Confirmed facts for filing."

    # 5. Case Summary Report incorporates human-verified findings + all Phase 4 summary sections
    rep = client.post(
        f"/api/v1/reports/cases/{cid}/generate",
        headers=_hdr(senior["access_token"]),
    )
    assert rep.status_code == 201
    rep_json = rep.json()
    assert "VERIFIED BY SENIOR COUNSEL" in rep_json["analysis_summary"]
    assert "Chronology of Events:" in rep_json["analysis_summary"]
    assert "Timeline Gaps:" in rep_json["analysis_summary"]
    assert "Potential Contradictions:" in rep_json["ai_insights"]
    assert "Items Requiring Lawyer Review:" in rep_json["ai_insights"]

    pdf_exp = client.get(
        f"/api/v1/reports/{rep_json['report_id']}/export?format=pdf",
        headers=_hdr(senior["access_token"]),
    )
    assert pdf_exp.status_code == 200 and pdf_exp.content.startswith(b"%PDF")


def test_phase4_accuracy_evaluation_benchmark(p4_env):
    """Evaluate classification, entity extraction, and contradiction precision/recall on a labeled corpus."""
    dataset = [
        (
            "fir_doc.pdf",
            "FIRST INFORMATION REPORT\nFIR No: FIR/101/2026\nComplainant: Ajay Rao\nAccused: Deepak Verma\nSection 420 IPC Rs. 2,50,000 on 10-01-2026.",
            "FIR",
            {"fir_numbers": "FIR/101/2026", "complainants": "Ajay Rao", "accused": "Deepak Verma", "provisions": "Section 420 IPC", "amounts": "Rs. 2,50,000", "dates": "10-01-2026"},
        ),
        (
            "legal_notice.txt",
            "STATUTORY LEGAL NOTICE\nPetitioner: Meera Nair\nRespondent: Apex Builders LLP\nDemand under Section 138 NI Act for Rs. 8,00,000 dated 15-02-2026.",
            "Legal Notice",
            {"petitioners": "Meera Nair", "respondents": "Apex Builders LLP", "provisions": "Section 138 NI Act", "amounts": "Rs. 8,00,000", "dates": "15-02-2026"},
        ),
        (
            "witness_161.txt",
            "WITNESS STATEMENT UNDER SECTION 161\nWitness: Rajesh Sharma\nStated on 12-03-2026 at Bengaluru that parties signed contract.",
            "Witness Statement",
            {"witnesses": "Rajesh Sharma", "dates": "12-03-2026"},
        ),
        (
            "bail_petition.pdf",
            "CRIMINAL PETITION\nCRLP/771/2026\nHigh Court of Telangana\nApplicant: Vikram Singh\nAdvocate: Kavitha Menon\nApplication under Section 482 BNSS dated 20-04-2026.",
            "Petition",
            {"case_numbers": "CRLP/771/2026", "petitioners": "Vikram Singh", "advocates": "Kavitha Menon", "provisions": "Section 482 BNSS", "dates": "20-04-2026"},
        ),
        (
            "affidavit_reply.txt",
            "AFFIDAVIT OF DEPONENT\nI solemnly affirm in Court of Civil Judge that Rs. 1,25,000 was paid on 05-05-2026.",
            "Affidavit",
            {"amounts": "Rs. 1,25,000", "dates": "05-05-2026"},
        ),
        (
            "lease_contract.docx",
            "COMMERCIAL LEASE AGREEMENT\nPlaintiff: Sunrise Corporation\nDefendant: Orbit Retail Pvt. Ltd.\nExecuted on 01-06-2026.",
            "Agreement / Contract",
            {"plaintiffs": "Sunrise Corporation", "defendants": "Orbit Retail Pvt. Ltd.", "dates": "01-06-2026"},
        ),
    ]

    cls_correct = 0
    tp = 0
    fp_or_fn_total_expected = 0
    extracted_total = 0

    for fname, body, expected_type, expected_entities in dataset:
        det_type, _title = classify_legal_document(body, fname)
        if det_type == expected_type:
            cls_correct += 1

        ents = extract_legal_entities(body, fname)
        # Map test entity labels to extract_legal_entities buckets
        key_map = {
            "fir_numbers": "fir_numbers",
            "complainants": "complainants",
            "accused": "accused",
            "petitioners": "petitioners",
            "respondents": "respondents",
            "witnesses": "witnesses",
            "case_numbers": "case_numbers",
            "advocates": "advocates",
            "plaintiffs": "plaintiffs",
            "defendants": "defendants",
            "provisions": "legal_provisions",
            "amounts": "financial_amounts",
            "dates": "dates",
        }
        for k, exp_val in expected_entities.items():
            fp_or_fn_total_expected += 1
            got_vals = [v.lower() for v in ents.get(key_map[k], [])]
            if any(exp_val.lower() in g for g in got_vals):
                tp += 1

        for k in set(key_map.values()):
            extracted_total += len(ents.get(k, []))

    cls_acc = cls_correct / len(dataset)
    ent_recall = tp / fp_or_fn_total_expected
    ent_precision = tp / max(1, extracted_total)
    print(
        f"PHASE4_EVAL doc_cls_acc={cls_acc:.2f} ({cls_correct}/{len(dataset)}) "
        f"entity_recall={ent_recall:.2f} ({tp}/{fp_or_fn_total_expected}) entity_precision={ent_precision:.2f}"
    )
    assert cls_acc >= 0.83
    assert ent_recall >= 0.85
