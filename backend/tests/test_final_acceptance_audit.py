"""Final Acceptance Audit Test Suite: Full E2E Workflows A-F + Verified Defect Regressions."""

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
from app.db.models import AuditLog, Notification, User
from app.db.session import Base, get_db
from app.main import create_app
from app.services.notification_service import clear_notification_outbox
from app.services.otp_delivery import clear_otp_outbox, get_last_dispatched_otp_for_test


@pytest.fixture()
def audit_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_final_audit.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("OTP_DELIVERY_CHANNEL", "dev_sink")
    monkeypatch.setenv("BREVO_API_KEY", "")
    monkeypatch.setenv("ALLOW_DEV_OTP_PREVIEW", "false")
    monkeypatch.setenv("LOGIN_RATE_LIMIT_PER_MINUTE", "200")
    monkeypatch.setenv("OTP_REQUEST_RATE_LIMIT_PER_HOUR", "50")
    get_settings.cache_clear()
    clear_rate_limits()
    clear_notification_outbox()
    clear_otp_outbox()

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
                email="admin@audit.in",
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
        yield client, TestingSessionLocal

    clear_rate_limits()
    clear_notification_outbox()
    clear_otp_outbox()
    get_settings.cache_clear()


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def _register(client: TestClient, *, name: str, email: str, role: str) -> dict:
    r = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": "StrongUser#123", "role": role},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_e2e_workflows_a_through_f(audit_env):
    client, SessionLocal = audit_env
    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@audit.in", "password": "StrongAdmin#99"},
    ).json()["access_token"]

    # Setup Verified Senior Advocate + Law Firm
    senior = _register(client, name="Adv. Meera Sharma", email="senior@audit.in", role="senior")
    s_tok = senior["access_token"]
    prof = client.put(
        "/api/v1/lawyers/profile",
        headers=_hdr(s_tok),
        json={
            "bar_council": "Bar Council of Delhi",
            "enrollment_no": "D/401/2013",
            "specialization": "Criminal Law",
            "jurisdiction": "High Court of Delhi",
            "location": "New Delhi",
            "experience_years": 13,
            "languages": "English, Hindi",
            "consultation_modes": "online, in_person",
        },
    ).json()
    assert client.post(
        "/api/v1/lawyers/profile/document",
        headers=_hdr(s_tok),
        files={"file": ("sanad.pdf", b"%PDF-1.4 Bar Council License D/401/2013", "application/pdf")},
    ).status_code == 200
    assert client.patch(
        f"/api/v1/admin/lawyers/{prof['lawyer_id']}/verify",
        headers=_hdr(admin_tok),
        json={"verification_status": "verified", "verification_notes": "Verified license"},
    ).status_code == 200
    firm = client.post(
        "/api/v1/firms",
        headers=_hdr(s_tok),
        json={"name": "Sharma Chambers", "city": "New Delhi"},
    ).json()

    # Configure lawyer consultation availability (next Monday 10:00-12:00 UTC)
    now = datetime.now(timezone.utc)
    days_until_mon = (0 - now.weekday()) % 7 or 7
    target_mon = (now + timedelta(days=days_until_mon)).date()
    slot_dt = datetime(target_mon.year, target_mon.month, target_mon.day, 10, 0, tzinfo=timezone.utc)
    assert client.post(
        "/api/v1/consultations/availability",
        headers=_hdr(s_tok),
        json={"day_of_week": 0, "start_time": "10:00", "end_time": "12:00", "slot_duration_minutes": 30, "timezone": "UTC"},
    ).status_code == 201

    # ------------------------------------------------------------------
    # WORKFLOW A & E: Public user -> Discovery -> Consultation -> Accept -> Messaging -> Sharing -> AI Summary
    # ------------------------------------------------------------------
    pub = _register(client, name="Rohan Verma", email="rohan@audit.in", role="public_user")
    p_tok = pub["access_token"]

    match_res = client.post(
        "/api/v1/discovery/match",
        json={
            "problem_description": "Police registered FIR u/s 318 BNS cheating and I need anticipatory bail immediately.",
            "location": "New Delhi",
            "language": "Hindi",
            "consultation_mode": "online",
        },
    )
    assert match_res.status_code == 200
    assert match_res.json()["matches"][0]["lawyer"]["lawyer_id"] == prof["lawyer_id"]

    cons = client.post(
        "/api/v1/consultations",
        headers=_hdr(p_tok),
        json={
            "lawyer_id": prof["lawyer_id"],
            "consultation_date": slot_dt.isoformat(),
            "mode": "online",
            "details": "FIR No. 118/2026 dated 12-01-2026 under Section 318 BNS regarding invoice dispute of Rs. 4,50,000.",
        },
    )
    assert cons.status_code == 201, cons.text
    cons_id = cons.json()["consultation_id"]

    acc = client.patch(
        f"/api/v1/consultations/{cons_id}/respond",
        headers=_hdr(s_tok),
        json={"status": "accepted", "notes": "Confirmed consultation slot."},
    )
    assert acc.status_code == 200 and acc.json()["status"] == "accepted"

    msg = client.post(
        f"/api/v1/consultations/{cons_id}/messages",
        headers=_hdr(p_tok),
        json={"body": "Uploading copy of FIR and bank ledger for review."},
    )
    assert msg.status_code == 201

    c_doc = client.post(
        f"/api/v1/consultations/{cons_id}/documents/upload",
        headers=_hdr(p_tok),
        files={"file": ("client_fir.txt", b"FIR No 118/2026 dated 12-01-2026 Sec 318 BNS dispute Rs. 4,50,000.", "text/plain")},
    )
    assert c_doc.status_code == 201

    ai_sum = client.post(f"/api/v1/consultations/{cons_id}/ai-summary", headers=_hdr(s_tok))
    assert ai_sum.status_code == 200
    assert ai_sum.json()["disclaimer"] and len(ai_sum.json()["suggested_questions"]) >= 1

    # ------------------------------------------------------------------
    # WORKFLOW B: Case -> Upload/OCR -> Intelligence Pipeline -> Draft -> Approval -> Export
    # ------------------------------------------------------------------
    case = client.post(
        "/api/v1/cases",
        headers=_hdr(s_tok),
        json={
            "title": "State vs Rohan Verma Bail & Quashing",
            "category": "Criminal Law",
            "client_name": "Rohan Verma",
            "court_name": "High Court of Delhi",
            "case_number": "BAIL APPLN/902/2026",
            "description": "Anticipatory bail u/s 482 BNSS arising from commercial invoice dispute Rs. 4,50,000.",
        },
    ).json()
    cid = case["case_id"]

    up_doc = client.post(
        f"/api/v1/documents/case/{cid}/upload",
        headers=_hdr(s_tok),
        data={"doc_type": "FIR"},
        files={"file": ("fir_118.txt", b"FIRST INFORMATION REPORT\nIncident Date: 12-01-2026. Section 318 BNS cheating Rs. 4,50,000.", "text/plain")},
    )
    assert up_doc.status_code == 201
    open_doc_id = up_doc.json()["document_id"]

    up_restricted = client.post(
        f"/api/v1/documents/case/{cid}/upload",
        headers=_hdr(s_tok),
        data={"doc_type": "Legal Notice"},
        files={"file": ("senior_strategy.txt", b"CONFIDENTIAL STRATEGY SECRET-ALPHA-999: Senior Eyes Only.", "text/plain")},
    )
    assert up_restricted.status_code == 201
    secret_doc_id = up_restricted.json()["document_id"]

    assert client.post(f"/api/v1/agents/cases/{cid}/understand", headers=_hdr(s_tok), json={}).status_code == 201
    assert client.post(f"/api/v1/agents/cases/{cid}/evidence-map", headers=_hdr(s_tok), json={}).status_code == 201
    assert client.post(f"/api/v1/agents/cases/{cid}/research", headers=_hdr(s_tok), json={}).status_code == 201

    draft = client.post(
        f"/api/v1/drafts/cases/{cid}/generate",
        headers=_hdr(s_tok),
        json={"document_type": "Bail Application", "language": "English", "instructions": "Seek anticipatory bail u/s 482 BNSS."},
    )
    assert draft.status_code == 201, draft.text
    did = draft.json()["draft_id"]
    assert client.patch(f"/api/v1/drafts/{did}", headers=_hdr(s_tok), json={
        "draft_content": "Reviewed bail application. Counsel confirmed all facts and annexures.",
        "submit_for_review": True,
    }).status_code == 200

    assert client.post(
        f"/api/v1/drafts/{did}/review",
        headers=_hdr(s_tok),
        json={"review_status": "approved", "review_notes": "Verified grounds and annexures."},
    ).status_code == 200
    exp_docx = client.get(f"/api/v1/drafts/{did}/export?format=docx", headers=_hdr(s_tok))
    exp_pdf = client.get(f"/api/v1/drafts/{did}/export?format=pdf", headers=_hdr(s_tok))
    assert exp_docx.status_code == 200 and exp_docx.content.startswith(b"PK")
    assert exp_pdf.status_code == 200 and exp_pdf.content.startswith(b"%PDF")

    # ------------------------------------------------------------------
    # WORKFLOW C: Senior -> Junior OTP Onboarding -> Restricted ACL -> Task -> Progress -> Senior Review
    # ------------------------------------------------------------------
    junior = _register(client, name="Junior Adv. Kabir", email="kabir@audit.in", role="junior")
    j_tok = junior["access_token"]
    j_uid = junior["user"]["user_id"]

    ob = client.post(
        "/api/v1/onboarding/request",
        headers=_hdr(j_tok),
        json={
            "enrollment_no": "D/JR/2026",
            "bar_council": "Bar Council of Delhi",
            "specialization": "Criminal Law",
            "location": "New Delhi",
            "senior_identifier": "D/401/2013",
        },
    )
    assert ob.status_code == 201
    ob_id = ob.json()["onboarding_id"]
    otp = get_last_dispatched_otp_for_test(onboarding_id=ob_id, senior_email="senior@audit.in")
    assert otp is not None

    assert client.post(
        f"/api/v1/onboarding/{ob_id}/document",
        headers=_hdr(j_tok),
        files={"file": ("jr_cert.txt", b"Bar Council Certificate Enrollment D/JR/2026", "text/plain")},
    ).status_code == 200
    ver_ob = client.post(
        f"/api/v1/onboarding/{ob_id}/senior-verify-otp",
        headers=_hdr(s_tok),
        json={"otp": otp, "approve": True},
    )
    assert ver_ob.status_code == 200
    assert ver_ob.json()["otp_status"] == "otp_verified"
    assert ver_ob.json()["linked_status"] == "linked"

    assert client.post(
        f"/api/v1/cases/{cid}/members",
        headers=_hdr(s_tok),
        json={"email": "kabir@audit.in", "role": "junior_counsel", "access_status": "active"},
    ).status_code == 201

    # Restrict secret_doc_id explicitly from Junior & create private senior note
    assert client.put(
        f"/api/v1/documents/{secret_doc_id}/permissions",
        headers=_hdr(s_tok),
        json={"user_id": j_uid, "can_view": False, "can_download": False, "can_edit": False, "can_share": False},
    ).status_code == 200
    priv_note = client.post(
        f"/api/v1/notes/case/{cid}",
        headers=_hdr(s_tok),
        json={"title": "Restricted Note", "note_text": "NOTE-SECRET-777", "visibility": "private"},
    ).json()

    # Junior blocked from restricted document, restricted note & restricted RAG leakage!
    assert client.get(f"/api/v1/documents/{secret_doc_id}/download", headers=_hdr(j_tok)).status_code == 403
    assert client.get(f"/api/v1/notes/{priv_note['note_id']}/download", headers=_hdr(j_tok)).status_code == 403
    rag_j = client.post(f"/api/v1/rag/cases/{cid}/query", headers=_hdr(j_tok), json={"query": "SECRET-ALPHA-999", "top_k": 5})
    assert rag_j.status_code == 200
    assert "SECRET-ALPHA-999" not in rag_j.json()["answer"]

    # Task lifecycle: Senior assigns -> Junior moves to under_review -> Senior approves
    task = client.post(
        f"/api/v1/workflow/cases/{cid}/tasks",
        headers=_hdr(s_tok),
        json={"title": "Prepare Annexure Index", "assigned_to": j_uid, "priority": "high"},
    ).json()
    tid = task["task_id"]
    assert client.patch(f"/api/v1/workflow/tasks/{tid}", headers=_hdr(j_tok), json={"status": "under_review"}).json()["status"] == "under_review"
    assert client.post(f"/api/v1/workflow/tasks/{tid}/review", headers=_hdr(s_tok), json={"decision": "completed", "review_notes": "Complete."}).json()["status"] == "completed"

    # ------------------------------------------------------------------
    # WORKFLOW D: Hearing -> Deadline -> Reminder Dispatch -> Case Timeline
    # ------------------------------------------------------------------
    h_dt = (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat()
    hearing = client.post(
        f"/api/v1/workflow/cases/{cid}/hearings",
        headers=_hdr(s_tok),
        json={"court_name": "High Court of Delhi", "hearing_date": h_dt, "date_confirmation_status": "confirmed", "hearing_type": "Bail Arguments", "purpose": "Anticipatory bail hearing arguments"},
    )
    assert hearing.status_code == 201
    deadline = client.post(
        f"/api/v1/workflow/cases/{cid}/deadlines",
        headers=_hdr(s_tok),
        json={"title": "File Reply Affidavit", "deadline_type": "filing", "due_at": h_dt, "priority": "urgent"},
    )
    assert deadline.status_code == 201

    rem = client.post("/api/v1/workflow/reminders/dispatch", headers=_hdr(s_tok))
    assert rem.status_code == 200 and rem.json()["deadline_reminders_sent"] >= 1

    timeline = client.get(f"/api/v1/workflow/cases/{cid}/timeline", headers=_hdr(s_tok))
    assert timeline.status_code == 200
    ev_types = {e["event_type"] for e in timeline.json()}
    assert len(ev_types) >= 2

    # ------------------------------------------------------------------
    # WORKFLOW F: User Privacy Consent -> Export -> Correction/Erasure DSR -> Audit
    # ------------------------------------------------------------------
    assert client.post("/api/v1/compliance/consent", headers=_hdr(p_tok), json={"purpose": "ai_assisted_analysis", "granted": True}).status_code == 201
    dsr = client.post(
        "/api/v1/compliance/dsr",
        headers=_hdr(p_tok),
        json={"request_type": "correction", "details": "Correct spelling of middle name"},
    ).json()
    assert client.patch(
        f"/api/v1/compliance/dsr/{dsr['request_id']}",
        headers=_hdr(admin_tok),
        json={"status": "completed", "response_summary": "Profile updated cleanly"},
    ).json()["status"] == "completed"
    my_exp = client.get("/api/v1/compliance/my-data-export", headers=_hdr(p_tok))
    assert my_exp.status_code == 200 and my_exp.json()["email"] == "rohan@audit.in" and my_exp.json()["consultation_count"] == 1

    with SessionLocal() as db:
        actions = {row.action for row in db.query(AuditLog).all()}
        notifs = db.query(Notification).count()
        assert {
            "USER_REGISTERED",
            "CONSULTATION_REQUESTED",
            "AI_DRAFT_REVIEWED",
            "AI_DRAFT_EXPORTED",
            "ONBOARDING_OTP_VERIFIED",
            "DOCUMENT_ACCESS_DENIED",
            "NOTE_ACCESS_DENIED",
            "DPDP_DSR_PROCESSED",
        }.issubset(actions)
        assert notifs >= 2


def test_regression_llm_citations_never_marked_verified_and_cookie_refresh_csrf(audit_env, monkeypatch: pytest.MonkeyPatch):
    client, SessionLocal = audit_env

    # 1. Regression Fix #1: Fabricated OpenRouter LLM precedents must NEVER be rubber-stamped "verified"
    senior = _register(client, name="Adv. Citation Guard", email="cit@audit.in", role="senior")
    tok = senior["access_token"]
    cid = client.post(
        "/api/v1/cases",
        headers=_hdr(tok),
        json={"title": "LLM Hallucination Guard Case", "category": "Criminal Law", "court_name": "High Court", "case_number": "CRL/10/2026"},
    ).json()["case_id"]
    client.post(
        f"/api/v1/documents/case/{cid}/upload",
        headers=_hdr(tok),
        data={"doc_type": "FIR"},
        files={"file": ("facts.txt", b"Simple payment dispute dated 01-03-2026 for Rs. 1,00,000.", "text/plain")},
    )

    # Inject a mocked LLM response containing a completely fabricated case & uncorroborated statute
    def _fake_llm_research(*_args, **_kwargs):
        return {
            "research_summary": "Mocked external LLM research output.",
            "applicable_laws": [
                {"statute": "Fabricated AI Statute 2099", "section": "Sec. 999", "relevance": "Invented section"}
            ],
            "precedents": [
                {
                    "case_title": "Hallucinated Petitioner v. Imaginary Union",
                    "citation": "(2098) 12 SCC 999",
                    "court": "Supreme Court of India",
                    "legal_principle": "Invented legal rule.",
                    "applicability": "Invented applicability.",
                }
            ],
            "recommended_arguments": ["Verify authorities carefully."],
        }

    monkeypatch.setattr("app.agents.legal_research_agent.call_openrouter_json", _fake_llm_research)
    res_run = client.post(f"/api/v1/agents/cases/{cid}/research", headers=_hdr(tok), json={})
    assert res_run.status_code == 201
    assert res_run.json()["parsed_output"]["engine_source"] == "openrouter_llm"

    draft_res = client.post(
        f"/api/v1/drafts/cases/{cid}/generate",
        headers=_hdr(tok),
        json={"document_type": "Legal Opinion", "language": "English", "instructions": "Review legal position."},
    )
    assert draft_res.status_code == 201, draft_res.text
    vr = draft_res.json()["validation_report"]
    assert draft_res.json()["validation_status"] == "contains_unverified_citations"
    assert any("Hallucinated Petitioner" in u or "2098" in u or "Fabricated AI Statute" in u for u in vr["unverified_citations"])
    assert not any(c["status"] == "verified" and "Hallucinated" in c["citation"] for c in vr["citation_checks"])

    # 2. Regression Fix #3: Cookie-only POST /api/v1/auth/refresh enforces X-CSRF-Token
    csrf_cookie = client.cookies.get("nyaya_csrf_token")
    assert csrf_cookie
    assert client.post("/api/v1/auth/refresh").status_code == 403
    ok_ref = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf_cookie})
    assert ok_ref.status_code == 200
    assert ok_ref.json()["access_token"]
