"""End-to-end integration tests for Modules 9 (Legal Research), 10 (Evidence Mapping), and 11 (Similarity, Gap & Contradiction Analysis)."""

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
    db_file = tmp_path / "test_nyaya_m91011.db"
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


def test_modules_9_10_11_research_evidence_and_gap_contradiction(client: TestClient):
    senior_token = client.post(
        "/api/v1/auth/register",
        json={"name": "Senior Counsel", "email": "senior@m9.in", "password": "Password123!", "role": "senior"},
    ).json()["access_token"]
    junior_res = client.post(
        "/api/v1/auth/register",
        json={"name": "Junior Counsel", "email": "junior@m9.in", "password": "Password123!", "role": "junior"},
    ).json()
    junior_token = junior_res["access_token"]
    junior_id = junior_res["user"]["user_id"]

    # Create a prior similar case for similarity comparison
    prior_case = client.post(
        "/api/v1/cases",
        headers=_hdr(senior_token),
        json={
            "title": "Prior Bail & Commercial Cheating Matter",
            "category": "Criminal Law",
            "description": "Earlier anticipatory bail petition involving FIR cheating dispute and bank payment receipt.",
        },
    )
    assert prior_case.status_code == 201

    # Create active case
    case_id = client.post(
        "/api/v1/cases",
        headers=_hdr(senior_token),
        json={
            "title": "Vikram Rao vs. State of Telangana",
            "category": "Criminal Law",
            "client_name": "Vikram Rao",
            "court_name": "High Court of Telangana",
            "description": "Anticipatory bail for FIR alleging unpaid commercial invoice of Rs. 500000.",
        },
    ).json()["case_id"]

    # Assign junior
    assert (
        client.post(
            f"/api/v1/cases/{case_id}/members",
            headers=_hdr(senior_token),
            json={"email": "junior@m9.in", "role": "junior_counsel", "access_status": "active"},
        ).status_code
        == 201
    )

    # Upload 2 documents with conflicting amounts & payment status
    doc1 = client.post(
        f"/api/v1/documents/case/{case_id}/upload",
        headers=_hdr(senior_token),
        data={"doc_type": "FIR"},
        files={
            "file": (
                "fir_copy.txt",
                b"FIR dated 10-11-2026 alleges cheating and unpaid invoice of Rs. 500000 with apprehension of arrest.",
                "text/plain",
            )
        },
    ).json()

    doc2 = client.post(
        f"/api/v1/documents/case/{case_id}/upload",
        headers=_hdr(senior_token),
        data={"doc_type": "Evidence"},
        files={
            "file": (
                "bank_receipt.txt",
                b"Bank transfer receipt dated 15-11-2026 shows settled payment of Rs. 450000 to complainant.",
                "text/plain",
            )
        },
    ).json()

    # Restrict doc2 from junior lawyer
    assert (
        client.put(
            f"/api/v1/documents/{doc2['document_id']}/permissions",
            headers=_hdr(senior_token),
            json={"user_id": junior_id, "can_view": False, "can_download": False, "can_edit": False, "can_share": False},
        ).status_code
        == 200
    )

    # Module 10: Evidence Register CRUD & ACL isolation
    ev1 = client.post(
        f"/api/v1/evidence/case/{case_id}",
        headers=_hdr(senior_token),
        json={
            "document_id": doc1["document_id"],
            "title": "Certified FIR Copy",
            "evidence_type": "Official Police Record",
            "description": "FIR alleging cheating",
            "linked_fact": "FIR filed on 10-11-2026",
            "linked_issue": "Anticipatory bail entitlement",
            "strength": "strong",
        },
    )
    assert ev1.status_code == 201

    ev2 = client.post(
        f"/api/v1/evidence/case/{case_id}",
        headers=_hdr(senior_token),
        json={
            "document_id": doc2["document_id"],
            "title": "Confidential Bank Receipt",
            "evidence_type": "Financial Record",
            "description": "Shows Rs. 450000 paid",
            "strength": "strong",
        },
    )
    assert ev2.status_code == 201

    # Junior must only see ev1 (ev2 is linked to restricted doc2)
    junior_ev = client.get(f"/api/v1/evidence/case/{case_id}", headers=_hdr(junior_token)).json()
    assert len(junior_ev) == 1
    assert junior_ev[0]["title"] == "Certified FIR Copy"

    # Senior verifies ev1
    upd_ev = client.patch(
        f"/api/v1/evidence/{ev1.json()['evidence_id']}",
        headers=_hdr(senior_token),
        json={"status": "verified"},
    )
    assert upd_ev.status_code == 200
    assert upd_ev.json()["status"] == "verified"

    # Run full orchestrated pipeline M8 -> M9 -> M10 -> M11 as Senior
    pipe = client.post(f"/api/v1/agents/cases/{case_id}/run-pipeline", headers=_hdr(senior_token))
    assert pipe.status_code == 201
    runs = pipe.json()
    assert [r["agent"] for r in runs] == [
        "case_understanding",
        "legal_research",
        "evidence_mapping",
        "gap_contradiction",
    ]

    # Verify Module 9 output
    m9_out = runs[1]["parsed_output"]
    assert len(m9_out["applicable_laws"]) >= 2
    assert len(m9_out["precedents"]) >= 2

    # Verify Module 10 output
    m10_out = runs[2]["parsed_output"]
    assert m10_out["authorized_doc_count"] == 2
    assert len(m10_out["evidence_matrix"]) == 2

    # Verify Module 11 output (similar workspace case + contradictions across doc1 & doc2)
    m11_out = runs[3]["parsed_output"]
    assert m11_out["authorized_doc_count"] == 2
    assert any(s["source"] == "workspace_case" for s in m11_out["similar_cases"])
    topics = {c["topic"] for c in m11_out["contradictions"]}
    assert "Disputed Monetary Amount" in topics
    assert "Payment vs. Non-Payment Claim" in topics

    # Junior running Module 11 sees ONLY doc1 (no cross-doc leak from restricted doc2!)
    j_m11 = client.post(f"/api/v1/agents/cases/{case_id}/gap-analysis", headers=_hdr(junior_token))
    assert j_m11.status_code == 201
    assert j_m11.json()["parsed_output"]["authorized_doc_count"] == 1
    assert j_m11.json()["parsed_output"]["contradictions"] == []
