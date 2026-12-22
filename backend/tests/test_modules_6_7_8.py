"""End-to-end integration tests for Module 6 (Case Mgmt), Module 7 (Doc Upload & OCR), and Module 8 (Case Understanding Agent)."""

from io import BytesIO
from pathlib import Path

import docx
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
    db_file = tmp_path / "test_nyaya_m678.db"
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


def _make_docx_bytes(paragraphs: list[str]) -> bytes:
    d = docx.Document()
    for p in paragraphs:
        d.add_paragraph(p)
    buf = BytesIO()
    d.save(buf)
    return buf.getvalue()


def test_modules_6_7_8_case_ocr_acl_and_case_understanding(client: TestClient):
    # Register senior, junior, outsider lawyer, and public user
    senior_res = client.post(
        "/api/v1/auth/register",
        json={"name": "Senior Counsel", "email": "senior@case.in", "password": "Password123!", "role": "senior"},
    ).json()
    senior_token = senior_res["access_token"]

    junior_res = client.post(
        "/api/v1/auth/register",
        json={"name": "Junior Counsel", "email": "junior@case.in", "password": "Password123!", "role": "junior"},
    ).json()
    junior_token = junior_res["access_token"]
    junior_id = junior_res["user"]["user_id"]

    outsider_token = client.post(
        "/api/v1/auth/register",
        json={"name": "Other Lawyer", "email": "other@case.in", "password": "Password123!", "role": "advocate"},
    ).json()["access_token"]

    pub_token = client.post(
        "/api/v1/auth/register",
        json={"name": "Citizen", "email": "citizen@case.in", "password": "Password123!", "role": "public_user"},
    ).json()["access_token"]

    # Module 6: Public user cannot access Case Management
    assert (
        client.post(
            "/api/v1/cases",
            headers=_hdr(pub_token),
            json={"title": "Blocked Case", "category": "Criminal Law"},
        ).status_code
        == 403
    )

    # Senior creates a firm and a case
    firm_id = client.post(
        "/api/v1/firms",
        headers=_hdr(senior_token),
        json={"name": "Justice Chambers"},
    ).json()["firm_id"]

    case_res = client.post(
        "/api/v1/cases",
        headers=_hdr(senior_token),
        json={
            "firm_id": firm_id,
            "title": "Ramesh Verma vs. State of Telangana",
            "category": "Criminal Law",
            "client_name": "Ramesh Verma",
            "court_name": "High Court of Telangana",
            "case_number": "CRLP/4421/2026",
            "description": "Anticipatory bail petition arising out of FIR No. 118/2026 dated 12-11-2026.",
        },
    )
    assert case_res.status_code == 201
    case_id = case_res.json()["case_id"]
    assert len(case_res.json()["members"]) == 1

    # Outsider lawyer has no access
    assert client.get(f"/api/v1/cases/{case_id}", headers=_hdr(outsider_token)).status_code == 403

    # Assign junior lawyer to case
    assign = client.post(
        f"/api/v1/cases/{case_id}/members",
        headers=_hdr(senior_token),
        json={"email": "junior@case.in", "role": "junior_counsel", "access_status": "active"},
    )
    assert assign.status_code == 201
    assert len(assign.json()["members"]) == 2

    # Module 7: Upload FIR text doc & confidential DOCX
    fir_upload = client.post(
        f"/api/v1/documents/case/{case_id}/upload",
        headers=_hdr(senior_token),
        data={"doc_type": "FIR"},
        files={
            "file": (
                "fir_118_2026.txt",
                (
                    b"Complainant: Suresh Babu\n"
                    b"Accused: Ramesh Verma\n"
                    b"On 10-11-2026, a dispute occurred regarding commercial invoice payment. "
                    b"FIR was registered on 12-11-2026 under BNS cheating provisions and arrest is apprehended."
                ),
                "text/plain",
            )
        },
    )
    assert fir_upload.status_code == 201
    fir_doc = fir_upload.json()
    assert fir_doc["status"] == "ocr_completed"
    assert fir_doc["ocr_engine"] == "plain_text"
    assert "Ramesh Verma" in fir_doc["extracted_text"]

    secret_docx = _make_docx_bytes(
        [
            "CONFIDENTIAL CLIENT STRATEGY MEMO",
            "On 14-11-2026, client Ramesh Verma provided bank transfer receipts proving payment.",
        ]
    )
    docx_upload = client.post(
        f"/api/v1/documents/case/{case_id}/upload",
        headers=_hdr(senior_token),
        data={"doc_type": "Statement"},
        files={
            "file": (
                "confidential_strategy.docx",
                secret_docx,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert docx_upload.status_code == 201
    secret_doc_id = docx_upload.json()["document_id"]
    assert docx_upload.json()["ocr_engine"] == "python_docx"

    # Restrict junior lawyer from viewing confidential_strategy.docx
    acl_res = client.put(
        f"/api/v1/documents/{secret_doc_id}/permissions",
        headers=_hdr(senior_token),
        json={
            "user_id": junior_id,
            "can_view": False,
            "can_download": False,
            "can_edit": False,
            "can_share": False,
        },
    )
    assert acl_res.status_code == 200

    # Junior sees only 1 document and gets 403 on the restricted document
    junior_docs = client.get(f"/api/v1/documents/case/{case_id}", headers=_hdr(junior_token)).json()
    assert len(junior_docs) == 1
    assert junior_docs[0]["file_name"] == "fir_118_2026.txt"
    assert client.get(f"/api/v1/documents/{secret_doc_id}", headers=_hdr(junior_token)).status_code == 403

    # Module 8: Case Understanding Agent respects per-document ACLs!
    junior_ai = client.post(
        f"/api/v1/agents/cases/{case_id}/understand",
        headers=_hdr(junior_token),
        json={"focus_instructions": "Identify bail issues and timeline."},
    )
    assert junior_ai.status_code == 201
    j_out = junior_ai.json()["parsed_output"]
    assert j_out["authorized_doc_count"] == 1
    assert j_out["authorized_doc_names"] == ["fir_118_2026.txt"]
    assert len(j_out["parties"]) >= 2
    assert len(j_out["timeline"]) >= 2
    assert any("Bail" in issue["legal_domain"] or "Criminal" in issue["legal_domain"] for issue in j_out["legal_issues"])

    # Senior sees all 2 documents in their AI run
    senior_ai = client.post(f"/api/v1/agents/cases/{case_id}/understand", headers=_hdr(senior_token))
    assert senior_ai.status_code == 201
    s_out = senior_ai.json()["parsed_output"]
    assert s_out["authorized_doc_count"] == 2
    assert set(s_out["authorized_doc_names"]) == {"fir_118_2026.txt", "confidential_strategy.docx"}

    # AI Run history logged in AI_RUNS
    runs = client.get(f"/api/v1/agents/cases/{case_id}/runs", headers=_hdr(senior_token)).json()
    assert len(runs) == 2
