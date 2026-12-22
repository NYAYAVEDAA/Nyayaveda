"""End-to-end integration tests for Module 1 (Auth & RBAC) and Module 2 (Lawyer Verification)."""

from pathlib import Path
import tempfile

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
    db_file = tmp_path / "test_nyaya.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    get_settings.cache_clear()

    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    # Seed admin user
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


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_module1_auth_rbac_and_audit_flow(client: TestClient):
    # 1. Admin self-registration must be blocked
    res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Fake Admin",
            "email": "fakeadmin@example.com",
            "password": "Password123!",
            "role": "admin",
        },
    )
    assert res.status_code == 422  # Literal rejects non-registerable roles

    # 2. Public user registration
    res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Ravi Kumar",
            "email": "ravi@example.com",
            "phone": "9876543210",
            "password": "Password123!",
            "role": "public_user",
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["user"]["role"] == "public_user"
    ravi_token = data["access_token"]
    ravi_refresh = data["refresh_token"]

    # 3. Duplicate email blocked
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Ravi Two",
            "email": "ravi@example.com",
            "password": "Password123!",
            "role": "public_user",
        },
    )
    assert dup.status_code == 409

    # 4. Public user cannot access Lawyer or Admin routes (RBAC)
    assert client.get("/api/v1/lawyers/profile/me", headers=_auth_header(ravi_token)).status_code == 403
    assert client.get("/api/v1/admin/users", headers=_auth_header(ravi_token)).status_code == 403

    # 5. Profile update & password change
    upd = client.patch(
        "/api/v1/auth/me",
        headers=_auth_header(ravi_token),
        json={"name": "Ravi Kumar Updated"},
    )
    assert upd.status_code == 200
    assert upd.json()["name"] == "Ravi Kumar Updated"

    chg = client.post(
        "/api/v1/auth/change-password",
        headers=_auth_header(ravi_token),
        json={"current_password": "Password123!", "new_password": "NewPassword123!"},
    )
    assert chg.status_code == 204

    # Old password fails, new password succeeds
    assert (
        client.post("/api/v1/auth/login", json={"email": "ravi@example.com", "password": "Password123!"}).status_code
        == 401
    )
    login_new = client.post(
        "/api/v1/auth/login",
        json={"email": "ravi@example.com", "password": "NewPassword123!"},
    )
    assert login_new.status_code == 200
    ravi_new_token = login_new.json()["access_token"]
    ravi_new_refresh = login_new.json()["refresh_token"]

    # 6. Refresh token flow (pre-password-change tokens are revoked; new refresh token works)
    old_ref = client.post("/api/v1/auth/refresh", json={"refresh_token": ravi_refresh})
    assert old_ref.status_code == 401
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": ravi_new_refresh})
    assert ref.status_code == 200
    assert "access_token" in ref.json()

    # 7. Deactivate blocks future login
    deact = client.post("/api/v1/auth/deactivate", headers=_auth_header(ravi_new_token))
    assert deact.status_code == 200
    assert deact.json()["status"] == "inactive"
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "ravi@example.com", "password": "NewPassword123!"},
        ).status_code
        == 403
    )

    # 8. Admin login, list users, reactivate user, check audit logs
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@nyayaveda.in", "password": "Admin@1234"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]

    users = client.get("/api/v1/admin/users", headers=_auth_header(admin_token)).json()
    assert len(users) >= 2

    logs = client.get("/api/v1/admin/audit-logs", headers=_auth_header(admin_token)).json()
    actions = {log["action"] for log in logs}
    assert {"USER_REGISTERED", "PASSWORD_CHANGED", "USER_DEACTIVATED", "LOGIN_SUCCESS"}.issubset(actions)


def test_module2_lawyer_registration_document_and_admin_verification(client: TestClient):
    # 1. Register advocate
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Adv. Meera Sharma",
            "email": "meera@law.in",
            "phone": "9988776655",
            "password": "LawyerPass123!",
            "role": "senior",
        },
    )
    assert reg.status_code == 201
    lawyer_token = reg.json()["access_token"]

    # 2. Upsert lawyer profile
    prof = client.put(
        "/api/v1/lawyers/profile",
        headers=_auth_header(lawyer_token),
        json={
            "bar_council": "Bar Council of Telangana",
            "enrollment_no": "TS/1234/2018",
            "specialization": "Criminal Law",
            "jurisdiction": "High Court of Telangana",
            "location": "Hyderabad",
            "experience_years": 8,
            "bio": "Criminal defense & bail specialist.",
        },
    )
    assert prof.status_code == 200
    profile_data = prof.json()
    assert profile_data["verification_status"] == "pending"
    lawyer_id = profile_data["lawyer_id"]

    # Admin login
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@nyayaveda.in", "password": "Admin@1234"},
    ).json()["access_token"]

    # 3. Admin cannot verify without document
    early_verify = client.patch(
        f"/api/v1/admin/lawyers/{lawyer_id}/verify",
        headers=_auth_header(admin_token),
        json={"verification_status": "verified", "verification_notes": "Looks good"},
    )
    assert early_verify.status_code == 400

    # 4. Invalid document type rejected
    bad_upload = client.post(
        "/api/v1/lawyers/profile/document",
        headers=_auth_header(lawyer_token),
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_upload.status_code == 400

    # 5. Valid PDF document uploaded -> status becomes under_review
    good_upload = client.post(
        "/api/v1/lawyers/profile/document",
        headers=_auth_header(lawyer_token),
        files={"file": ("bar_certificate.pdf", b"%PDF-1.4 fake certificate", "application/pdf")},
    )
    assert good_upload.status_code == 200
    assert good_upload.json()["verification_status"] == "under_review"
    assert good_upload.json()["has_verification_doc"] is True

    # 6. Public directory does not list unverified lawyers
    assert client.get("/api/v1/lawyers/verified").json() == []

    # 7. Admin downloads document and verifies lawyer
    doc_dl = client.get(
        f"/api/v1/admin/lawyers/{lawyer_id}/document",
        headers=_auth_header(admin_token),
    )
    assert doc_dl.status_code == 200
    assert doc_dl.content.startswith(b"%PDF-1.4")

    approve = client.patch(
        f"/api/v1/admin/lawyers/{lawyer_id}/verify",
        headers=_auth_header(admin_token),
        json={"verification_status": "verified", "verification_notes": "Enrollment verified."},
    )
    assert approve.status_code == 200
    assert approve.json()["verification_status"] == "verified"
    assert approve.json()["verification_date"] is not None

    # 8. Verified lawyer now appears in public verified directory & filters work
    verified_list = client.get("/api/v1/lawyers/verified?location=Hyderabad").json()
    assert len(verified_list) == 1
    assert verified_list[0]["user_name"] == "Adv. Meera Sharma"
    assert verified_list[0]["enrollment_no"] == "TS/1234/2018"

    # 9. Editing enrollment_no post-verification resets verification_status to pending
    tamper = client.put(
        "/api/v1/lawyers/profile",
        headers=_auth_header(lawyer_token),
        json={
            "bar_council": "Bar Council of Telangana",
            "enrollment_no": "TS/9999/2020",
            "specialization": "Criminal Law",
            "jurisdiction": "High Court of Telangana",
            "location": "Hyderabad",
            "experience_years": 8,
        },
    )
    assert tamper.status_code == 200
    assert tamper.json()["verification_status"] == "pending"
    assert client.get("/api/v1/lawyers/verified").json() == []


def test_forgot_and_reset_password_otp_all_roles(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    from app.core.rate_limit import clear_rate_limits
    from app.services.otp_delivery import clear_otp_outbox, get_last_password_reset_otp_for_test

    monkeypatch.setenv("OTP_DELIVERY_CHANNEL", "dev_sink")
    monkeypatch.setenv("BREVO_API_KEY", "")
    get_settings.cache_clear()
    clear_otp_outbox()
    clear_rate_limits()

    # Register users across public_user & senior roles
    pub = client.post(
        "/api/v1/auth/register",
        json={"name": "Citizen User", "email": "citizen_rst@nyaya.in", "password": "OldPassword1!", "role": "public_user"},
    )
    assert pub.status_code == 201
    pub_old_tok = pub.json()["access_token"]

    sr = client.post(
        "/api/v1/auth/register",
        json={"name": "Senior Counsel", "email": "senior_rst@nyaya.in", "password": "OldPassword2!", "role": "senior"},
    )
    assert sr.status_code == 201

    # Anti-enumeration: unknown email still returns generic 200 without OTP leakage
    unk = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@unknown.in"})
    assert unk.status_code == 200
    assert get_last_password_reset_otp_for_test(email="nobody@unknown.in") is None

    # Request OTP for citizen -> resend invalidates first OTP
    r1 = client.post("/api/v1/auth/forgot-password", json={"email": "citizen_rst@nyaya.in"})
    assert r1.status_code == 200
    otp1 = get_last_password_reset_otp_for_test(email="citizen_rst@nyaya.in")
    assert otp1 is not None and len(otp1) == 6

    r2 = client.post("/api/v1/auth/forgot-password", json={"email": "citizen_rst@nyaya.in"})
    assert r2.status_code == 200
    otp2 = get_last_password_reset_otp_for_test(email="citizen_rst@nyaya.in")
    assert otp2 is not None and len(otp2) == 6

    # Old/wrong OTP rejected
    assert (
        client.post(
            "/api/v1/auth/reset-password",
            json={"email": "citizen_rst@nyaya.in", "otp": "000000" if otp2 != "000000" else "111111", "new_password": "NewPassword9!"},
        ).status_code
        == 400
    )
    if otp1 != otp2:
        assert (
            client.post(
                "/api/v1/auth/reset-password",
                json={"email": "citizen_rst@nyaya.in", "otp": otp1, "new_password": "NewPassword9!"},
            ).status_code
            == 400
        )

    # Valid OTP resets password, revokes prior JWT, and prevents OTP reuse
    ok = client.post(
        "/api/v1/auth/reset-password",
        json={"email": "citizen_rst@nyaya.in", "otp": otp2, "new_password": "NewPassword9!"},
    )
    assert ok.status_code == 200

    # Prior access token is immediately revoked (401) & OTP cannot be reused (400)
    assert client.get("/api/v1/auth/me", headers=_auth_header(pub_old_tok)).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/reset-password",
            json={"email": "citizen_rst@nyaya.in", "otp": otp2, "new_password": "AnotherPass9!"},
        ).status_code
        == 400
    )

    # Old password fails; new password signs in cleanly
    assert client.post("/api/v1/auth/login", json={"email": "citizen_rst@nyaya.in", "password": "OldPassword1!"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "citizen_rst@nyaya.in", "password": "NewPassword9!"}).status_code == 200

    # Verify Senior role also resets cleanly via email OTP
    assert client.post("/api/v1/auth/forgot-password", json={"email": "senior_rst@nyaya.in"}).status_code == 200
    sr_otp = get_last_password_reset_otp_for_test(email="senior_rst@nyaya.in")
    assert sr_otp is not None
    assert (
        client.post(
            "/api/v1/auth/reset-password",
            json={"email": "senior_rst@nyaya.in", "otp": sr_otp, "new_password": "SeniorNewPass9!"},
        ).status_code
        == 200
    )
    assert client.post("/api/v1/auth/login", json={"email": "senior_rst@nyaya.in", "password": "SeniorNewPass9!"}).status_code == 200

    clear_otp_outbox()
    clear_rate_limits()
    get_settings.cache_clear()
