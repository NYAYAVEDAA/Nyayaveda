"""Phase 5 Multi-Agent AI Orchestration tests covering registry, planning, parallel waves, validation, recovery, approval & security."""

from pathlib import Path
import time

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.agents.orchestrator import build_execution_plan, validate_consolidated_outputs
from app.core.config import get_settings
from app.core.rate_limit import clear_rate_limits
from app.db.models import AuditLog
from app.db.session import Base, get_db
from app.main import create_app
from app.schemas.orchestration import PlannedTask, SharedCaseContext
from app.services.otp_delivery import clear_otp_outbox


@pytest.fixture()
def orch_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_phase5_orch.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("DATA_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-super-strong-jwt-secret-key-at-least-32-chars")
    monkeypatch.setenv("OTP_PEPPER", "test-only-otp-pepper-at-least-32-chars-long-005")
    monkeypatch.setenv("OTP_DELIVERY_CHANNEL", "dev_sink")
    monkeypatch.setenv("BREVO_API_KEY", "")
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("ORCHESTRATOR_MAX_RETRIES", "2")
    monkeypatch.setenv("ORCHESTRATOR_TASK_TIMEOUT_SECONDS", "15.0")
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
    clear_otp_outbox()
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


def test_registry_task_planning_and_output_validation(orch_env):
    client, _ = orch_env
    senior = _register(client, name="Senior Reg", email="sreg@p5.in", role="senior")

    reg = client.get("/api/v1/orchestrator/registry", headers=_hdr(senior["access_token"]))
    assert reg.status_code == 200
    keys = {a["agent_key"] for a in reg.json()}
    assert keys == {"case_understanding", "evidence_mapping", "gap_contradiction", "legal_research", "legal_drafting"}

    # Selective planning: contradictions request must NOT pull research or drafting
    intent1, plan1 = build_execution_plan("Detect contradictions and gaps across dates and amounts")
    assert [t.agent_key for t in plan1] == ["case_understanding", "gap_contradiction"]

    # Draft + full analysis pulls dependencies in DAG order
    intent2, plan2 = build_execution_plan("Analyze this case and prepare a bail draft")
    assert intent2 == "analyze_and_draft"
    assert [t.agent_key for t in plan2] == [
        "case_understanding",
        "evidence_mapping",
        "gap_contradiction",
        "legal_research",
        "legal_drafting",
    ]

    # Output validation catches unverified source references
    bad_plan = [PlannedTask(task_id="t1", agent_key="case_understanding", agent_name="CaseUnderstandingAgent", purpose="p", status="completed")]
    bad_ctx = SharedCaseContext(case_id=1, user_id=1, authorized_doc_ids=[1], authorized_doc_names=["fir.txt"])
    bad_out = {
        "case_understanding": {
            "executive_summary": "ok",
            "timeline": [{"date": "01-01-2026", "event": "x", "source_document": "unauthorized_secret.pdf", "page_no": 1}],
            "engine_source": "deterministic_nlp",
        }
    }
    report = validate_consolidated_outputs(plan=bad_plan, outputs=bad_out, ctx=bad_ctx)
    assert report.document_refs_verified is False
    assert report.is_valid is False


def test_orchestrator_full_workflow_approval_acl_and_audit(orch_env):
    client, SessionLocal = orch_env
    senior = _register(client, name="Senior Orch", email="so@p5.in", role="senior")
    junior = _register(client, name="Junior Orch", email="jo@p5.in", role="junior")
    outsider = _register(client, name="Outsider Lawyer", email="out@p5.in", role="senior")

    firm = client.post("/api/v1/firms", headers=_hdr(senior["access_token"]), json={"name": "Orch Chambers"}).json()
    case = client.post(
        "/api/v1/cases",
        headers=_hdr(senior["access_token"]),
        json={
            "firm_id": firm["firm_id"],
            "title": "State vs. Arjun Rao",
            "category": "Criminal",
            "description": "Anticipatory bail matter for disputed commercial invoice",
        },
    ).json()
    cid = case["case_id"]
    client.post(
        f"/api/v1/cases/{cid}/members",
        headers=_hdr(senior["access_token"]),
        json={"email": "jo@p5.in", "role": "junior_counsel", "access_status": "active"},
    )

    assert (
        client.post(
            f"/api/v1/documents/case/{cid}/upload",
            headers=_hdr(senior["access_token"]),
            files={"file": ("fir.txt", b"FIRST INFORMATION REPORT\nOn 01-05-2026 alleged unpaid Rs. 5,00,000.", "text/plain")},
        ).status_code
        == 201
    )
    sec_doc = client.post(
        f"/api/v1/documents/case/{cid}/upload",
        headers=_hdr(senior["access_token"]),
        files={"file": ("secret_memo.txt", b"PRIVATE STRATEGY\nPayment receipt settled Rs. 4,50,000 on 10-06-2026.", "text/plain")},
    ).json()
    client.put(
        f"/api/v1/documents/{sec_doc['document_id']}/permissions",
        headers=_hdr(senior["access_token"]),
        json={"user_id": junior["user"]["user_id"], "can_view": False, "can_download": False},
    )

    # 1. Cross-case isolation: outsider blocked (403)
    assert (
        client.post(
            f"/api/v1/orchestrator/cases/{cid}/run",
            headers=_hdr(outsider["access_token"]),
            json={"request_text": "Analyze this case"},
        ).status_code
        == 403
    )

    # 2. Senior runs "Analyze this case and prepare a legal draft" with approval gate
    run_res = client.post(
        f"/api/v1/orchestrator/cases/{cid}/run",
        headers=_hdr(senior["access_token"]),
        json={
            "request_text": "Analyze this case and prepare a legal draft",
            "document_type": "Bail Application",
            "require_approval_before_draft": True,
        },
    )
    assert run_res.status_code == 201
    odata = run_res.json()
    oid = odata["orchestration_id"]
    assert odata["status"] == "waiting_for_review"
    assert odata["review_status"] == "unverified"
    assert sec_doc["document_id"] in odata["shared_context"]["authorized_doc_ids"]

    plan_map = {t["agent_key"]: t for t in odata["execution_plan"]}
    assert plan_map["case_understanding"]["status"] == "completed"
    assert plan_map["evidence_mapping"]["status"] == "completed"
    assert plan_map["gap_contradiction"]["status"] == "completed"
    assert plan_map["legal_research"]["status"] == "completed"
    assert plan_map["legal_drafting"]["status"] == "waiting_for_approval"

    # Junior cannot access orchestration referencing restricted Senior doc or approve it (403)
    assert client.get(f"/api/v1/orchestrator/{oid}", headers=_hdr(junior["access_token"])).status_code == 403
    assert client.get(f"/api/v1/orchestrator/cases/{cid}/runs", headers=_hdr(junior["access_token"])).json() == []
    assert (
        client.post(
            f"/api/v1/orchestrator/{oid}/approve",
            headers=_hdr(junior["access_token"]),
            json={"decision": "approved"},
        ).status_code
        == 403
    )

    # 3. Senior approves -> verifies analytical runs & executes pending legal_drafting!
    app_res = client.post(
        f"/api/v1/orchestrator/{oid}/approve",
        headers=_hdr(senior["access_token"]),
        json={"decision": "approved", "review_notes": "Verified chronology & sections.", "execute_pending_draft": True},
    )
    assert app_res.status_code == 200
    adata = app_res.json()
    assert adata["status"] == "completed"
    assert adata["review_status"] == "approved"
    assert adata["shared_context"]["draft_id"] is not None
    assert all(t["status"] == "completed" for t in adata["execution_plan"])

    # Audit log verification
    with SessionLocal() as db:
        actions = {
            l.action
            for l in db.scalars(select(AuditLog).order_by(AuditLog.log_id.desc())).all()
        }
        assert "ORCHESTRATION_STARTED" in actions
        assert "ORCHESTRATION_APPROVED" in actions
        assert "ORCHESTRATION_COMPLETED" in actions


def test_orchestrator_retries_partial_failure_timeout_and_cancellation(orch_env, monkeypatch: pytest.MonkeyPatch):
    client, _ = orch_env
    senior = _register(client, name="Senior Rec", email="srec@p5.in", role="senior")
    cid = client.post(
        "/api/v1/cases",
        headers=_hdr(senior["access_token"]),
        json={"title": "Failure & Retry Test Case", "category": "Corporate"},
    ).json()["case_id"]
    client.post(
        f"/api/v1/documents/case/{cid}/upload",
        headers=_hdr(senior["access_token"]),
        files={"file": ("contract.txt", b"AGREEMENT\nContract signed on 01-02-2026 for Rs. 2,00,000.", "text/plain")},
    )

    # 1. Transient failure succeeds on retry (2 transient failures, succeeds on 3rd attempt)
    from app.agents import legal_research_agent

    real_research = legal_research_agent.execute_legal_research
    calls = {"n": 0}

    def _flaky_research(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise ConnectionError("Simulated transient research timeout")
        return real_research(*args, **kwargs)

    monkeypatch.setattr("app.agents.legal_research_agent.execute_legal_research", _flaky_research)
    flaky_res = client.post(
        f"/api/v1/orchestrator/cases/{cid}/run",
        headers=_hdr(senior["access_token"]),
        json={"request_text": "Analyze contract and do legal research"},
    )
    assert flaky_res.status_code == 201
    fdata = flaky_res.json()
    assert fdata["status"] == "completed"
    res_task = next(t for t in fdata["execution_plan"] if t["agent_key"] == "legal_research")
    assert res_task["attempts"] == 3

    # 2. Permanent failure of one independent agent preserves partial results -> retry recovers without re-running completed tasks
    def _always_fail(*_args, **_kwargs):
        raise RuntimeError("Upstream research service unavailable")

    monkeypatch.setattr("app.agents.legal_research_agent.execute_legal_research", _always_fail)
    part_res = client.post(
        f"/api/v1/orchestrator/cases/{cid}/run",
        headers=_hdr(senior["access_token"]),
        json={"request_text": "Run complete full analysis of case", "require_approval_before_draft": False},
    )
    assert part_res.status_code == 201
    pdata = part_res.json()
    assert pdata["status"] == "partially_completed"
    pmap = {t["agent_key"]: t for t in pdata["execution_plan"]}
    assert pmap["case_understanding"]["status"] == "completed"
    assert pmap["evidence_mapping"]["status"] == "completed"
    assert pmap["gap_contradiction"]["status"] == "completed"
    assert pmap["legal_research"]["status"] == "failed"
    prev_ev_run_id = pmap["evidence_mapping"]["run_id"]

    # Fix legal research and retry failed tasks -> completed tasks keep exact same run_id!
    monkeypatch.setattr("app.agents.legal_research_agent.execute_legal_research", real_research)
    retried = client.post(
        f"/api/v1/orchestrator/{pdata['orchestration_id']}/retry",
        headers=_hdr(senior["access_token"]),
    )
    assert retried.status_code == 200
    rdata = retried.json()
    assert rdata["status"] == "completed"
    rmap = {t["agent_key"]: t for t in rdata["execution_plan"]}
    assert rmap["evidence_mapping"]["run_id"] == prev_ev_run_id
    assert rmap["legal_research"]["status"] == "completed"

    # 3. Timeout handling
    monkeypatch.setenv("ORCHESTRATOR_TASK_TIMEOUT_SECONDS", "2.0")
    monkeypatch.setenv("ORCHESTRATOR_MAX_RETRIES", "0")
    get_settings.cache_clear()

    def _slow_research(*_args, **_kwargs):
        time.sleep(2.25)
        return real_research(*_args, **_kwargs)

    monkeypatch.setattr("app.agents.legal_research_agent.execute_legal_research", _slow_research)
    to_res = client.post(
        f"/api/v1/orchestrator/cases/{cid}/run",
        headers=_hdr(senior["access_token"]),
        json={"request_text": "Run complete full analysis", "require_approval_before_draft": False},
    )
    assert to_res.status_code == 201
    assert to_res.json()["status"] == "partially_completed"
    assert "timed out" in next(
        t["error"] for t in to_res.json()["execution_plan"] if t["agent_key"] == "legal_research"
    ).lower()

    # 4. Cancellation of waiting_for_review orchestration
    monkeypatch.setenv("ORCHESTRATOR_TASK_TIMEOUT_SECONDS", "15.0")
    get_settings.cache_clear()
    monkeypatch.setattr("app.agents.legal_research_agent.execute_legal_research", real_research)

    wait_res = client.post(
        f"/api/v1/orchestrator/cases/{cid}/run",
        headers=_hdr(senior["access_token"]),
        json={"request_text": "Analyze this case and prepare a bail draft", "require_approval_before_draft": True},
    )
    assert wait_res.status_code == 201
    wid = wait_res.json()["orchestration_id"]
    can_res = client.post(f"/api/v1/orchestrator/{wid}/cancel", headers=_hdr(senior["access_token"]))
    assert can_res.status_code == 200
    assert can_res.json()["status"] == "cancelled"
    assert (
        client.post(
            f"/api/v1/orchestrator/{wid}/approve",
            headers=_hdr(senior["access_token"]),
            json={"decision": "approved"},
        ).status_code
        == 400
    )
