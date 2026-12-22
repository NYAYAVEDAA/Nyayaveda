"""Comprehensive security hardening regression tests covering OTP, verification, RBAC, IDOR, encryption, privacy, and audit trails."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.agents.llm_helper import call_openrouter_json
from app.core.audit import record_audit
from app.core.config import Settings, get_settings, validate_runtime_security
from app.core.encryption import ENC_BYTES_PREFIX, ENC_TEXT_PREFIX
from app.core.permissions import Role
from app.core.rate_limit import clear_rate_limits
from app.core.security import hash_password
from app.db.models import (
    AIDraft,
    AuditLog,
    CaseReport,
    Document,
    DocumentEmbedding,
    LawyerOnboarding,
    Note,
    User,
)
from app.db.session import Base, get_db
from app.main import create_app
from app.services.otp_delivery import clear_otp_outbox, get_last_dispatched_otp_for_test


@pytest.fixture()
def sec_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_security.db"
    storage_dir = tmp_path / "storage"
    fernet_key = Fernet.generate_key().decode("ascii")

    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("DATA_ENCRYPTION_KEY", fernet_key)
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-super-strong-jwt-secret-key-at-least-32-chars")
    monkeypatch.setenv("OTP_PEPPER", "test-only-otp-pepper-at-least-32-chars-long-002")
    monkeypatch.setenv("OTP_DELIVERY_CHANNEL", "dev_sink")
    monkeypatch.setenv("BREVO_API_KEY", "")
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("ALLOW_DEV_OTP_PREVIEW", "false")
    monkeypatch.setenv("OTP_MAX_ATTEMPTS", "3")
    monkeypatch.setenv("OTP_REQUEST_RATE_LIMIT_PER_HOUR", "4")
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
                name="Security Admin",
                email="admin@nyayaveda.in",
                password_hash=hash_password("StrongAdmin#99"),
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
        yield client, TestingSessionLocal, storage_dir

    clear_rate_limits()
    clear_otp_outbox()
    get_settings.cache_clear()


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client: TestClient, *, name: str, email: str, role: str, password: str = "StrongPass#123") -> dict:
    resp = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": password, "role": role},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _create_verified_senior(client: TestClient, admin_token: str, *, email: str, enrollment: str, firm_name: str):
    senior = _register(client, name=f"Senior {enrollment}", email=email, role="senior")
    stoken = senior["access_token"]
    prof = client.put(
        "/api/v1/lawyers/profile",
        headers=_hdr(stoken),
        json={
            "bar_council": "Bar Council of India",
            "enrollment_no": enrollment,
            "specialization": "Criminal & Constitutional",
            "jurisdiction": "Supreme Court",
            "location": "New Delhi",
            "experience_years": 15,
        },
    ).json()
    up = client.post(
        "/api/v1/lawyers/profile/document",
        headers=_hdr(stoken),
        files={"file": ("sanad.pdf", b"%PDF-1.4 Bar Council Sanad SECRET_SERIAL_9911", "application/pdf")},
    )
    assert up.status_code == 200
    dec = client.patch(
        f"/api/v1/admin/lawyers/{prof['lawyer_id']}/verify",
        headers=_hdr(admin_token),
        json={"verification_status": "verified", "verification_notes": "Verified against Bar roll"},
    )
    assert dec.status_code == 200
    firm = client.post(
        "/api/v1/firms",
        headers=_hdr(stoken),
        json={"name": firm_name, "city": "Delhi"},
    ).json()
    return senior, prof, firm


def test_otp_exposure_expiration_reuse_and_bruteforce_lockout(sec_env):
    client, SessionLocal, _ = sec_env
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@nyayaveda.in", "password": "StrongAdmin#99"},
    ).json()["access_token"]

    senior, _prof, _firm = _create_verified_senior(
        client, admin_token, email="senior.otp@firm.in", enrollment="DL/101/2010", firm_name="Delhi Senior Chambers"
    )
    junior = _register(client, name="Junior Applicant", email="junior.otp@firm.in", role="junior")

    # 1. Applicant submission never leaks dev_otp_preview; OTP sent only to senior outbox
    req = client.post(
        "/api/v1/onboarding/request",
        headers=_hdr(junior["access_token"]),
        json={
            "enrollment_no": "DL/NEW/2026",
            "bar_council": "Bar Council of Delhi",
            "specialization": "Litigation",
            "location": "Delhi",
            "senior_identifier": "DL/101/2010",
        },
    )
    assert req.status_code == 201
    ob = req.json()
    ob_id = ob["onboarding_id"]
    assert ob["dev_otp_preview"] is None

    my_list = client.get("/api/v1/onboarding/my", headers=_hdr(junior["access_token"])).json()
    assert my_list[0]["dev_otp_preview"] is None
    senior_list = client.get("/api/v1/onboarding/senior/requests", headers=_hdr(senior["access_token"])).json()
    assert senior_list[0]["dev_otp_preview"] is None

    otp1 = get_last_dispatched_otp_for_test(onboarding_id=ob_id, senior_email="senior.otp@firm.in")
    assert otp1 is not None and len(otp1) == 6

    # Upload an unreadable/binary dummy PNG (>100 bytes) -> MUST become pending_manual_review, NOT ai_verified
    bad_ocr_up = client.post(
        f"/api/v1/onboarding/{ob_id}/document",
        headers=_hdr(junior["access_token"]),
        files={"file": ("blurry_scan.png", b"\x89PNG\r\n\x1a\n" + b"X" * 300, "image/png")},
    )
    assert bad_ocr_up.status_code == 200
    assert bad_ocr_up.json()["ai_verification_status"] == "pending_manual_review"

    # Audit logs & error messages must never expose the plaintext OTP
    with SessionLocal() as db:
        logs = db.scalars(select(AuditLog)).all()
        assert all(otp1 not in (l.details or "") for l in logs)

    # 2. Brute-force protection locks after OTP_MAX_ATTEMPTS=3 wrong guesses
    for attempt in range(2):
        bad = client.post(
            f"/api/v1/onboarding/{ob_id}/senior-verify-otp",
            headers=_hdr(senior["access_token"]),
            json={"otp": "999999", "approve": True},
        )
        assert bad.status_code == 400
    locked = client.post(
        f"/api/v1/onboarding/{ob_id}/senior-verify-otp",
        headers=_hdr(senior["access_token"]),
        json={"otp": "999999", "approve": True},
    )
    assert locked.status_code == 429

    # Even the previously valid OTP is now locked/invalidated
    blocked_valid = client.post(
        f"/api/v1/onboarding/{ob_id}/senior-verify-otp",
        headers=_hdr(senior["access_token"]),
        json={"otp": otp1, "approve": True},
    )
    assert blocked_valid.status_code == 429

    # 3. Expiration test on a second onboarding request (distinct applicant)
    junior_exp = _register(client, name="Junior Exp", email="junior.exp@firm.in", role="junior")
    req2 = client.post(
        "/api/v1/onboarding/request",
        headers=_hdr(junior_exp["access_token"]),
        json={
            "enrollment_no": "DL/EXP/2026",
            "bar_council": "Bar Council of Delhi",
            "specialization": "Litigation",
            "location": "Delhi",
            "senior_identifier": "DL/101/2010",
        },
    )
    assert req2.status_code == 201
    ob2_id = req2.json()["onboarding_id"]
    otp2 = get_last_dispatched_otp_for_test(onboarding_id=ob2_id, senior_email="senior.otp@firm.in")
    client.post(
        f"/api/v1/onboarding/{ob2_id}/document",
        headers=_hdr(junior_exp["access_token"]),
        files={"file": ("sanad.txt", b"Bar Council Certificate Enrollment DL/EXP/2026", "text/plain")},
    )
    with SessionLocal() as db:
        rec2 = db.get(LawyerOnboarding, ob2_id)
        rec2.otp_expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    exp_res = client.post(
        f"/api/v1/onboarding/{ob2_id}/senior-verify-otp",
        headers=_hdr(senior["access_token"]),
        json={"otp": otp2, "approve": True},
    )
    assert exp_res.status_code == 400
    assert "expired" in exp_res.json()["detail"].lower()

    # 4. Single-use test: valid onboarding #3 cannot replay OTP
    junior_ok = _register(client, name="Junior OK", email="junior.ok@firm.in", role="junior")
    req3 = client.post(
        "/api/v1/onboarding/request",
        headers=_hdr(junior_ok["access_token"]),
        json={
            "enrollment_no": "DL/OK/2026",
            "bar_council": "Bar Council of Delhi",
            "specialization": "Litigation",
            "location": "Delhi",
            "senior_identifier": "DL/101/2010",
        },
    )
    assert req3.status_code == 201
    ob3_id = req3.json()["onboarding_id"]
    otp3 = get_last_dispatched_otp_for_test(onboarding_id=ob3_id, senior_email="senior.otp@firm.in")
    client.post(
        f"/api/v1/onboarding/{ob3_id}/document",
        headers=_hdr(junior_ok["access_token"]),
        files={"file": ("sanad.txt", b"Bar Council Certificate Enrollment DL/OK/2026", "text/plain")},
    )
    ok_res = client.post(
        f"/api/v1/onboarding/{ob3_id}/senior-verify-otp",
        headers=_hdr(senior["access_token"]),
        json={"otp": otp3, "approve": True},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["linked_status"] == "linked"

    replay = client.post(
        f"/api/v1/onboarding/{ob3_id}/senior-verify-otp",
        headers=_hdr(senior["access_token"]),
        json={"otp": otp3, "approve": True},
    )
    assert replay.status_code == 400

    # 5. Request rate limit kicks in after OTP_REQUEST_RATE_LIMIT_PER_HOUR=4 requests
    for i in range(3):
        resp_i = client.post(
            "/api/v1/onboarding/request",
            headers=_hdr(junior["access_token"]),
            json={
                "enrollment_no": f"DL/RATE{i}/2026",
                "bar_council": "Bar Council of Delhi",
                "specialization": "Litigation",
                "location": "Delhi",
                "senior_identifier": "DL/101/2010",
            },
        )
        assert resp_i.status_code == 409
    req5 = client.post(
        "/api/v1/onboarding/request",
        headers=_hdr(junior["access_token"]),
        json={
            "enrollment_no": "DL/RATE5/2026",
            "bar_council": "Bar Council of Delhi",
            "specialization": "Litigation",
            "location": "Delhi",
            "senior_identifier": "DL/101/2010",
        },
    )
    assert req5.status_code == 429


def test_rbac_privilege_escalation_lawyer_verification_and_jwt_revocation(sec_env):
    client, SessionLocal, _ = sec_env
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@nyayaveda.in", "password": "StrongAdmin#99"},
    ).json()["access_token"]

    # Cannot self-register as admin
    esc = client.post(
        "/api/v1/auth/register",
        json={"name": "Fake Admin", "email": "evil@nyaya.in", "password": "Password123!", "role": "admin"},
    )
    assert esc.status_code == 422

    public_user = _register(client, name="Citizen", email="citizen@nyaya.in", role="public_user")
    advocate = _register(client, name="Advocate", email="adv@nyaya.in", role="advocate")

    # Public user forbidden from lawyer & admin endpoints
    assert client.get("/api/v1/cases", headers=_hdr(public_user["access_token"])).status_code == 403
    assert client.get("/api/v1/admin/users", headers=_hdr(public_user["access_token"])).status_code == 403

    # Advocate creates profile without document -> cannot be verified even by admin (400),
    # and advocate cannot verify self (403)
    prof = client.put(
        "/api/v1/lawyers/profile",
        headers=_hdr(advocate["access_token"]),
        json={
            "bar_council": "Bar Council of Maharashtra",
            "enrollment_no": "MH/777/2018",
            "specialization": "Civil",
            "jurisdiction": "Bombay High Court",
            "location": "Mumbai",
            "experience_years": 6,
        },
    ).json()
    assert (
        client.patch(
            f"/api/v1/admin/lawyers/{prof['lawyer_id']}/verify",
            headers=_hdr(advocate["access_token"]),
            json={"verification_status": "verified"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/admin/lawyers/{prof['lawyer_id']}/verify",
            headers=_hdr(admin_token),
            json={"verification_status": "verified"},
        ).status_code
        == 400
    )

    # JWT revocation on password change & logout
    adv_token1 = advocate["access_token"]
    chg = client.post(
        "/api/v1/auth/change-password",
        headers=_hdr(adv_token1),
        json={"current_password": "StrongPass#123", "new_password": "EvenStronger#456"},
    )
    assert chg.status_code == 204
    # Old token immediately rejected (401)
    assert client.get("/api/v1/auth/me", headers=_hdr(adv_token1)).status_code == 401

    adv_token2 = client.post(
        "/api/v1/auth/login",
        json={"email": "adv@nyaya.in", "password": "EvenStronger#456"},
    ).json()["access_token"]
    assert client.get("/api/v1/auth/me", headers=_hdr(adv_token2)).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=_hdr(adv_token2)).status_code == 204
    assert client.get("/api/v1/auth/me", headers=_hdr(adv_token2)).status_code == 401

    # Production runtime validator must reject insecure production settings
    with pytest.raises(RuntimeError):
        validate_runtime_security(
            Settings(ENVIRONMENT="production", DATA_ENCRYPTION_KEY="", OTP_DELIVERY_CHANNEL="dev_sink")
        )


def test_cross_firm_senior_junior_acls_encryption_ai_idor_and_privacy(sec_env, monkeypatch: pytest.MonkeyPatch):
    client, SessionLocal, _storage_dir = sec_env
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@nyayaveda.in", "password": "StrongAdmin#99"},
    ).json()["access_token"]

    senior_a, _pa, firm_a = _create_verified_senior(
        client, admin_token, email="senior.a@firm.in", enrollment="KA/100/2010", firm_name="Firm Alpha"
    )
    senior_b, _pb, _firm_b = _create_verified_senior(
        client, admin_token, email="senior.b@firm.in", enrollment="TN/200/2011", firm_name="Firm Beta"
    )
    junior_a = _register(client, name="Junior Alpha", email="junior.a@firm.in", role="junior")

    fm_add = client.post(
        f"/api/v1/firms/{firm_a['firm_id']}/members",
        headers=_hdr(senior_a["access_token"]),
        json={"email": "junior.a@firm.in", "role_in_firm": "junior_advocate"},
    )
    assert fm_add.status_code in {200, 201}, fm_add.text

    # Firm A Senior creates a confidential case and assigns Junior A as active member
    case_a = client.post(
        "/api/v1/cases",
        headers=_hdr(senior_a["access_token"]),
        json={
            "firm_id": firm_a["firm_id"],
            "title": "Alpha Confidential Fraud Matter",
            "category": "Criminal",
            "description": "Confidential investigation",
            "client_name": "Confidential Client",
        },
    ).json()
    case_id = case_a["case_id"]
    cm_add = client.post(
        f"/api/v1/cases/{case_id}/members",
        headers=_hdr(senior_a["access_token"]),
        json={"email": "junior.a@firm.in", "role": "junior_counsel", "access_status": "active"},
    )
    assert cm_add.status_code in {200, 201}, cm_add.text

    # Upload secret & shared docs
    secret_marker = "SECRET_STASH_X9988_CONFIDENTIAL"
    doc_secret = client.post(
        f"/api/v1/documents/case/{case_id}/upload",
        headers=_hdr(senior_a["access_token"]),
        data={"doc_type": "Confidential Memo"},
        files={"file": ("secret_memo.txt", secret_marker.encode("utf-8"), "text/plain")},
    ).json()
    doc_public = client.post(
        f"/api/v1/documents/case/{case_id}/upload",
        headers=_hdr(senior_a["access_token"]),
        data={"doc_type": "Public FIR"},
        files={"file": ("fir.txt", b"Public FIR record 2026/01.", "text/plain")},
    ).json()

    # Restrict secret_memo from Junior Alpha
    perm_res = client.put(
        f"/api/v1/documents/{doc_secret['document_id']}/permissions",
        headers=_hdr(senior_a["access_token"]),
        json={
            "user_id": junior_a["user"]["user_id"],
            "can_view": False,
            "can_download": False,
            "can_edit": False,
            "can_share": False,
        },
    )
    assert perm_res.status_code == 200

    # Create Senior private note
    private_note = client.post(
        f"/api/v1/notes/case/{case_id}",
        headers=_hdr(senior_a["access_token"]),
        json={
            "title": "Senior Strategy Secret",
            "note_text": "SENIOR_ONLY_STRATEGY_DO_NOT_DISCLOSE",
            "visibility": "private",
        },
    ).json()

    # Senior runs AI Understanding, Draft & Case Report referencing secret_memo
    assert client.post(
        f"/api/v1/agents/cases/{case_id}/understand",
        headers=_hdr(senior_a["access_token"]),
        json={},
    ).status_code == 201
    rep_res = client.post(
        f"/api/v1/reports/cases/{case_id}/generate",
        headers=_hdr(senior_a["access_token"]),
    )
    assert rep_res.status_code == 201
    report_id = rep_res.json()["report_id"]

    # Restrict Junior Alpha on case level or verify draft & AI run IDOR
    # First check: Junior Alpha sees public FIR, CANNOT view/download secret_memo or Senior's private note
    assert (
        client.get(f"/api/v1/documents/{doc_public['document_id']}", headers=_hdr(junior_a["access_token"])).status_code
        == 200
    )
    assert (
        client.get(f"/api/v1/documents/{doc_secret['document_id']}", headers=_hdr(junior_a["access_token"])).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/documents/{doc_secret['document_id']}/download",
            headers=_hdr(junior_a["access_token"]),
        ).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/notes/{private_note['note_id']}", headers=_hdr(junior_a["access_token"])).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/notes/{private_note['note_id']}/download",
            headers=_hdr(junior_a["access_token"]),
        ).status_code
        == 403
    )

    # Junior CANNOT retrieve Senior's AI runs or Case Reports built using secret_memo!
    junior_runs = client.get(
        f"/api/v1/agents/cases/{case_id}/runs", headers=_hdr(junior_a["access_token"])
    ).json()
    assert junior_runs == []

    junior_reports = client.get(
        f"/api/v1/reports/cases/{case_id}", headers=_hdr(junior_a["access_token"])
    ).json()
    assert junior_reports == []
    assert (
        client.get(
            f"/api/v1/reports/{report_id}/export?format=pdf",
            headers=_hdr(junior_a["access_token"]),
        ).status_code
        == 403
    )

    # Junior RAG query CANNOT retrieve secret_marker or private note
    rag = client.post(
        f"/api/v1/rag/cases/{case_id}/query",
        headers=_hdr(junior_a["access_token"]),
        json={"query": "SECRET_STASH_X9988_CONFIDENTIAL SENIOR_ONLY_STRATEGY_DO_NOT_DISCLOSE", "top_k": 5},
    )
    assert rag.status_code == 200
    assert secret_marker not in rag.json()["answer"]
    assert "SENIOR_ONLY_STRATEGY" not in rag.json()["answer"]

    # Cross-firm user (Senior B) gets 403 on Firm A case, docs, notes, RAG, runs, reports
    assert client.get(f"/api/v1/cases/{case_id}", headers=_hdr(senior_b["access_token"])).status_code == 403
    assert (
        client.get(f"/api/v1/documents/{doc_public['document_id']}/download", headers=_hdr(senior_b["access_token"])).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/rag/cases/{case_id}/query",
            headers=_hdr(senior_b["access_token"]),
            json={"query": "FIR", "top_k": 3},
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/reports/{report_id}/export?format=pdf",
            headers=_hdr(senior_b["access_token"]),
        ).status_code
        == 403
    )

    # Encryption at rest verification on disk & DB
    with SessionLocal() as db:
        db_doc = db.get(Document, doc_secret["document_id"])
        disk_raw = Path(db_doc.file_path).read_bytes()
        assert disk_raw.startswith(ENC_BYTES_PREFIX)
        assert secret_marker.encode("utf-8") not in disk_raw
        assert db_doc.extracted_text.startswith(ENC_TEXT_PREFIX)
        assert secret_marker not in db_doc.extracted_text

        db_note = db.get(Note, private_note["note_id"])
        assert db_note.note_text.startswith(ENC_TEXT_PREFIX)
        assert "SENIOR_ONLY_STRATEGY" not in db_note.note_text

        # Embeddings stored encrypted too
        client.post(
            f"/api/v1/rag/cases/{case_id}/query",
            headers=_hdr(senior_a["access_token"]),
            json={"query": "SECRET_STASH_X9988_CONFIDENTIAL", "top_k": 3},
        )
        embs = db.scalars(
            select(DocumentEmbedding).where(DocumentEmbedding.document_id == doc_secret["document_id"])
        ).all()
        assert len(embs) >= 1
        assert embs[0].chunk_text.startswith(ENC_TEXT_PREFIX)
        assert secret_marker not in embs[0].chunk_text

    # Authorized Senior download decrypts file transparently
    dl = client.get(
        f"/api/v1/documents/{doc_secret['document_id']}/download",
        headers=_hdr(senior_a["access_token"]),
    )
    assert dl.status_code == 200
    assert dl.content == secret_marker.encode("utf-8")

    # External LLM privacy & PII redaction check
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key-not-used")
    monkeypatch.setenv("ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS", "false")
    get_settings.cache_clear()
    called_urls: list[str] = []

    def _fail_if_called(*args, **kwargs):
        called_urls.append(str(kwargs.get("json")))
        raise AssertionError("External LLM should not be invoked when confidential docs blocked!")

    monkeypatch.setattr("app.agents.llm_helper.httpx.post", _fail_if_called)
    assert call_openrouter_json(system_prompt="sys", user_prompt="secret legal doc", confidential=True) is None
    assert called_urls == []

    # When enabled explicitly, PII is redacted before transmission
    monkeypatch.setenv("ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS", "true")
    monkeypatch.setenv("REDACT_PII_FOR_EXTERNAL_LLM", "true")
    get_settings.cache_clear()

    class _FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": '{"ok": true}'}}]}

    def _capture_post(url, **kwargs):
        called_urls.append(kwargs["json"]["messages"][1]["content"])
        return _FakeResp()

    monkeypatch.setattr("app.agents.llm_helper.httpx.post", _capture_post)
    res_llm = call_openrouter_json(
        system_prompt="sys",
        user_prompt="Client PAN ABCDE1234F Aadhaar 1234 5678 9012 Phone 9876543210 Email foo@bar.in",
        confidential=True,
    )
    assert res_llm == {"ok": True}
    sent = called_urls[0]
    assert "ABCDE1234F" not in sent and "[REDACTED_PAN]" in sent
    assert "1234 5678 9012" not in sent and "[REDACTED_AADHAAR]" in sent
    assert "9876543210" not in sent and "[REDACTED_PHONE]" in sent
    assert "foo@bar.in" not in sent and "[REDACTED_EMAIL]" in sent

    # Audit sanitization + Secure deletion + Retention purge
    assert (
        client.delete(
            f"/api/v1/documents/{doc_secret['document_id']}",
            headers=_hdr(junior_a["access_token"]),
        ).status_code
        == 403
    )
    del_doc = client.delete(
        f"/api/v1/documents/{doc_secret['document_id']}",
        headers=_hdr(senior_a["access_token"]),
    )
    assert del_doc.status_code == 200
    assert (
        client.get(
            f"/api/v1/documents/{doc_secret['document_id']}",
            headers=_hdr(senior_a["access_token"]),
        ).status_code
        == 404
    )

    del_note = client.delete(
        f"/api/v1/notes/{private_note['note_id']}",
        headers=_hdr(senior_a["access_token"]),
    )
    assert del_note.status_code == 200

    with SessionLocal() as db:
        record_audit(
            db,
            user_id=senior_a["user"]["user_id"],
            action="SENSITIVE_KEY_TEST",
            details="password=PlainPassword123, otp=654321, token=jwt-xyz",
        )
        last_log = db.scalar(select(AuditLog).order_by(AuditLog.log_id.desc()))
        assert "PlainPassword123" not in (last_log.details or "")
        assert "654321" not in (last_log.details or "")
        assert "jwt-xyz" not in (last_log.details or "")

        # Seed old report for retention purge verification
        db.add(
            CaseReport(
                case_id=case_id,
                generated_by=senior_a["user"]["user_id"],
                analysis_summary="old",
                research_summary="old",
                evidence_summary="old",
                issue_summary="old",
                ai_insights="old",
                created_at=datetime.now(timezone.utc) - timedelta(days=400),
            )
        )
        db.commit()

    purge = client.post("/api/v1/admin/retention/purge", headers=_hdr(admin_token))
    assert purge.status_code == 200
    assert purge.json()["purged_old_reports"] >= 1


def test_brevo_otp_delivery_and_validation(sec_env, monkeypatch: pytest.MonkeyPatch):
    client, _SessionLocal, _ = sec_env
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@nyayaveda.in", "password": "StrongAdmin#99"},
    ).json()["access_token"]

    _create_verified_senior(
        client,
        admin_token,
        email="senior.brevo@firm.in",
        enrollment="KL/900/2012",
        firm_name="Kerala Chambers",
    )
    junior = _register(client, name="Junior Brevo", email="junior.brevo@firm.in", role="junior")

    # 1. Missing BREVO_API_KEY in brevo mode fails closed (503) and prod validator catches it
    with pytest.raises(RuntimeError):
        validate_runtime_security(
            Settings(
                ENVIRONMENT="production",
                JWT_SECRET_KEY="x" * 40,
                DATA_ENCRYPTION_KEY=Fernet.generate_key().decode("ascii"),
                OTP_DELIVERY_CHANNEL="brevo",
                BREVO_API_KEY="",
            )
        )

    monkeypatch.setenv("OTP_DELIVERY_CHANNEL", "brevo")
    monkeypatch.setenv("BREVO_API_KEY", "")
    get_settings.cache_clear()
    unconf = client.post(
        "/api/v1/onboarding/request",
        headers=_hdr(junior["access_token"]),
        json={
            "enrollment_no": "KL/NEW/2026",
            "bar_council": "Bar Council of Kerala",
            "specialization": "Writ",
            "location": "Kochi",
            "senior_identifier": "KL/900/2012",
        },
    )
    assert unconf.status_code == 503

    # 2. Valid Brevo API key dispatches exclusively to registered senior email via httpx
    sent_payloads: list[dict] = []

    class _BrevoResp:
        status_code = 201

    def _mock_brevo_post(url, *, headers, json, timeout):
        sent_payloads.append({"url": url, "headers": headers, "json": json})
        return _BrevoResp()

    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-test-placeholder-key")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "verified@nyayaveda.in")
    get_settings.cache_clear()
    monkeypatch.setattr("app.services.otp_delivery.httpx.post", _mock_brevo_post)

    # Fresh junior user so pending onboarding slot is clean
    junior2 = _register(client, name="Junior Brevo 2", email="junior2.brevo@firm.in", role="junior")
    res = client.post(
        "/api/v1/onboarding/request",
        headers=_hdr(junior2["access_token"]),
        json={
            "enrollment_no": "KL/OK/2026",
            "bar_council": "Bar Council of Kerala",
            "specialization": "Writ",
            "location": "Kochi",
            "senior_identifier": "KL/900/2012",
        },
    )
    assert res.status_code == 201
    assert res.json()["dev_otp_preview"] is None
    assert len(sent_payloads) == 1
    assert sent_payloads[0]["url"] == "https://api.brevo.com/v3/smtp/email"
    assert sent_payloads[0]["headers"]["api-key"] == "xkeysib-test-placeholder-key"
    assert sent_payloads[0]["json"]["sender"]["email"] == "verified@nyayaveda.in"
    assert sent_payloads[0]["json"]["to"][0]["email"] == "senior.brevo@firm.in"


def test_phase2_hmac_otp_resend_invalidation_uploads_firm_revocation_and_headers(sec_env):
    client, SessionLocal, _ = sec_env
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@nyayaveda.in", "password": "StrongAdmin#99"},
    ).json()["access_token"]

    senior, _sp, firm = _create_verified_senior(
        client, admin_token, email="senior.p2@firm.in", enrollment="MH/500/2010", firm_name="Phase2 Law Firm"
    )
    junior = _register(client, name="Junior P2", email="junior.p2@firm.in", role="junior")

    # 1. Verify HMAC-SHA256 + OTP_PEPPER storage & OTP resend invalidation
    req = client.post(
        "/api/v1/onboarding/request",
        headers=_hdr(junior["access_token"]),
        json={
            "enrollment_no": "MH/NEW/2026",
            "bar_council": "Bar Council of Maharashtra",
            "specialization": "Corporate",
            "location": "Mumbai",
            "senior_identifier": "MH/500/2010",
        },
    )
    assert req.status_code == 201
    assert req.headers.get("x-content-type-options") == "nosniff"
    assert req.headers.get("x-frame-options") == "DENY"
    assert req.headers.get("cache-control") == "no-store"

    ob_id = req.json()["onboarding_id"]
    first_otp = get_last_dispatched_otp_for_test(onboarding_id=ob_id, senior_email="senior.p2@firm.in")
    with SessionLocal() as db:
        rec = db.get(LawyerOnboarding, ob_id)
        assert rec.otp_hash is not None
        assert rec.otp_hash.startswith("hmac-sha256:")
        assert first_otp not in rec.otp_hash

    assert (
        client.post(
            f"/api/v1/onboarding/{ob_id}/document",
            headers=_hdr(junior["access_token"]),
            files={"file": ("sanad.txt", b"Bar Council Certificate Enrollment MH/NEW/2026", "text/plain")},
        ).status_code
        == 200
    )

    # Unauthorized user cannot trigger resend (403)
    assert (
        client.post(f"/api/v1/onboarding/{ob_id}/resend-otp", headers=_hdr(senior["access_token"])).status_code
        == 403
    )

    # Applicant resends OTP -> previous OTP is immediately invalidated
    resend = client.post(
        f"/api/v1/onboarding/{ob_id}/resend-otp",
        headers=_hdr(junior["access_token"]),
    )
    assert resend.status_code == 200
    assert resend.json()["dev_otp_preview"] is None
    second_otp = get_last_dispatched_otp_for_test(onboarding_id=ob_id, senior_email="senior.p2@firm.in")
    assert second_otp is not None and len(second_otp) == 6

    if first_otp != second_otp:
        stale = client.post(
            f"/api/v1/onboarding/{ob_id}/senior-verify-otp",
            headers=_hdr(senior["access_token"]),
            json={"otp": first_otp, "approve": True},
        )
        assert stale.status_code == 400

    ok = client.post(
        f"/api/v1/onboarding/{ob_id}/senior-verify-otp",
        headers=_hdr(senior["access_token"]),
        json={"otp": second_otp, "approve": True},
    )
    assert ok.status_code == 200
    assert ok.json()["linked_status"] == "linked"

    # Duplicate account linking after already linked is rejected (409)
    dup_req = client.post(
        "/api/v1/onboarding/request",
        headers=_hdr(junior["access_token"]),
        json={
            "enrollment_no": "MH/DUP/2026",
            "bar_council": "Bar Council of Maharashtra",
            "specialization": "Corporate",
            "location": "Mumbai",
            "senior_identifier": "MH/500/2010",
        },
    )
    assert dup_req.status_code == 409

    # 2. Unsafe file uploads rejected by magic-byte/content inspection
    case = client.post(
        "/api/v1/cases",
        headers=_hdr(senior["access_token"]),
        json={"firm_id": firm["firm_id"], "title": "Upload Validation Case", "category": "Corporate"},
    ).json()
    cid = case["case_id"]

    # Disguised Windows PE executable with .pdf extension -> 400
    assert (
        client.post(
            f"/api/v1/documents/case/{cid}/upload",
            headers=_hdr(senior["access_token"]),
            files={"file": ("evil.pdf", b"MZ\x90\x00ThisIsExecutable", "application/pdf")},
        ).status_code
        == 400
    )
    # SVG script payload disguised as .png -> 400
    assert (
        client.post(
            f"/api/v1/documents/case/{cid}/upload",
            headers=_hdr(senior["access_token"]),
            files={"file": ("xss.png", b"<svg onload=alert(1)></svg>", "image/png")},
        ).status_code
        == 400
    )
    # Path traversal filename or NUL byte in .txt -> 400
    assert (
        client.post(
            f"/api/v1/documents/case/{cid}/upload",
            headers=_hdr(senior["access_token"]),
            files={"file": ("../../etc/passwd.txt", b"safe text", "text/plain")},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/lawyers/profile/document",
            headers=_hdr(senior["access_token"]),
            files={"file": ("spoof.pdf", b"NOT_A_REAL_PDF_HEADER", "application/pdf")},
        ).status_code
        == 400
    )

    # 3. RAG query rejects client-injected extra retrieval filters (422)
    assert (
        client.post(
            f"/api/v1/rag/cases/{cid}/query",
            headers=_hdr(senior["access_token"]),
            json={"query": "search", "document_ids": [999], "case_id": 999},
        ).status_code
        == 422
    )

    # 4. Firm member removal immediately revokes access to firm's cases & docs
    assert (
        client.post(
            f"/api/v1/cases/{cid}/members",
            headers=_hdr(senior["access_token"]),
            json={"email": "junior.p2@firm.in", "role": "junior_counsel", "access_status": "active"},
        ).status_code
        == 201
    )
    assert client.get(f"/api/v1/cases/{cid}", headers=_hdr(junior["access_token"])).status_code == 200

    firms = client.get("/api/v1/firms/my", headers=_hdr(senior["access_token"])).json()
    junior_team_id = next(m["team_id"] for m in firms[0]["members"] if m["user_email"] == "junior.p2@firm.in")
    rem = client.delete(
        f"/api/v1/firms/{firm['firm_id']}/members/{junior_team_id}",
        headers=_hdr(senior["access_token"]),
    )
    assert rem.status_code == 200
    assert client.get(f"/api/v1/cases/{cid}", headers=_hdr(junior["access_token"])).status_code == 403

    # 5. Audit log immutability & production HTTPS/OTP_PEPPER validation
    assert client.delete("/api/v1/admin/audit-logs", headers=_hdr(admin_token)).status_code == 405
    with pytest.raises(RuntimeError):
        validate_runtime_security(
            Settings(
                ENVIRONMENT="production",
                JWT_SECRET_KEY="x" * 40,
                OTP_PEPPER="short",
                DATA_ENCRYPTION_KEY=Fernet.generate_key().decode("ascii"),
                OTP_DELIVERY_CHANNEL="brevo",
                BREVO_API_KEY="xkeysib-valid",
                BREVO_API_URL="http://insecure.brevo.local",
            )
        )
