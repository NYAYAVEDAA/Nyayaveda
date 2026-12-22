"""Automated Phase 10 test suite: Cookies, CSRF, Refresh Rotation/Replay, Sessions, Key Rotation, SSRF, Headers, Rate Limit & DPDP Compliance."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi import HTTPException
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings, validate_runtime_security
from app.core.encryption import decrypt_text, encrypt_text
from app.core.permissions import Role
from app.core.rate_limit import clear_rate_limits
from app.core.security import hash_password
from app.core.url_security import validate_external_url
from app.db.models import AuditLog, Note, Notification, User
from app.db.session import Base, get_db
from app.main import create_app


@pytest.fixture()
def p10_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_phase10_sec.db"
    storage_dir = tmp_path / "storage"
    key1 = Fernet.generate_key().decode()
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("OTP_DELIVERY_CHANNEL", "dev_sink")
    monkeypatch.setenv("BREVO_API_KEY", "")
    monkeypatch.setenv("DATA_ENCRYPTION_KEY", key1)
    monkeypatch.setenv("DATA_ENCRYPTION_PREVIOUS_KEYS", "")
    monkeypatch.setenv("COOKIE_AUTH_ENABLED", "true")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("CSRF_ENFORCE_FOR_COOKIES", "true")
    get_settings.cache_clear()
    clear_rate_limits()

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
                email="admin@p10.in",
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
        yield client, TestingSessionLocal, key1

    clear_rate_limits()
    get_settings.cache_clear()


def test_phase10_cookies_csrf_refresh_rotation_replay_and_sessions(p10_env):
    client, SessionLocal, _key1 = p10_env

    # 1. Weak password policy enforcement
    weak = client.post(
        "/api/v1/auth/register",
        json={"name": "Weak User", "email": "weak@p10.in", "password": "password123", "role": "public_user"},
    )
    assert weak.status_code == 422

    # 2. Register sets HttpOnly access/refresh cookies + non-HttpOnly CSRF cookie
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Cookie User", "email": "cookie@p10.in", "password": "StrongUser#123", "role": "advocate"},
    )
    assert reg.status_code == 201
    set_cookie_hdr = "; ".join(reg.headers.get_list("set-cookie"))
    assert "nyaya_access_token=" in set_cookie_hdr
    assert "HttpOnly" in set_cookie_hdr
    csrf_tok = client.cookies.get("nyaya_csrf_token")
    assert csrf_tok

    # Cookie-based GET succeeds cleanly
    assert client.get("/api/v1/auth/me").status_code == 200

    # Cookie-based state-changing POST without X-CSRF-Token is BLOCKED (403 Forbidden)
    csrf_fail = client.post(
        "/api/v1/cases",
        json={"title": "CSRF Attack Case", "category": "Civil Law"},
    )
    assert csrf_fail.status_code == 403

    # With matching X-CSRF-Token header, cookie-based POST succeeds!
    csrf_ok = client.post(
        "/api/v1/cases",
        headers={"X-CSRF-Token": csrf_tok},
        json={"title": "Legit Cookie Case", "category": "Civil Law"},
    )
    assert csrf_ok.status_code == 201

    # 3. Refresh token rotation & replay detection revoking ALL sessions!
    old_refresh = reg.json()["refresh_token"]
    r1 = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert r1.status_code == 200
    rotated_refresh = r1.json()["refresh_token"]
    assert rotated_refresh and rotated_refresh != old_refresh

    # Replaying old_refresh detects replay & revokes ALL sessions (even rotated_refresh becomes invalid!)
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert replay.status_code == 401
    after_replay = client.post("/api/v1/auth/refresh", json={"refresh_token": rotated_refresh})
    assert after_replay.status_code == 401

    # 4. Re-login, test suspicious new-IP login detection, session listing, revoke & logout-all
    client.cookies.clear()
    login_a = client.post(
        "/api/v1/auth/login",
        json={"email": "cookie@p10.in", "password": "StrongUser#123"},
    )
    assert login_a.status_code == 200
    tok_a = login_a.json()["access_token"]

    # Simulate second session from unseen X-Real/test client? TestClient uses host "testclient";
    # insert a prior session from 203.0.113.50 so next login triggers suspicious unseen-IP alert cleanly!
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == "cookie@p10.in").first()
        u.token_version = u.token_version
        from app.db.models import UserSession

        db.query(UserSession).filter(UserSession.user_id == u.user_id).update({"ip_address": "203.0.113.50"})
        db.commit()

    login_b = client.post(
        "/api/v1/auth/login",
        json={"email": "cookie@p10.in", "password": "StrongUser#123"},
    )
    assert login_b.status_code == 200
    tok_b = login_b.json()["access_token"]

    sessions = client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {tok_b}"}).json()
    assert any(s["is_suspicious"] for s in sessions)

    # Logout all devices invalidates tok_b immediately
    assert client.post("/api/v1/auth/logout-all", headers={"Authorization": f"Bearer {tok_b}"}).status_code == 204
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok_b}"}).status_code == 401

    with SessionLocal() as db:
        actions = {a.action for a in db.query(AuditLog).all()}
        assert {"CSRF_VALIDATION_FAILED", "REFRESH_TOKEN_REPLAY_DETECTED", "SUSPICIOUS_LOGIN_DETECTED"}.issubset(actions)


def test_phase10_key_rotation_ssrf_headers_limits_and_dpdp_compliance(p10_env, monkeypatch: pytest.MonkeyPatch):
    client, SessionLocal, key1 = p10_env
    key2 = Fernet.generate_key().decode()

    # 1. Security headers, X-Correlation-ID & /health/ready + Payload limit (413)
    h = client.get("/health/ready")
    assert h.status_code == 200 and h.json()["database"] is True
    assert h.headers.get("X-Correlation-ID")
    assert h.headers.get("Content-Security-Policy")
    assert h.headers.get("X-Frame-Options") == "DENY"

    oversized = client.post("/api/v1/auth/login", headers={"Content-Length": str(50 * 1024 * 1024)}, json={})
    assert oversized.status_code == 413

    # 2. SSRF Protection blocks localhost, loopback, link-local cloud metadata & private LAN IPs
    for unsafe_url in (
        "http://127.0.0.1:5432/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5:8080/internal",
        "http://localhost:6379",
        "file:///etc/passwd",
    ):
        with pytest.raises(HTTPException) as exc:
            validate_external_url(unsafe_url, require_https=False)
        assert exc.value.status_code == 400

    assert validate_external_url("https://api.brevo.com/v3/smtp/email", require_https=True).startswith("https://")

    # Production config fail-fast verification
    monkeypatch.setenv("ENVIRONMENT", "production")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError):
        validate_runtime_security(get_settings())
    monkeypatch.setenv("ENVIRONMENT", "test")
    get_settings.cache_clear()

    # 3. Login user & admin, test encryption key rotation
    user_reg = client.post(
        "/api/v1/auth/register",
        json={"name": "DPDP User", "email": "dpdp@p10.in", "password": "StrongUser#123", "role": "senior"},
    ).json()
    user_hdr = {"Authorization": f"Bearer {user_reg['access_token']}"}
    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@p10.in", "password": "StrongAdmin#99"},
    ).json()["access_token"]
    admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

    cid = client.post(
        "/api/v1/cases",
        headers=user_hdr,
        json={"title": "Key Rotation Case", "category": "Civil Law"},
    ).json()["case_id"]
    note_plain = "Sensitive privileged note encrypted under key1"
    note_res = client.post(
        f"/api/v1/notes/case/{cid}",
        headers=user_hdr,
        json={"title": "Key1 Note", "note_text": note_plain, "visibility": "private"},
    )
    assert note_res.status_code == 201
    nid = note_res.json()["note_id"]

    # Rotate keys: new primary = key2, previous = key1 -> decrypt succeeds & /compliance/encryption/rotate re-encrypts under key2
    monkeypatch.setenv("DATA_ENCRYPTION_KEY", key2)
    monkeypatch.setenv("DATA_ENCRYPTION_PREVIOUS_KEYS", key1)
    get_settings.cache_clear()

    rot = client.post("/api/v1/compliance/encryption/rotate", headers=admin_hdr)
    assert rot.status_code == 200 and rot.json()["rotated_records"] >= 1

    # Remove key1 completely -> rotated ciphertext still decrypts cleanly with ONLY key2!
    monkeypatch.setenv("DATA_ENCRYPTION_PREVIOUS_KEYS", "")
    get_settings.cache_clear()
    with SessionLocal() as db:
        nrow = db.get(Note, nid)
        assert decrypt_text(nrow.note_text) == note_plain

    # 4. DPDP Privacy Notice, Consent, DSR, Export, Breach Register, Retention & Security Events
    notice = client.get("/api/v1/compliance/privacy-notice")
    assert notice.status_code == 200 and "2026.1-DPDP" in notice.json()["notice_version"]

    consent = client.post(
        "/api/v1/compliance/consent",
        headers=user_hdr,
        json={"purpose": "ai_assisted_analysis", "granted": True},
    )
    assert consent.status_code == 201

    dsr = client.post(
        "/api/v1/compliance/dsr",
        headers=user_hdr,
        json={"request_type": "access_export", "details": "Requesting copy under DPDP Act"},
    )
    assert dsr.status_code == 201
    dsr_id = dsr.json()["request_id"]
    assert client.patch(
        f"/api/v1/compliance/dsr/{dsr_id}",
        headers=admin_hdr,
        json={"status": "completed", "response_summary": "Delivered export package"},
    ).json()["status"] == "completed"

    export = client.get("/api/v1/compliance/my-data-export", headers=user_hdr)
    assert export.status_code == 200 and export.json()["owned_case_count"] == 1

    # Non-admin blocked from admin compliance/monitoring endpoints (403)
    assert client.get("/api/v1/compliance/security-events", headers=user_hdr).status_code == 403

    breach = client.post(
        "/api/v1/compliance/breaches",
        headers=admin_hdr,
        json={"severity": "low", "summary": "Simulated drill test alert", "affected_scope": "staging"},
    )
    assert breach.status_code == 201

    # Retention cleanup on old read notifications
    with SessionLocal() as db:
        db.add(
            Notification(
                user_id=user_reg["user"]["user_id"],
                event_type="task_updates",
                title="Old Notice",
                message="Expired",
                is_read=True,
                created_at=datetime.now(timezone.utc) - timedelta(days=400),
            )
        )
        db.commit()

    ret_dry = client.post("/api/v1/compliance/retention/run?dry_run=true", headers=admin_hdr).json()
    assert ret_dry["expired_notifications"] == 1
    ret_run = client.post("/api/v1/compliance/retention/run?dry_run=false", headers=admin_hdr).json()
    assert ret_run["expired_notifications"] == 1
    assert client.post("/api/v1/compliance/retention/run?dry_run=true", headers=admin_hdr).json()["expired_notifications"] == 0

    mon = client.get("/api/v1/compliance/security-events", headers=admin_hdr)
    assert mon.status_code == 200 and "login_failed" in mon.json()
