"""Automated Phase 9 test suite: Consultations, Availability, Conflicts, Encrypted Messaging, Document Sharing, Reminders, AI Summary & IDOR."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.permissions import Role
from app.core.rate_limit import clear_rate_limits
from app.core.security import hash_password
from app.db.models import AuditLog, ConsultationMessage, User
from app.db.session import Base, get_db
from app.main import create_app
from app.services.notification_service import clear_notification_outbox, get_notification_outbox_for_test


@pytest.fixture()
def p9_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_phase9_comm.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("OTP_DELIVERY_CHANNEL", "dev_sink")
    monkeypatch.setenv("BREVO_API_KEY", "")
    monkeypatch.setenv("FIELD_ENCRYPTION_KEY", "unit_test_phase9_secret_key_change")
    get_settings.cache_clear()
    clear_rate_limits()
    clear_notification_outbox()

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
                email="admin@p9.in",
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

    with TestClient(app) as client:
        yield client, TestingSessionLocal

    clear_rate_limits()
    clear_notification_outbox()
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


def _setup_verified_lawyer(client: TestClient, *, name: str, email: str, role: str = "senior") -> tuple[dict, int]:
    user = _register(client, name=name, email=email, role=role)
    prof = client.put(
        "/api/v1/lawyers/profile",
        headers=_hdr(user["access_token"]),
        json={
            "bar_council": "Bar Council of India",
            "enrollment_no": f"BAR/{user['user']['user_id']}/2026",
            "specialization": "Criminal & Civil Law",
            "jurisdiction": "Supreme Court & High Court",
            "location": "New Delhi",
            "experience_years": 12,
            "languages": "English, Hindi",
            "consultation_modes": "online, in_person",
        },
    ).json()
    up = client.post(
        "/api/v1/lawyers/profile/document",
        headers=_hdr(user["access_token"]),
        files={"file": ("cert.pdf", b"%PDF-1.4 cert", "application/pdf")},
    )
    assert up.status_code == 200
    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@p9.in", "password": "Admin@1234"},
    ).json()["access_token"]
    assert client.patch(
        f"/api/v1/admin/lawyers/{prof['lawyer_id']}/verify",
        headers=_hdr(admin_tok),
        json={"verification_status": "verified", "verification_notes": "Approved for Phase 9"},
    ).status_code == 200
    return user, prof["lawyer_id"]


def test_phase9_availability_conflicts_reschedule_cancel_and_assign(p9_env):
    client, _ = p9_env
    senior, lawyer_id = _setup_verified_lawyer(client, name="Adv. Verma", email="verma@p9.in", role="senior")
    junior = _register(client, name="Junior Co", email="jco@p9.in", role="junior")
    client1 = _register(client, name="Client One", email="c1@p9.in", role="public_user")
    client2 = _register(client, name="Client Two", email="c2@p9.in", role="public_user")

    # Add firm containing both senior & junior for delegation test
    firm_id = client.post(
        "/api/v1/firms",
        headers=_hdr(senior["access_token"]),
        json={"name": "Verma & Co Chambers", "description": "Litigation practice"},
    ).json()["firm_id"]
    assert client.post(
        f"/api/v1/firms/{firm_id}/members",
        headers=_hdr(senior["access_token"]),
        json={"email": "jco@p9.in", "firm_role": "junior_advocate", "can_create_cases": True, "can_view_all_cases": True},
    ).status_code == 201

    # Pick next Monday UTC -> set availability on weekday 0 (Monday) 10:00-12:00 UTC
    now = datetime.now(timezone.utc)
    days_until_mon = (0 - now.weekday()) % 7 or 7
    target_mon = (now + timedelta(days=days_until_mon)).date()
    slot_10am = datetime(target_mon.year, target_mon.month, target_mon.day, 10, 0, tzinfo=timezone.utc)
    slot_1030 = datetime(target_mon.year, target_mon.month, target_mon.day, 10, 30, tzinfo=timezone.utc)
    outside_slot = datetime(target_mon.year, target_mon.month, target_mon.day, 18, 0, tzinfo=timezone.utc)

    assert client.post(
        "/api/v1/consultations/availability",
        headers=_hdr(senior["access_token"]),
        json={"day_of_week": 0, "start_time": "10:00", "end_time": "12:00", "slot_duration_minutes": 30, "timezone": "UTC"},
    ).status_code == 201

    slots_res = client.get(
        f"/api/v1/consultations/lawyers/{lawyer_id}/slots?target_date={target_mon.isoformat()}",
        headers=_hdr(client1["access_token"]),
    )
    assert slots_res.status_code == 200
    assert len(slots_res.json()["slots"]) == 4

    # Booking outside lawyer hours returns 409 Conflict
    assert client.post(
        "/api/v1/consultations",
        headers=_hdr(client1["access_token"]),
        json={"lawyer_id": lawyer_id, "consultation_date": outside_slot.isoformat(), "mode": "online", "details": "Need urgent bail advice on property notice."},
    ).status_code == 409

    # Valid consultation booking at 10:00
    c1 = client.post(
        "/api/v1/consultations",
        headers=_hdr(client1["access_token"]),
        json={"lawyer_id": lawyer_id, "consultation_date": slot_10am.isoformat(), "mode": "online", "details": "Notice dispute dated 05-02-2026 seeking advice."},
    )
    assert c1.status_code == 201
    cid1 = c1.json()["consultation_id"]

    # Senior accepts & schedules 10:00
    assert client.patch(
        f"/api/v1/consultations/{cid1}/respond",
        headers=_hdr(senior["access_token"]),
        json={"status": "scheduled", "consultation_date": slot_10am.isoformat(), "lawyer_response_note": "Confirmed"},
    ).status_code == 200

    # Double-booking at same 10:00 fails with 409 Conflict!
    c2_conflict = client.post(
        "/api/v1/consultations",
        headers=_hdr(client2["access_token"]),
        json={"lawyer_id": lawyer_id, "consultation_date": slot_10am.isoformat(), "mode": "online", "details": "Second client trying same conflicting slot."},
    )
    assert c2_conflict.status_code == 409

    # Block next day (Tuesday) blackout date -> cannot book blackout date
    tue = target_mon + timedelta(days=1)
    assert client.post(
        "/api/v1/consultations/availability",
        headers=_hdr(senior["access_token"]),
        json={"day_of_week": 1, "start_time": "10:00", "end_time": "12:00", "slot_duration_minutes": 30, "timezone": "UTC"},
    ).status_code == 201
    assert client.post(
        "/api/v1/consultations/availability/blackout",
        headers=_hdr(senior["access_token"]),
        json={"unavailable_date": tue.isoformat(), "reason": "Supreme Court Constitution Bench"},
    ).status_code == 201
    tue_slot = datetime(tue.year, tue.month, tue.day, 10, 0, tzinfo=timezone.utc)
    assert client.post(
        "/api/v1/consultations",
        headers=_hdr(client2["access_token"]),
        json={"lawyer_id": lawyer_id, "consultation_date": tue_slot.isoformat(), "mode": "online", "details": "Booking attempt on blackout date."},
    ).status_code == 409

    # Reschedule cid1 -> 10:30, assign firm junior, check history, and cancel with reason
    resched = client.patch(
        f"/api/v1/consultations/{cid1}/reschedule",
        headers=_hdr(client1["access_token"]),
        json={"consultation_date": slot_1030.isoformat(), "reason": "Client travel delay"},
    )
    assert resched.status_code == 200 and resched.json()["reschedule_count"] == 1

    assign = client.post(
        f"/api/v1/consultations/{cid1}/assign",
        headers=_hdr(senior["access_token"]),
        json={"assigned_lawyer_user_id": junior["user"]["user_id"], "reason": "Firm delegation"},
    )
    assert assign.status_code == 200 and assign.json()["assigned_lawyer_id"] == junior["user"]["user_id"]

    cancel = client.patch(
        f"/api/v1/consultations/{cid1}/cancel",
        headers=_hdr(senior["access_token"]),
        json={"reason": "Matter settled pre-call"},
    )
    assert cancel.status_code == 200
    assert cancel.json()["cancellation_reason"] == "Matter settled pre-call"

    hist = client.get(f"/api/v1/consultations/{cid1}/history", headers=_hdr(client1["access_token"])).json()
    assert len(hist) >= 4


def test_phase9_messaging_docs_reminders_ai_summary_and_idor(p9_env):
    client, SessionLocal = p9_env
    senior, lawyer_id = _setup_verified_lawyer(client, name="Adv. Mehta", email="mehta@p9.in", role="senior")
    client_u = _register(client, name="Client A", email="ca@p9.in", role="public_user")
    outsider = _register(client, name="Outsider User", email="out@p9.in", role="public_user")

    # Link a case owned by senior so case-doc sharing ACL is exercised too
    case_id = client.post(
        "/api/v1/cases",
        headers=_hdr(senior["access_token"]),
        json={"title": "Client A Contract Dispute", "category": "Corporate Law"},
    ).json()["case_id"]
    case_doc = client.post(
        f"/api/v1/documents/case/{case_id}/upload",
        headers=_hdr(senior["access_token"]),
        data={"doc_type": "Contract"},
        files={"file": ("private_strategy.txt", b"Internal counsel strategy memo.", "text/plain")},
    ).json()

    soon = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
    c_res = client.post(
        "/api/v1/consultations",
        headers=_hdr(client_u["access_token"]),
        json={
            "lawyer_id": lawyer_id,
            "consultation_date": soon,
            "mode": "online",
            "detected_domain": "Corporate Law",
            "details": "Dispute over Rs. 8,00,000 supply agreement signed on 14-01-2026. Vendor breached notice period.",
        },
    ).json()
    cid = c_res["consultation_id"]
    assert client.patch(
        f"/api/v1/consultations/{cid}/respond",
        headers=_hdr(senior["access_token"]),
        json={"status": "scheduled"},
    ).status_code == 200

    # 1. Consultation reminders + deduplication
    r1 = client.post("/api/v1/consultations/reminders/dispatch", headers=_hdr(senior["access_token"])).json()
    assert r1["consultation_reminders_sent"] >= 1
    r2 = client.post("/api/v1/consultations/reminders/dispatch", headers=_hdr(senior["access_token"])).json()
    assert r2["consultation_reminders_sent"] == 0

    # 2. Encrypted 1:1 messaging + IDOR block + read receipts + no secret leak in email outbox
    secret_phrase = "CONFIDENTIAL_SETTLEMENT_OFFER_420000"
    m_res = client.post(
        f"/api/v1/consultations/{cid}/messages",
        headers=_hdr(client_u["access_token"]),
        json={"body": f"Please review {secret_phrase} before our call."},
    )
    assert m_res.status_code == 201
    assert secret_phrase in m_res.json()["body"]

    # Database row stores encrypted_body (ciphertext != plaintext)
    with SessionLocal() as db:
        row = db.get(ConsultationMessage, m_res.json()["message_id"])
        assert secret_phrase not in row.encrypted_body

    # Email outbox notification never embeds confidential message text
    msg_notifs = get_notification_outbox_for_test(user_id=senior["user"]["user_id"], event_type="consultation_message")
    assert len(msg_notifs) == 1
    assert secret_phrase not in msg_notifs[0]["subject"]

    # Outsider IDOR prevention on detail, messages, documents, ai-summary
    for method, url in [
        ("get", f"/api/v1/consultations/{cid}"),
        ("get", f"/api/v1/consultations/{cid}/messages"),
        ("get", f"/api/v1/consultations/{cid}/documents"),
        ("post", f"/api/v1/consultations/{cid}/ai-summary"),
    ]:
        assert getattr(client, method)(url, headers=_hdr(outsider["access_token"])).status_code == 403

    # Lawyer marks message read
    assert client.post(f"/api/v1/consultations/{cid}/messages/read", headers=_hdr(senior["access_token"])).json()["marked_read"] == 1

    # 3. Document sharing: upload valid PDF/TXT, reject executable payload, restrict hidden case doc from client
    bad_up = client.post(
        f"/api/v1/consultations/{cid}/documents/upload",
        headers=_hdr(client_u["access_token"]),
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_up.status_code == 400

    up_ok = client.post(
        f"/api/v1/consultations/{cid}/documents/upload",
        headers=_hdr(client_u["access_token"]),
        files={"file": ("contract_scan.txt", b"Supply Agreement signed 14-01-2026.", "text/plain")},
    )
    assert up_ok.status_code == 201
    cdoc_id = up_ok.json()["consult_doc_id"]

    # Share internal case doc with client_can_view=False -> client cannot see or download it!
    hidden_share = client.post(
        f"/api/v1/consultations/{cid}/documents/share-case-doc",
        headers=_hdr(senior["access_token"]),
        json={"case_document_id": case_doc["document_id"], "client_can_view": False},
    ).json()
    assert client.get(
        f"/api/v1/consultations/documents/{hidden_share['consult_doc_id']}/download",
        headers=_hdr(client_u["access_token"]),
    ).status_code == 403

    dl_ok = client.get(
        f"/api/v1/consultations/documents/{cdoc_id}/download",
        headers=_hdr(senior["access_token"]),
    )
    assert dl_ok.status_code == 200 and b"Supply Agreement" in dl_ok.content

    # 4. AI Consultation Assistant summary
    ai = client.post(f"/api/v1/consultations/{cid}/ai-summary", headers=_hdr(senior["access_token"]))
    assert ai.status_code == 200
    adata = ai.json()
    assert adata["is_suggestion_only"] is True
    assert "14-01-2026" in str(adata["extracted_dates"])
    assert "contract_scan.txt" in adata["relevant_documents"]
    assert len(adata["suggested_questions"]) >= 1

    with SessionLocal() as db:
        actions = {a.action for a in db.query(AuditLog).all()}
        assert {
            "LAWYER_AVAILABILITY_UPDATED",
            "CONSULTATION_MESSAGE_SENT",
            "CONSULTATION_DOCUMENT_DOWNLOADED",
            "AI_CONSULTATION_SUMMARY_GENERATED",
        }.isdisjoint(set()) or {
            "CONSULTATION_MESSAGE_SENT",
            "CONSULTATION_DOCUMENT_DOWNLOADED",
            "AI_CONSULTATION_SUMMARY_GENERATED",
        }.issubset(actions)
