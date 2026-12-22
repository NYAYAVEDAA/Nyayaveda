"""End-to-end integration tests for Modules 12 (Notes & Permission-Aware RAG), 13 (AI Drafting), and 14 (Case Reports & DOCX/PDF Export)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.permissions import Role
from app.core.security import hash_password
from app.db.models import User
from app.db.session import Base, get_db
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_nyaya_m121314.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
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
                email="admin@nyayaveda.in",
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

    with TestClient(app) as test_client:
        yield test_client

    get_settings.cache_clear()


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_modules_12_13_14_rag_drafting_and_reports(client: TestClient):
    senior_res = client.post(
        "/api/v1/auth/register",
        json={"name": "Senior Counsel", "email": "senior@m12.in", "password": "Password123!", "role": "senior"},
    ).json()
    senior_token = senior_res["access_token"]
    senior_id = senior_res["user"]["user_id"]

    junior_res = client.post(
        "/api/v1/auth/register",
        json={"name": "Junior Counsel", "email": "junior@m12.in", "password": "Password123!", "role": "junior"},
    ).json()
    junior_token = junior_res["access_token"]
    junior_id = junior_res["user"]["user_id"]

    # Create case and assign junior
    case_id = client.post(
        "/api/v1/cases",
        headers=_hdr(senior_token),
        json={
            "title": "Anil Kapoor vs. State",
            "category": "Criminal Law",
            "client_name": "Anil Kapoor",
            "court_name": "High Court",
            "case_number": "CRLP/9001/2026",
            "description": "Bail application in commercial dispute FIR.",
        },
    ).json()["case_id"]

    assert (
        client.post(
            f"/api/v1/cases/{case_id}/members",
            headers=_hdr(senior_token),
            json={"email": "junior@m12.in", "role": "junior_counsel", "access_status": "active"},
        ).status_code
        == 201
    )

    # Upload open doc & restricted doc
    client.post(
        f"/api/v1/documents/case/{case_id}/upload",
        headers=_hdr(senior_token),
        data={"doc_type": "FIR"},
        files={
            "file": (
                "open_fir.txt",
                b"FIR No. 45/2026 states Anil Kapoor cooperated with police notice under Section 35 BNSS.",
                "text/plain",
            )
        },
    )
    restricted_doc = client.post(
        f"/api/v1/documents/case/{case_id}/upload",
        headers=_hdr(senior_token),
        data={"doc_type": "Evidence"},
        files={
            "file": (
                "restricted_vault.txt",
                b"Top secret whistleblower settlement token ZEBRA9981 stored in locker.",
                "text/plain",
            )
        },
    ).json()

    client.put(
        f"/api/v1/documents/{restricted_doc['document_id']}/permissions",
        headers=_hdr(senior_token),
        json={"user_id": junior_id, "can_view": False, "can_download": False, "can_edit": False, "can_share": False},
    )

    # Module 12: Private & Shared Notes + Permission-Aware RAG
    priv_note = client.post(
        f"/api/v1/notes/case/{case_id}",
        headers=_hdr(senior_token),
        json={
            "title": "Confidential Fee & Strategy Note",
            "note_text": "Private strategy code OMEGA7741 regarding witness cross-examination.",
            "visibility": "private",
        },
    ).json()

    client.post(
        f"/api/v1/notes/case/{case_id}",
        headers=_hdr(senior_token),
        json={
            "title": "Shared Hearing Checklist",
            "note_text": "Verify Section 35 BNSS compliance certificate before bail hearing.",
            "visibility": "shared",
        },
    )

    # Junior sees only shared note, not private note
    j_notes = client.get(f"/api/v1/notes/case/{case_id}", headers=_hdr(junior_token)).json()
    assert len(j_notes) == 1
    assert j_notes[0]["title"] == "Shared Hearing Checklist"

    # Junior RAG query for secret terms in restricted doc & private note MUST NOT leak them
    leak_test = client.post(
        f"/api/v1/rag/cases/{case_id}/query",
        headers=_hdr(junior_token),
        json={"query": "ZEBRA9981 OMEGA7741 whistleblower strategy"},
    ).json()
    assert leak_test["authorized_sources_count"] == 2  # open_fir.txt + shared note
    assert "ZEBRA9981" not in leak_test["answer"]
    assert "OMEGA7741" not in leak_test["answer"]

    # Junior RAG query for open doc & shared note returns grounded citations
    valid_rag = client.post(
        f"/api/v1/rag/cases/{case_id}/query",
        headers=_hdr(junior_token),
        json={"query": "Section 35 BNSS compliance"},
    ).json()
    assert len(valid_rag["citations"]) >= 1
    assert any(c["source_name"] in {"open_fir.txt", "Shared Hearing Checklist"} for c in valid_rag["citations"])

    # Senior explicitly shares private note with junior -> now junior RAG retrieves OMEGA7741
    client.put(
        f"/api/v1/notes/{priv_note['note_id']}/permissions",
        headers=_hdr(senior_token),
        json={"user_id": junior_id, "can_view": True, "can_edit": False, "can_share": False},
    )
    after_grant = client.post(
        f"/api/v1/rag/cases/{case_id}/query",
        headers=_hdr(junior_token),
        json={"query": "OMEGA7741 witness cross-examination"},
    ).json()
    assert "OMEGA7741" in after_grant["answer"]

    # Module 13: AI Legal Drafting + Lawyer Verification Gate
    draft_res = client.post(
        f"/api/v1/drafts/cases/{case_id}/generate",
        headers=_hdr(junior_token),
        json={"document_type": "Bail Application", "language": "English"},
    )
    assert draft_res.status_code == 201
    draft = draft_res.json()
    draft_id = draft["draft_id"]
    assert draft["review_status"] == "draft_generated"
    assert len(draft["verification_flags"]) >= 1

    # Junior edits and submits for review
    edit_res = client.patch(
        f"/api/v1/drafts/{draft_id}",
        headers=_hdr(junior_token),
        json={"draft_content": "Reviewed bail application. Amended paragraph by Junior Counsel.", "submit_for_review": True},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["review_status"] == "in_review"

    # Junior cannot approve draft (403)
    assert (
        client.post(
            f"/api/v1/drafts/{draft_id}/review",
            headers=_hdr(junior_token),
            json={"review_status": "approved"},
        ).status_code
        == 403
    )

    # Senior approves draft
    appr = client.post(
        f"/api/v1/drafts/{draft_id}/review",
        headers=_hdr(senior_token),
        json={"review_status": "approved", "review_notes": "Approved for filing."},
    )
    assert appr.status_code == 200
    assert appr.json()["review_status"] == "approved"
    assert appr.json()["approved_by"] == senior_id

    # Module 14: Pipeline + Case Preparation Report + DOCX & PDF Export
    assert client.post(f"/api/v1/agents/cases/{case_id}/run-pipeline", headers=_hdr(senior_token)).status_code == 201

    rep_res = client.post(f"/api/v1/reports/cases/{case_id}/generate", headers=_hdr(senior_token))
    assert rep_res.status_code == 201
    report = rep_res.json()
    report_id = report["report_id"]
    assert "Anil Kapoor" in report["analysis_summary"]

    rev_rep = client.post(
        f"/api/v1/reports/{report_id}/review",
        headers=_hdr(senior_token),
        json={"report_status": "approved", "review_notes": "Ready for court brief."},
    )
    assert rev_rep.status_code == 200
    assert rev_rep.json()["report_status"] == "approved"

    docx_dl = client.get(f"/api/v1/reports/{report_id}/export?format=docx", headers=_hdr(senior_token))
    assert docx_dl.status_code == 200
    assert docx_dl.content.startswith(b"PK")  # valid DOCX zip archive

    pdf_dl = client.get(f"/api/v1/reports/{report_id}/export?format=pdf", headers=_hdr(senior_token))
    assert pdf_dl.status_code == 200
    assert pdf_dl.content.startswith(b"%PDF")  # valid PDF file
