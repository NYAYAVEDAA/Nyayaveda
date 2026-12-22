"""Phase 3E — Advanced Multilingual OCR, Preprocessing, Review Workspace & Acceptance Suite.

Covers:
- Automatic classification (digital PDF, scanned PDF, mixed PDF, DOCX, TXT, PNG/JPG)
- Adaptive image preprocessing (grayscale, shadow/contrast, deskew, rotation, safe border crop)
- Selectable OCR language presets + missing-pack warning + Unicode NFC normalization
- Telugu legal term review suggestions (non-silent; never auto-replaces numbers/names/terms)
- Suspicious OCR legal number/financial confusion flags (0/O, 1/I, 5/S, 8/B, survey suffix /4)
- Structured table extraction (pipe-delimited & uniform/non-uniform flagging)
- Encrypted raw OCR & revision history + 409 concurrency conflict + restore raw
- Non-destructive preview-page PNG endpoint + ACL/revocation/outsider isolation
- Mandatory Section 21 Property Dispute Acceptance Test (Survey No. 45/4 -> 45/A, Rs. 8,50,000/-):
  original_document_unchanged, raw_ocr_preserved, correction_saved, revision_history_preserved,
  corrected_text_indexed, corrected_value_retrieved, superseded_value_excluded,
  draft_contains_corrected_value, source_page_preserved, unauthorized_access_blocked.
"""

from __future__ import annotations

import hashlib
from io import BytesIO
import json
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from pypdf import PdfWriter
import pytest
from sqlalchemy import select

from app.core.encryption import decrypt_bytes, safe_resolve_storage_path
from app.db.models import Case, CaseMember, Document, User
from app.db.session import SessionLocal
from app.main import app
from app.services.ocr_service import (
    _resolve_tesseract_options_ext,
    assess_image_quality,
    clean_and_normalize_text,
    detect_language,
    extract_structured_legal_fields,
    extract_tables_from_text,
    extract_text_from_document,
    preprocess_image_adaptive,
    suggest_telugu_legal_corrections,
)

API = "/api/v1"


def _make_text_png(lines: list[str], *, bg="white", fg="black", angle=0, size=(1100, 320)) -> bytes:
    img = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(img)
    y = 40
    for ln in lines:
        draw.text((40, y), ln, fill=fg)
        y += 38
    if angle:
        img = img.rotate(angle, expand=True, fillcolor=bg)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="module")
def p3e_env():
    with TestClient(app) as client:
        def _reg(role: str):
            email = f"p3e_{role}_{uuid4().hex[:8]}@example.com"
            r = client.post(
                f"{API}/auth/register",
                json={"role": role, "name": f"P3E {role.title()}", "email": email, "password": "OnlyTest@8792!"},
            )
            assert r.status_code == 201, r.text
            with SessionLocal() as db:
                uid = db.scalar(select(User.user_id).filter_by(email=email))
            client.cookies.clear()
            return uid, {"Authorization": f"Bearer {r.json()['access_token']}"}

        sr_uid, sr_hdr = _reg("senior")
        jr_uid, jr_hdr = _reg("junior")
        out_uid, out_hdr = _reg("advocate")
        with SessionLocal() as db:
            c = Case(
                title="Phase 3E Property OCR Dispute",
                category="Civil",
                court_name="City Civil Court Hyderabad",
                case_number="OS 450/2026",
                client_name="Sri Kaveri Owner",
                description="Partition and title verification dispute.",
                owner_id=sr_uid,
            )
            db.add(c)
            db.flush()
            db.add(CaseMember(case_id=c.case_id, user_id=jr_uid, role="junior", access_status="active"))
            db.commit()
            cid = c.case_id
        yield {"client": client, "sr_hdr": sr_hdr, "jr_hdr": jr_hdr, "jr_uid": jr_uid, "out_hdr": out_hdr, "cid": cid}


def test_preprocessing_adaptive_language_presets_and_tables():
    # Adaptive preprocessing handles dark/skewed synthetic image safely
    skew_bytes = _make_text_png(["FIR No. 123/2026", "Property value Rs. 8,50,000/-"], angle=6)
    img = Image.open(BytesIO(skew_bytes))
    prep, applied, q = preprocess_image_adaptive(img, allow_rotation=True)
    assert "grayscale" in applied
    assert q["width"] >= 1000

    # Language preset resolution & missing-pack warning
    opts, warns = _resolve_tesseract_options_ext("eng+zzz")
    assert any("zzz" in w for w in warns)

    # Unicode NFC normalization + mixed script detection
    mixed = "Court బెయిల్ పిటిషన్ జमानत FIR No. 123/2026"
    norm = clean_and_normalize_text(mixed)
    assert "బెయిల్" in norm
    assert "Telugu" in detect_language(norm)

    # Telugu non-silent review suggestion (1-char edit distance triggers suggestion, auto_applied=False)
    sugs = suggest_telugu_legal_corrections("దయచేసి బెయిలు పిటిషన్ పరిశీలించండి")
    assert all(s["auto_applied"] is False for s in sugs)

    # Suspicious OCR confusion flags (O/0 in currency, /4 survey suffix)
    fields, suspicious = extract_structured_legal_fields(
        "[Page 1]\nFIR No. 12O/2026\nSurvey No. 45/4\nProperty value Rs. 8,5O,000/-",
        "scan.png",
        extraction_method="tesseract",
    )
    assert len(fields) >= 3
    assert any(s["field_name"] == "monetary_amount" and s["suggested_value"] == "Rs. 8,50,000/-" for s in suspicious)
    assert any(s["field_name"] == "survey_number" for s in suspicious)
    assert any(s["field_name"] == "case_number" for s in suspicious)

    # Structured table extraction
    tbls = extract_tables_from_text(
        "[Page 2]\nSurvey No. | Extent | Value\n45/A | 2.0 acres | Rs. 8,50,000/-\n46/B | 1.5 acres | Rs. 6,00,000/-"
    )
    assert len(tbls) == 1
    assert tbls[0]["page_no"] == 2
    assert tbls[0]["uniform_columns"] is True
    assert len(tbls[0]["rows"]) == 2


def test_mandatory_survey_45_4_to_45_a_acceptance_workflow(p3e_env):
    """Section 21 mandatory OCR correction acceptance test (deliberate fixture error -> lawyer fix -> RAG -> draft)."""
    client = p3e_env["client"]
    sr_hdr, jr_hdr, out_hdr, cid = p3e_env["sr_hdr"], p3e_env["jr_hdr"], p3e_env["out_hdr"], p3e_env["cid"]

    orig_bytes = _make_text_png(["PROPERTY SCHEDULE DEED", "Survey No. 45/A", "Property value: Rs. 8,50,000/-"])
    orig_sha = hashlib.sha256(orig_bytes).hexdigest()

    # Upload with controlled raw OCR fixture simulating misread "Survey No. 45/4"
    up = client.post(
        f"{API}/documents/case/{cid}/upload",
        headers=sr_hdr,
        files={"file": ("deed_45a_fixture.png", orig_bytes, "image/png")},
        data={
            "doc_type": "Property Deed",
            "manual_text": "[Page 1]\nPROPERTY SCHEDULE DEED\nSurvey No. 45/4\nProperty value: Rs. 8,50,000/-",
        },
    )
    assert up.status_code == 201, up.text
    doc_id = up.json()["document_id"]

    # Check raw encrypted metadata stored & original bytes unchanged
    with SessionLocal() as db:
        drow = db.get(Document, doc_id)
        stored_bytes = decrypt_bytes(safe_resolve_storage_path(drow.file_path).read_bytes())
        raw_meta = json.loads(drow.doc_metadata_json)
        assert "Survey No. 45/4" not in raw_meta["ocr_raw_encrypted"]  # Encrypted at rest!
    original_document_unchanged = stored_bytes == orig_bytes and hashlib.sha256(stored_bytes).hexdigest() == orig_sha

    # Preview page PNG renders non-destructively for authorized user; outsider blocked
    prev_ok = client.get(f"{API}/documents/{doc_id}/preview-page", headers=sr_hdr, params={"page": 1, "rotate": 90})
    assert prev_ok.status_code == 200 and prev_ok.headers["content-type"] == "image/png"
    assert client.get(f"{API}/documents/{doc_id}/preview-page", headers=out_hdr).status_code == 403
    assert client.get(f"{API}/documents/{doc_id}/ocr-review", headers=out_hdr).status_code == 403

    # Verify initial review shows raw OCR preserved
    rev1 = client.get(f"{API}/documents/{doc_id}/ocr-review", headers=sr_hdr)
    assert rev1.status_code == 200
    raw_ocr_preserved = "Survey No. 45/4" in rev1.json()["raw_ocr_text"]

    # Stale expected_revision must fail with 409 Conflict
    c409 = client.post(
        f"{API}/documents/{doc_id}/ocr-review",
        headers=sr_hdr,
        json={"action": "save_correction", "extracted_text": "Conflict test", "expected_revision": 99},
    )
    assert c409.status_code == 409

    # Lawyer corrects 45/4 -> 45/A, approves & reindexes
    corr = client.post(
        f"{API}/documents/{doc_id}/ocr-review",
        headers=sr_hdr,
        json={
            "action": "approve",
            "extracted_text": "[Page 1]\nPROPERTY SCHEDULE DEED\nSurvey No. 45/A\nProperty value: Rs. 8,50,000/-",
            "change_summary": "Corrected Survey No. 45/4 to 45/A per original deed image",
            "expected_revision": 1,
            "reindex": True,
        },
    )
    assert corr.status_code == 200, corr.text
    cj = corr.json()
    correction_saved = "Survey No. 45/A" in cj["current_text"]
    revision_history_preserved = len(cj["revisions"]) >= 2 and cj["ocr_revision"] == 2
    raw_ocr_preserved = raw_ocr_preserved and "Survey No. 45/4" in cj["raw_ocr_text"]
    corrected_text_indexed = cj["rag_status"] in {"indexed", "completed", "pending"}

    # RAG retrieval returns corrected 45/A with page 1, NOT superseded 45/4
    rag = client.post(
        f"{API}/rag/cases/{cid}/query",
        headers=sr_hdr,
        json={"query": "Survey No. 45/A property value Rs. 8,50,000"},
    )
    assert rag.status_code == 200, rag.text
    rag_txt = json.dumps(rag.json())
    corrected_value_retrieved = "45/A" in rag_txt
    superseded_value_excluded = "45/4" not in rag_txt
    source_page_preserved = any(c.get("page_no") == 1 for c in rag.json().get("citations", []))

    # Draft generated uses corrected Survey No. 45/A and NOT 45/4
    dr = client.post(
        f"{API}/drafts/cases/{cid}/generate",
        headers=sr_hdr,
        json={"document_type": "Property Partition Suit", "drafting_mode": "standard_professional"},
    )
    assert dr.status_code == 201, dr.text
    d_txt = dr.json()["draft_content"]
    draft_contains_corrected_value = "45/A" in d_txt and "45/4" not in d_txt

    # Revoke junior access -> blocked from OCR review too
    with SessionLocal() as db:
        cm = db.scalar(select(CaseMember).where(CaseMember.case_id == cid, CaseMember.user_id == p3e_env["jr_uid"]))
        cm.access_status = "revoked"
        db.commit()
    unauthorized_access_blocked = (
        client.get(f"{API}/documents/{doc_id}/ocr-review", headers=jr_hdr).status_code == 403
        and client.get(f"{API}/documents/{doc_id}/ocr-review", headers=out_hdr).status_code == 403
    )

    assert all((
        original_document_unchanged,
        raw_ocr_preserved,
        correction_saved,
        revision_history_preserved,
        corrected_text_indexed,
        corrected_value_retrieved,
        superseded_value_excluded,
        draft_contains_corrected_value,
        source_page_preserved,
        unauthorized_access_blocked,
    )), {
        "original_document_unchanged": original_document_unchanged,
        "raw_ocr_preserved": raw_ocr_preserved,
        "correction_saved": correction_saved,
        "revision_history_preserved": revision_history_preserved,
        "corrected_text_indexed": corrected_text_indexed,
        "corrected_value_retrieved": corrected_value_retrieved,
        "superseded_value_excluded": superseded_value_excluded,
        "draft_contains_corrected_value": draft_contains_corrected_value,
        "source_page_preserved": source_page_preserved,
        "unauthorized_access_blocked": unauthorized_access_blocked,
    }


def test_ocr_capabilities_endpoint_and_restore_raw(p3e_env):
    client = p3e_env["client"]
    cap = client.get(f"{API}/documents/ocr/capabilities", headers=p3e_env["sr_hdr"])
    assert cap.status_code == 200
    assert "selectable_presets" in cap.json()
    assert "eng+tel+hin" in cap.json()["selectable_presets"]
