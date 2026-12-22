"""End-to-end integration tests for Module 15 (Multilingual AI, Audit Export, AI Run Monitor) and Module 16 (New Lawyer Onboarding)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.permissions import Role
from app.core.rate_limit import clear_rate_limits
from app.core.security import hash_password
from app.db.models import User
from app.db.session import Base, get_db
from app.main import create_app
from app.services.otp_delivery import clear_otp_outbox, get_last_dispatched_otp_for_test


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_nyaya_m1516.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("OTP_DELIVERY_CHANNEL", "dev_sink")
    monkeypatch.setenv("BREVO_API_KEY", "")
    monkeypatch.setenv("OTP_PEPPER", "test-only-otp-pepper-at-least-32-chars-long-001")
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


def test_modules_15_and_16_multilingual_audit_and_onboarding(client: TestClient):
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@nyayaveda.in", "password": "Admin@1234"},
    ).json()["access_token"]

    # Module 15: Multilingual Detect & Translate
    det = client.post("/api/v1/multilingual/detect", json={"text": "अग्रिम जमानत याचिका"})
    assert det.status_code == 200
    assert det.json()["detected_language"] == "Hindi"

    senior_token = client.post(
        "/api/v1/auth/register",
        json={"name": "Senior Advocate", "email": "senior@m16.in", "password": "Password123!", "role": "senior"},
    ).json()["access_token"]

    tr = client.post(
        "/api/v1/multilingual/translate",
        headers=_hdr(senior_token),
        json={
            "text": "The accused filed an anticipatory bail petition in High Court.",
            "target_language": "Telugu",
        },
    )
    assert tr.status_code == 200
    assert "బెయిల్" in tr.json()["translated_text"]

    # Verify Senior Advocate & create a law firm for auto-linking
    prof = client.put(
        "/api/v1/lawyers/profile",
        headers=_hdr(senior_token),
        json={
            "bar_council": "Bar Council of Telangana",
            "enrollment_no": "TS/500/2012",
            "specialization": "Criminal Law",
            "jurisdiction": "High Court of Telangana",
            "location": "Hyderabad",
            "experience_years": 14,
        },
    ).json()
    client.post(
        "/api/v1/lawyers/profile/document",
        headers=_hdr(senior_token),
        files={"file": ("senior_sanad.pdf", b"%PDF-1.4 senior", "application/pdf")},
    )
    client.patch(
        f"/api/v1/admin/lawyers/{prof['lawyer_id']}/verify",
        headers=_hdr(admin_token),
        json={"verification_status": "verified"},
    )
    client.post(
        "/api/v1/firms",
        headers=_hdr(senior_token),
        json={"name": "Telangana Criminal Chambers", "city": "Hyderabad"},
    )

    # Module 16: New/Unlisted Junior Lawyer Onboarding
    junior_token = client.post(
        "/api/v1/auth/register",
        json={"name": "New Junior", "email": "newjunior@m16.in", "password": "Password123!", "role": "junior"},
    ).json()["access_token"]

    req = client.post(
        "/api/v1/onboarding/request",
        headers=_hdr(junior_token),
        json={
            "enrollment_no": "TS/NEW/2026",
            "bar_council": "Bar Council of Telangana",
            "specialization": "Criminal Law",
            "location": "Hyderabad",
            "senior_identifier": "TS/500/2012",
        },
    )
    assert req.status_code == 201
    ob = req.json()
    ob_id = ob["onboarding_id"]
    assert ob["dev_otp_preview"] is None
    otp = get_last_dispatched_otp_for_test(onboarding_id=ob_id, senior_email="senior@m16.in")
    assert otp is not None and len(otp) == 6
    assert ob["otp_status"] == "pending_otp"
    assert ob["linked_status"] == "unlinked"

    # Upload onboarding certificate -> AI verification passes
    doc_up = client.post(
        f"/api/v1/onboarding/{ob_id}/document",
        headers=_hdr(junior_token),
        files={"file": ("junior_cert.txt", b"Bar Council Certificate Enrollment TS/NEW/2026", "text/plain")},
    )
    assert doc_up.status_code == 200
    assert doc_up.json()["ai_verification_status"] == "ai_verified"

    # Junior cannot self-verify OTP (403)
    assert (
        client.post(
            f"/api/v1/onboarding/{ob_id}/senior-verify-otp",
            headers=_hdr(junior_token),
            json={"otp": otp, "approve": True},
        ).status_code
        == 403
    )

    # Wrong OTP rejected (400)
    assert (
        client.post(
            f"/api/v1/onboarding/{ob_id}/senior-verify-otp",
            headers=_hdr(senior_token),
            json={"otp": "000000", "approve": True},
        ).status_code
        == 400
    )

    # Senior verifies with valid OTP -> approved, linked, LawyerProfile verified, and added to Firm!
    ok = client.post(
        f"/api/v1/onboarding/{ob_id}/senior-verify-otp",
        headers=_hdr(senior_token),
        json={"otp": otp, "approve": True},
    )
    assert ok.status_code == 200
    assert ok.json()["otp_status"] == "otp_verified"
    assert ok.json()["approval_status"] == "approved"
    assert ok.json()["linked_status"] == "linked"

    # Junior profile is now verified & listed
    j_prof = client.get("/api/v1/lawyers/profile/me", headers=_hdr(junior_token))
    assert j_prof.status_code == 200
    assert j_prof.json()["verification_status"] == "verified"

    # Junior is automatically linked to Senior's firm
    j_firms = client.get("/api/v1/firms/my", headers=_hdr(junior_token)).json()
    assert len(j_firms) == 1
    assert j_firms[0]["name"] == "Telangana Criminal Chambers"

    # Module 15 Admin oversight endpoints: audit export CSV, AI runs, onboarding list
    csv_res = client.get("/api/v1/admin/audit-logs/export", headers=_hdr(admin_token))
    assert csv_res.status_code == 200
    assert "ONBOARDING_OTP_VERIFIED" in csv_res.text
    assert client.get("/api/v1/admin/ai-runs", headers=_hdr(admin_token)).status_code == 200
    assert len(client.get("/api/v1/admin/onboarding", headers=_hdr(admin_token)).json()) == 1
