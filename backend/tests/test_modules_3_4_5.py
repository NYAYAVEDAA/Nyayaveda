"""End-to-end integration tests for Module 3 (Discovery/AI Matching), Module 4 (Consultations), and Module 5 (Firms & Teams)."""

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
    db_file = tmp_path / "test_nyaya_m345.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("OPENROUTER_API_KEY", "")  # test deterministic NLP fallback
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


def _register_and_verify_lawyer(
    client: TestClient,
    admin_token: str,
    *,
    name: str,
    email: str,
    role: str,
    enrollment_no: str,
    specialization: str,
    jurisdiction: str,
    location: str,
    experience_years: int,
    languages: str,
    verify: bool = True,
):
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": "Password123!", "role": role},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    prof = client.put(
        "/api/v1/lawyers/profile",
        headers=_hdr(token),
        json={
            "bar_council": "Bar Council of India",
            "enrollment_no": enrollment_no,
            "specialization": specialization,
            "jurisdiction": jurisdiction,
            "location": location,
            "experience_years": experience_years,
            "languages": languages,
            "consultation_modes": "online, in_person",
        },
    )
    assert prof.status_code == 200
    lawyer_id = prof.json()["lawyer_id"]

    if verify:
        up = client.post(
            "/api/v1/lawyers/profile/document",
            headers=_hdr(token),
            files={"file": ("cert.pdf", b"%PDF-1.4 cert", "application/pdf")},
        )
        assert up.status_code == 200
        dec = client.patch(
            f"/api/v1/admin/lawyers/{lawyer_id}/verify",
            headers=_hdr(admin_token),
            json={"verification_status": "verified", "verification_notes": "Approved"},
        )
        assert dec.status_code == 200

    return token, lawyer_id


def test_modules_3_and_4_discovery_matching_and_consultations(client: TestClient):
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@nyayaveda.in", "password": "Admin@1234"},
    ).json()["access_token"]

    # Verified criminal lawyer in Hyderabad speaking Telugu
    crim_token, crim_id = _register_and_verify_lawyer(
        client,
        admin_token,
        name="Adv. Karthik Reddy",
        email="karthik@law.in",
        role="senior",
        enrollment_no="TS/101/2014",
        specialization="Criminal Law",
        jurisdiction="High Court of Telangana",
        location="Hyderabad",
        experience_years=12,
        languages="English, Telugu, Hindi",
        verify=True,
    )

    # Verified corporate lawyer in Mumbai
    corp_token, _corp_id = _register_and_verify_lawyer(
        client,
        admin_token,
        name="Adv. Sneha Mehta",
        email="sneha@law.in",
        role="advocate",
        enrollment_no="MH/202/2019",
        specialization="Corporate & Commercial Law",
        jurisdiction="Bombay High Court",
        location="Mumbai",
        experience_years=5,
        languages="English, Marathi",
        verify=True,
    )

    # Unverified lawyer must never show in matching or be bookable
    _unver_token, unver_id = _register_and_verify_lawyer(
        client,
        admin_token,
        name="Unverified Lawyer",
        email="unver@law.in",
        role="advocate",
        enrollment_no="DL/999/2023",
        specialization="Criminal Law",
        jurisdiction="Delhi High Court",
        location="Delhi",
        experience_years=2,
        languages="English",
        verify=False,
    )

    # Module 3: AI problem classification & matching
    match_res = client.post(
        "/api/v1/discovery/match",
        json={
            "problem_description": "Police filed an urgent FIR for cheating and my brother needs anticipatory bail immediately.",
            "location": "Hyderabad",
            "language": "Telugu",
            "consultation_mode": "online",
        },
    )
    assert match_res.status_code == 200
    body = match_res.json()
    assert body["classification"]["primary_domain"] == "Criminal Law"
    assert body["classification"]["urgency"] == "high"
    assert body["total_verified_evaluated"] == 2
    assert len(body["matches"]) == 2
    assert body["matches"][0]["lawyer"]["lawyer_id"] == crim_id
    assert body["matches"][0]["match_score"] > body["matches"][1]["match_score"]

    # Module 4: Consultation lifecycle
    pub_reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Arjun Rao", "email": "arjun@public.in", "password": "Password123!", "role": "public_user"},
    )
    pub_token = pub_reg.json()["access_token"]

    # Cannot book unverified lawyer
    bad_book = client.post(
        "/api/v1/consultations",
        headers=_hdr(pub_token),
        json={"lawyer_id": unver_id, "mode": "online", "details": "Need urgent bail help for FIR."},
    )
    assert bad_book.status_code == 400

    # Book verified criminal lawyer
    book = client.post(
        "/api/v1/consultations",
        headers=_hdr(pub_token),
        json={
            "lawyer_id": crim_id,
            "mode": "online",
            "detected_domain": "Criminal Law",
            "details": "Need urgent anticipatory bail representation in Hyderabad.",
        },
    )
    assert book.status_code == 201
    cid = book.json()["consultation_id"]
    assert book.json()["status"] == "requested"

    # Other lawyer cannot respond
    wrong_resp = client.patch(
        f"/api/v1/consultations/{cid}/respond",
        headers=_hdr(corp_token),
        json={"status": "accepted"},
    )
    assert wrong_resp.status_code == 403

    # Assigned lawyer schedules then completes
    sched = client.patch(
        f"/api/v1/consultations/{cid}/respond",
        headers=_hdr(crim_token),
        json={
            "status": "scheduled",
            "consultation_date": "2026-12-20T10:30:00Z",
            "lawyer_response_note": "Please share FIR copy before call.",
        },
    )
    assert sched.status_code == 200
    assert sched.json()["status"] == "scheduled"

    comp = client.patch(
        f"/api/v1/consultations/{cid}/respond",
        headers=_hdr(crim_token),
        json={"status": "completed", "lawyer_response_note": "Bail strategy discussed."},
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"

    # Public user submits feedback
    fb = client.post(
        f"/api/v1/consultations/{cid}/feedback",
        headers=_hdr(pub_token),
        json={"rating": 5, "feedback": "Very clear guidance on anticipatory bail."},
    )
    assert fb.status_code == 200
    assert fb.json()["rating"] == 5

    # Cancellation flow on second consultation
    book2 = client.post(
        "/api/v1/consultations",
        headers=_hdr(pub_token),
        json={"lawyer_id": crim_id, "mode": "in_person", "details": "Follow up property dispute discussion."},
    )
    cid2 = book2.json()["consultation_id"]
    can = client.patch(f"/api/v1/consultations/{cid2}/cancel", headers=_hdr(pub_token))
    assert can.status_code == 200
    assert can.json()["status"] == "cancelled"


def test_module5_firm_and_team_management(client: TestClient):
    # Register senior, junior, and public user
    senior_token = client.post(
        "/api/v1/auth/register",
        json={"name": "Senior Partner", "email": "senior@firm.in", "password": "Password123!", "role": "senior"},
    ).json()["access_token"]
    junior_token = client.post(
        "/api/v1/auth/register",
        json={"name": "Junior Associate", "email": "junior@firm.in", "password": "Password123!", "role": "junior"},
    ).json()["access_token"]
    pub_token = client.post(
        "/api/v1/auth/register",
        json={"name": "Citizen User", "email": "citizen@firm.in", "password": "Password123!", "role": "public_user"},
    ).json()["access_token"]

    # Public user cannot create a firm
    assert (
        client.post(
            "/api/v1/firms",
            headers=_hdr(pub_token),
            json={"name": "Unauthorized Firm"},
        ).status_code
        == 403
    )

    # Senior creates firm
    firm_res = client.post(
        "/api/v1/firms",
        headers=_hdr(senior_token),
        json={
            "name": "Reddy & Associates",
            "city": "Hyderabad",
            "practice_areas": "Criminal Law, Writ Petitions",
            "description": "High Court litigation firm.",
        },
    )
    assert firm_res.status_code == 201
    firm = firm_res.json()
    firm_id = firm["firm_id"]
    assert len(firm["members"]) == 1
    owner_team_id = firm["members"][0]["team_id"]

    # Cannot add public_user to firm
    assert (
        client.post(
            f"/api/v1/firms/{firm_id}/members",
            headers=_hdr(senior_token),
            json={"email": "citizen@firm.in", "role_in_firm": "junior_advocate"},
        ).status_code
        == 400
    )

    # Add junior lawyer
    add_res = client.post(
        f"/api/v1/firms/{firm_id}/members",
        headers=_hdr(senior_token),
        json={
            "email": "junior@firm.in",
            "role_in_firm": "junior_advocate",
            "permissions": {
                "can_create_cases": True,
                "can_manage_team": False,
                "can_approve_drafts": False,
                "can_view_all_cases": False,
            },
        },
    )
    assert add_res.status_code == 201
    members = add_res.json()["members"]
    assert len(members) == 2
    junior_team_id = next(m["team_id"] for m in members if m["user_email"] == "junior@firm.in")

    # Junior sees firm in /firms/my, but cannot modify members without can_manage_team
    my_firms = client.get("/api/v1/firms/my", headers=_hdr(junior_token))
    assert my_firms.status_code == 200
    assert len(my_firms.json()) == 1

    assert (
        client.delete(
            f"/api/v1/firms/{firm_id}/members/{owner_team_id}",
            headers=_hdr(junior_token),
        ).status_code
        == 403
    )

    # Owner cannot be removed
    assert (
        client.delete(
            f"/api/v1/firms/{firm_id}/members/{owner_team_id}",
            headers=_hdr(senior_token),
        ).status_code
        == 400
    )

    # Senior promotes junior permissions & then removes junior
    upd = client.patch(
        f"/api/v1/firms/{firm_id}/members/{junior_team_id}",
        headers=_hdr(senior_token),
        json={
            "role_in_firm": "associate",
            "permissions": {
                "can_create_cases": True,
                "can_manage_team": True,
                "can_approve_drafts": False,
                "can_view_all_cases": True,
            },
        },
    )
    assert upd.status_code == 200
    updated_junior = next(m for m in upd.json()["members"] if m["team_id"] == junior_team_id)
    assert updated_junior["role_in_firm"] == "associate"
    assert updated_junior["permissions"]["can_manage_team"] is True

    rem = client.delete(
        f"/api/v1/firms/{firm_id}/members/{junior_team_id}",
        headers=_hdr(senior_token),
    )
    assert rem.status_code == 200
    assert len(rem.json()["members"]) == 1

    # Unregistered lawyer invitation -> auto-joins firm upon registering as a lawyer
    inv_res = client.post(
        f"/api/v1/firms/{firm_id}/members",
        headers=_hdr(senior_token),
        json={"email": "newjoiner@firm.in", "role_in_firm": "junior_advocate"},
    )
    assert inv_res.status_code == 201
    assert any(i["email"] == "newjoiner@firm.in" and i["status"] == "pending" for i in inv_res.json()["invitations"])

    # Duplicate pending invite returns 409
    assert (
        client.post(
            f"/api/v1/firms/{firm_id}/members",
            headers=_hdr(senior_token),
            json={"email": "newjoiner@firm.in", "role_in_firm": "junior_advocate"},
        ).status_code
        == 409
    )

    # Registering as public_user does NOT auto-join firm
    pub_inv = client.post(
        f"/api/v1/firms/{firm_id}/members",
        headers=_hdr(senior_token),
        json={"email": "pubtest@firm.in", "role_in_firm": "junior_advocate"},
    )
    assert pub_inv.status_code == 201
    pub_inv_id = next(i["invitation_id"] for i in pub_inv.json()["invitations"] if i["email"] == "pubtest@firm.in")
    pub_reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Pub Blocked", "email": "pubtest@firm.in", "password": "Password123!", "role": "public_user"},
    ).json()
    assert client.delete(f"/api/v1/firms/{firm_id}/invitations/{pub_inv_id}", headers=_hdr(senior_token)).status_code == 200
    assert pub_reg["user"]["role"] == "public_user"

    # Registering as a lawyer auto-accepts pending invitation and activates membership
    new_tok = client.post(
        "/api/v1/auth/register",
        json={"name": "New Joiner", "email": "newjoiner@firm.in", "password": "Password123!", "role": "junior"},
    ).json()["access_token"]
    joined_firms = client.get("/api/v1/firms/my", headers=_hdr(new_tok)).json()
    assert len(joined_firms) == 1
    assert any(m["user_email"] == "newjoiner@firm.in" and m["status"] == "active" for m in joined_firms[0]["members"])
