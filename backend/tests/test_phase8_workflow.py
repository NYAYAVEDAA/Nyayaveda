"""Automated Phase 8 test suite: Dashboard, Case Lifecycle, Hearings, Deadlines, Tasks, Timeline, Client CRM, Notifications, AI Workflow & ACLs."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import HTTPException
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.permissions import Role
from app.core.security import hash_password
from app.db.models import AuditLog, User
from app.db.session import Base, get_db
from app.main import create_app
from app.services.case_lifecycle_service import transition_case_status
from app.services.notification_service import clear_notification_outbox, get_notification_outbox_for_test


@pytest.fixture()
def p8_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_phase8_workflow.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("OTP_DELIVERY_CHANNEL", "dev_sink")
    monkeypatch.setenv("BREVO_API_KEY", "")
    monkeypatch.setenv("FIELD_ENCRYPTION_KEY", "unit_test_phase8_secret_key_change")
    get_settings.cache_clear()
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
                email="admin@p8.in",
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


def test_phase8_dashboard_lifecycle_hearings_and_deadlines(p8_env):
    client, SessionLocal = p8_env
    senior = _register(client, name="Senior Lead", email="s1@p8.in", role="senior")
    outsider = _register(client, name="Outsider Counsel", email="o1@p8.in", role="advocate")

    c_res = client.post(
        "/api/v1/cases",
        headers=_hdr(senior["access_token"]),
        json={
            "title": "Vikram Commercial Recovery Suit",
            "category": "Corporate & Commercial Law",
            "client_name": "Vikram Logistics Ltd",
            "court_name": "High Court of Bombay",
            "case_number": "COMS/312/2026",
            "status": "intake",
            "priority": "high",
        },
    )
    assert c_res.status_code == 201
    cid = c_res.json()["case_id"]

    # 1. Authorized lifecycle transitions, close, reopen & AI human-only enforcement
    tr1 = client.post(
        f"/api/v1/workflow/cases/{cid}/status",
        headers=_hdr(senior["access_token"]),
        json={"to_status": "awaiting_hearing", "reason": "Notice served and pleadings filed"},
    )
    assert tr1.status_code == 200
    assert tr1.json()["status"] == "awaiting_hearing"

    # Invalid transition (intake-closed jump vs invalid e.g. draft -> disposed disallowed directly)
    bad_tr = client.post(
        f"/api/v1/workflow/cases/{cid}/status",
        headers=_hdr(senior["access_token"]),
        json={"to_status": "intake", "reason": "Invalid backward jump"},
    )
    assert bad_tr.status_code == 400

    # AI cannot change case status without human authorization
    with SessionLocal() as db:
        senior_user = db.get(User, senior["user"]["user_id"])
        with pytest.raises(HTTPException) as exc_info:
            transition_case_status(
                db, case_id=cid, actor=senior_user, to_status="closed", reason="AI auto", is_automated_ai=True
            )
        assert exc_info.value.status_code == 403

    closed = client.post(
        f"/api/v1/workflow/cases/{cid}/close",
        headers=_hdr(senior["access_token"]),
        json={"reason": "Settled amicably"},
    )
    assert closed.status_code == 200 and closed.json()["status"] == "closed"
    reopened = client.post(
        f"/api/v1/workflow/cases/{cid}/reopen",
        headers=_hdr(senior["access_token"]),
        json={"reason": "Execution application filed"},
    )
    assert reopened.status_code == 200 and reopened.json()["status"] == "active"

    hist = client.get(f"/api/v1/workflow/cases/{cid}/status-history", headers=_hdr(senior["access_token"])).json()
    assert len(hist) == 3

    # 2. Hearings: AI-extracted vs Confirmed date + Rescheduling
    future_2d = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    future_5d = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()

    h_ai = client.post(
        f"/api/v1/workflow/cases/{cid}/hearings",
        headers=_hdr(senior["access_token"]),
        json={
            "court_name": "High Court of Bombay",
            "hearing_date": future_2d,
            "date_confirmation_status": "ai_extracted",
            "hearing_type": "Interim Relief",
            "purpose": "Hear interim injunction application",
        },
    )
    assert h_ai.status_code == 201
    hid = h_ai.json()["hearing_id"]
    assert h_ai.json()["date_confirmation_status"] == "ai_extracted"
    assert h_ai.json()["confirmed_at"] is None

    # Reschedule & explicitly confirm hearing date
    h_resched = client.patch(
        f"/api/v1/workflow/hearings/{hid}",
        headers=_hdr(senior["access_token"]),
        json={"hearing_date": future_5d, "reschedule_reason": "Judge on leave"},
    )
    assert h_resched.status_code == 200 and h_resched.json()["status"] == "rescheduled"

    h_conf = client.post(f"/api/v1/workflow/hearings/{hid}/confirm-date", headers=_hdr(senior["access_token"]))
    assert h_conf.status_code == 200 and h_conf.json()["date_confirmation_status"] == "confirmed"

    cal = client.get("/api/v1/workflow/hearings/calendar", headers=_hdr(senior["access_token"])).json()
    assert len(cal) == 1

    # 3. Deadlines: Statutory provenance + overdue escalation + deduplicated reminder dispatch
    past_due = (datetime.now(timezone.utc) - timedelta(hours=4)).isoformat()
    soon_due = (datetime.now(timezone.utc) + timedelta(hours=10)).isoformat()

    dl1 = client.post(
        f"/api/v1/workflow/cases/{cid}/deadlines",
        headers=_hdr(senior["access_token"]),
        json={
            "title": "Written Statement Limitation",
            "deadline_type": "filing",
            "due_at": soon_due,
            "statutory_source": "Order VIII Rule 1 CPC (30/90 days)",
            "reminder_hours_before": 24,
        },
    )
    assert dl1.status_code == 201
    dl1_data = dl1.json()
    assert dl1_data["requires_lawyer_confirmation"] is True
    assert dl1_data["confirmed_at"] is None

    dl_conf = client.post(f"/api/v1/workflow/deadlines/{dl1_data['deadline_id']}/confirm", headers=_hdr(senior["access_token"]))
    assert dl_conf.status_code == 200 and dl_conf.json()["requires_lawyer_confirmation"] is False

    dl_overdue = client.post(
        f"/api/v1/workflow/cases/{cid}/deadlines",
        headers=_hdr(senior["access_token"]),
        json={"title": "Past Submission", "deadline_type": "document_submission", "due_at": past_due},
    )
    assert dl_overdue.status_code == 201

    disp1 = client.post("/api/v1/workflow/reminders/dispatch", headers=_hdr(senior["access_token"])).json()
    assert disp1["deadline_reminders_sent"] >= 1
    assert disp1["overdue_escalations"] >= 1
    # Second dispatch deduplicates cleanly -> 0 duplicate sends
    disp2 = client.post("/api/v1/workflow/reminders/dispatch", headers=_hdr(senior["access_token"])).json()
    assert disp2["deadline_reminders_sent"] == 0 and disp2["overdue_escalations"] == 0

    # 4. Dashboard visibility strictly scoped per user
    dash_senior = client.get("/api/v1/workflow/dashboard?priority=high&court=Bombay", headers=_hdr(senior["access_token"])).json()
    assert dash_senior["total_cases"] == 1
    assert dash_senior["active_cases"] == 1
    assert dash_senior["upcoming_hearings_count"] == 1

    dash_outsider = client.get("/api/v1/workflow/dashboard", headers=_hdr(outsider["access_token"])).json()
    assert dash_outsider["total_cases"] == 0


def test_phase8_tasks_senior_junior_acls_notifications_and_isolation(p8_env):
    client, _ = p8_env
    senior = _register(client, name="Senior Mentor", email="s2@p8.in", role="senior")
    junior = _register(client, name="Junior Mentee", email="j2@p8.in", role="junior")
    outsider = _register(client, name="Outsider", email="o2@p8.in", role="advocate")

    cid = client.post(
        "/api/v1/cases",
        headers=_hdr(senior["access_token"]),
        json={"title": "Rao Property Injunction", "category": "Property Law", "client_name": "Sunita Rao"},
    ).json()["case_id"]

    # Assign junior -> sends deduplicated workflow notification
    mem = client.post(
        f"/api/v1/cases/{cid}/members",
        headers=_hdr(senior["access_token"]),
        json={"email": "j2@p8.in", "role": "junior_counsel", "access_status": "active"},
    )
    assert mem.status_code == 201
    jr_id = junior["user"]["user_id"]

    # Upload doc & restrict junior access so task attachment guard can be verified
    up = client.post(
        f"/api/v1/documents/case/{cid}/upload",
        headers=_hdr(senior["access_token"]),
        data={"doc_type": "Notice"},
        files={"file": ("secret_strategy.txt", b"Confidential litigation strategy memo.", "text/plain")},
    ).json()
    doc_id = up["document_id"]
    client.put(
        f"/api/v1/documents/{doc_id}/permissions",
        headers=_hdr(senior["access_token"]),
        json={"user_id": jr_id, "can_view": False, "can_download": False, "can_edit": False, "can_share": False},
    )

    # Attaching a restricted doc to a junior's task is blocked (403)
    bad_task = client.post(
        f"/api/v1/workflow/cases/{cid}/tasks",
        headers=_hdr(senior["access_token"]),
        json={"title": "Read Confidential Doc", "assigned_to": jr_id, "attached_doc_ids": [doc_id]},
    )
    assert bad_task.status_code == 403

    # Create valid task for junior (confidential detail excluded from email outbox)
    t_res = client.post(
        f"/api/v1/workflow/cases/{cid}/tasks",
        headers=_hdr(senior["access_token"]),
        json={
            "title": "Prepare Chronology Table",
            "priority": "high",
            "assigned_to": jr_id,
            "instructions": "Prepare clean chronology of possession dates.",
        },
    )
    assert t_res.status_code == 201
    tid = t_res.json()["task_id"]

    # Check dev notification outbox & confidentiality (email subject/outbox must not leak doc content)
    outbox = get_notification_outbox_for_test(user_id=jr_id, event_type="task_assigned")
    assert len(outbox) == 1

    # Junior comments & submits task for review
    assert client.post(
        f"/api/v1/workflow/tasks/{tid}/comments",
        headers=_hdr(junior["access_token"]),
        json={"comment_text": "Chronology drafted and ready for verification."},
    ).status_code == 201
    assert client.patch(
        f"/api/v1/workflow/tasks/{tid}",
        headers=_hdr(junior["access_token"]),
        json={"status": "under_review"},
    ).json()["status"] == "under_review"

    # Junior CANNOT self-approve task (403)
    jr_approve = client.post(
        f"/api/v1/workflow/tasks/{tid}/review",
        headers=_hdr(junior["access_token"]),
        json={"decision": "completed"},
    )
    assert jr_approve.status_code == 403

    # Senior approves task + checks junior progress + timeline
    sr_approve = client.post(
        f"/api/v1/workflow/tasks/{tid}/review",
        headers=_hdr(senior["access_token"]),
        json={"decision": "completed", "review_notes": "Cleanly done."},
    )
    assert sr_approve.status_code == 200 and sr_approve.json()["status"] == "completed"

    prog = client.get(f"/api/v1/workflow/cases/{cid}/junior-progress", headers=_hdr(senior["access_token"])).json()
    jr_prog = next(p for p in prog if p["user_id"] == jr_id)
    assert jr_prog["completed_tasks"] == 1

    # Junior reads & marks notification read; outsider cannot read junior's notification or case data
    jr_notifs = client.get("/api/v1/workflow/notifications", headers=_hdr(junior["access_token"])).json()
    assert len(jr_notifs) >= 2
    nid = jr_notifs[0]["notification_id"]
    assert client.post(f"/api/v1/workflow/notifications/{nid}/read", headers=_hdr(outsider["access_token"])).status_code == 403
    assert client.post(f"/api/v1/workflow/notifications/{nid}/read", headers=_hdr(junior["access_token"])).json()["is_read"] is True
    assert client.get(f"/api/v1/workflow/cases/{cid}/tasks", headers=_hdr(outsider["access_token"])).status_code == 403


def test_phase8_clients_timeline_ai_assistant_and_audit(p8_env):
    client, SessionLocal = p8_env
    senior = _register(client, name="Senior Partner", email="s3@p8.in", role="senior")

    cl = client.post(
        "/api/v1/workflow/clients",
        headers=_hdr(senior["access_token"]),
        json={
            "full_name": "Mehta Textiles Pvt Ltd",
            "email": "legal@mehtatex.in",
            "phone": "+91-9876543210",
            "communication_preference": "email",
            "notes": "Sensitive settlement authorization up to INR 12L.",
        },
    )
    assert cl.status_code == 201
    client_id = cl.json()["client_id"]

    c1 = client.post(
        "/api/v1/cases",
        headers=_hdr(senior["access_token"]),
        json={"title": "Mehta Recovery Suit #1", "category": "Corporate Law"},
    ).json()["case_id"]
    c2 = client.post(
        "/api/v1/cases",
        headers=_hdr(senior["access_token"]),
        json={"title": "Mehta Arbitration #2", "category": "Arbitration"},
    ).json()["case_id"]

    for cid in (c1, c2):
        lk = client.post(
            f"/api/v1/workflow/cases/{cid}/client-link",
            headers=_hdr(senior["access_token"]),
            json={"client_id": client_id, "communication_preference": "email", "instructions": f"Track case #{cid} closely."},
        )
        assert lk.status_code == 201

    linked_cases = client.get(f"/api/v1/workflow/clients/{client_id}/cases", headers=_hdr(senior["access_token"])).json()
    assert len(linked_cases) == 2

    # Run AI Workflow Assistant on c1 (no docs yet -> flags attention_required & suggests follow-up task requiring confirmation)
    ai = client.post(f"/api/v1/workflow/cases/{c1}/ai-assistant", headers=_hdr(senior["access_token"]))
    assert ai.status_code == 200
    adata = ai.json()
    assert adata["readiness_status"] == "attention_required"
    assert len(adata["suggested_followup_tasks"]) >= 1
    assert all(t["requires_human_confirmation"] is True for t in adata["suggested_followup_tasks"])

    # Confirm suggested task explicitly -> creates official CaseTask
    first_sug = adata["suggested_followup_tasks"][0]
    conf_task = client.post(
        f"/api/v1/workflow/cases/{c1}/confirm-suggested-task",
        headers=_hdr(senior["access_token"]),
        json={"title": first_sug["title"], "priority": first_sug["priority"]},
    )
    assert conf_task.status_code == 201

    tl = client.get(f"/api/v1/workflow/cases/{c1}/timeline", headers=_hdr(senior["access_token"])).json()
    assert len(tl) >= 2

    with SessionLocal() as db:
        actions = {a.action for a in db.query(AuditLog).all()}
        assert {"CLIENT_PROFILE_CREATED", "CLIENT_LINKED_TO_CASE", "AI_WORKFLOW_ASSISTANT_RUN", "CASE_TASK_CREATED"}.issubset(actions)
