"""Automated Phase 11 Performance, Query Efficiency, Embedding Cache, Background Jobs, Observability & Concurrent Load Tests."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.metrics import clear_metrics
from app.core.permissions import Role
from app.core.rate_limit import clear_rate_limits
from app.core.security import hash_password
from app.db.models import User
from app.db.session import Base, get_db
from app.main import create_app
from app.services.embedding_service import clear_embedding_cache, embed_query


@pytest.fixture()
def p11_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_phase11_perf.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("OTP_DELIVERY_CHANNEL", "dev_sink")
    monkeypatch.setenv("BREVO_API_KEY", "")
    monkeypatch.setenv("LOGIN_RATE_LIMIT_PER_MINUTE", "200")
    get_settings.cache_clear()
    clear_rate_limits()
    clear_metrics()
    clear_embedding_cache()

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
                email="admin@p11.in",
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
        yield client, engine, TestingSessionLocal

    clear_metrics()
    clear_rate_limits()
    get_settings.cache_clear()


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def test_phase11_query_counts_pagination_embedding_cache_and_background_jobs(p11_env):
    client, engine, _ = p11_env
    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@p11.in", "password": "StrongAdmin#99"},
    ).json()["access_token"]
    senior_tok = client.post(
        "/api/v1/auth/register",
        json={"name": "Perf Senior", "email": "perf_s@p11.in", "password": "StrongUser#123", "role": "senior"},
    ).json()["access_token"]

    # Seed 8 cases with documents + 8 client profiles to test N+1 query elimination & pagination
    for i in range(8):
        c = client.post(
            "/api/v1/cases",
            headers=_hdr(senior_tok),
            json={"title": f"Perf Case #{i}", "category": "Civil Law", "client_name": f"Client {i}"},
        ).json()
        assert client.post(
            f"/api/v1/documents/case/{c['case_id']}/upload",
            headers=_hdr(senior_tok),
            data={"doc_type": "Notice"},
            files={"file": (f"doc_{i}.txt", f"Legal notice text number {i} for Section 138 NI Act.".encode(), "text/plain")},
        ).status_code == 201
        assert client.post(
            "/api/v1/workflow/clients",
            headers=_hdr(senior_tok),
            json={"full_name": f"CRM Client {i}", "email": f"c{i}@crm.in"},
        ).status_code == 201

    # 1. Verify Case List Pagination
    page1 = client.get("/api/v1/cases?limit=3&offset=0", headers=_hdr(senior_tok)).json()
    page2 = client.get("/api/v1/cases?limit=3&offset=3", headers=_hdr(senior_tok)).json()
    assert len(page1) == 3 and len(page2) == 3
    assert {c["case_id"] for c in page1}.isdisjoint({c["case_id"] for c in page2})

    # 2. Count SQL queries executed by batched Dashboard & Client List (must stay bounded, NOT O(N))
    q_count = {"n": 0}

    def _count_sql(*_args):
        q_count["n"] += 1

    event.listen(engine, "before_cursor_execute", _count_sql)
    try:
        q_count["n"] = 0
        dash = client.get("/api/v1/workflow/dashboard", headers=_hdr(senior_tok))
        assert dash.status_code == 200 and dash.json()["total_cases"] == 8
        dash_queries = q_count["n"]

        q_count["n"] = 0
        cl_list = client.get("/api/v1/workflow/clients", headers=_hdr(senior_tok))
        assert cl_list.status_code == 200 and len(cl_list.json()) == 8
        client_queries = q_count["n"]
    finally:
        event.remove(engine, "before_cursor_execute", _count_sql)

    # With 8 cases & 8 clients, batched queries execute far below 20 statements
    assert dash_queries <= 15, f"Dashboard SQL count too high: {dash_queries}"
    assert client_queries <= 6, f"Client list SQL count too high (N+1?): {client_queries}"

    # 3. Embedding cache speedup benchmark (repeated legal queries hit LRU cache)
    clear_embedding_cache()
    t0 = time.perf_counter()
    for idx in range(50):
        embed_query(f"Anticipatory bail conditions under BNSS query #{idx}")
    uncached_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    for idx in range(50):
        embed_query(f"Anticipatory bail conditions under BNSS query #{idx}")
    cached_ms = (time.perf_counter() - t1) * 1000.0
    print(f"\nPHASE11_EMBED_CACHE uncached_50={uncached_ms:.2f}ms cached_50={cached_ms:.2f}ms")
    assert cached_ms < uncached_ms

    # 4. Background Job Queue: deduplication, retry -> failed, reminder job execution, and metrics
    j1 = client.post(
        "/api/v1/system/jobs",
        headers=_hdr(admin_tok),
        json={"job_type": "dispatch_workflow_reminders", "dedup_key": "rem-batch-1"},
    ).json()
    j1_dup = client.post(
        "/api/v1/system/jobs",
        headers=_hdr(admin_tok),
        json={"job_type": "dispatch_workflow_reminders", "dedup_key": "rem-batch-1"},
    ).json()
    assert j1["job_id"] == j1_dup["job_id"]

    j_fail = client.post(
        "/api/v1/system/jobs",
        headers=_hdr(admin_tok),
        json={"job_type": "noop_health_job", "max_attempts": 1, "payload": {"force_fail": True}},
    ).json()
    proc = client.post("/api/v1/system/jobs/process", headers=_hdr(admin_tok)).json()
    assert proc["completed"] >= 1 and proc["failed"] == 1

    jobs = client.get("/api/v1/system/jobs", headers=_hdr(admin_tok)).json()
    assert any(j["job_id"] == j_fail["job_id"] and j["status"] == "failed" for j in jobs)

    metrics = client.get("/api/v1/system/metrics", headers=_hdr(admin_tok)).json()
    assert metrics["total_requests"] >= 10
    assert "overall_p95_ms" in metrics and "overall_p99_ms" in metrics


def test_phase11_concurrent_load_benchmark(p11_env):
    client, _engine, _ = p11_env
    senior = client.post(
        "/api/v1/auth/register",
        json={"name": "Load Lawyer", "email": "load@p11.in", "password": "StrongUser#123", "role": "senior"},
    ).json()
    tok = senior["access_token"]
    cid = client.post(
        "/api/v1/cases",
        headers=_hdr(tok),
        json={"title": "Concurrent Load Case", "category": "Criminal Law"},
    ).json()["case_id"]
    client.post(
        f"/api/v1/documents/case/{cid}/upload",
        headers=_hdr(tok),
        data={"doc_type": "FIR"},
        files={"file": ("load_fir.txt", b"Section 482 BNSS bail application load benchmark document.", "text/plain")},
    )

    latencies_ms: list[float] = []
    errors = 0

    def _worker(i: int) -> tuple[float, int]:
        op = i % 4
        t0 = time.perf_counter()
        if op == 0:
            r = client.get("/api/v1/workflow/dashboard", headers=_hdr(tok))
        elif op == 1:
            r = client.get(f"/api/v1/cases/{cid}", headers=_hdr(tok))
        elif op == 2:
            r = client.post(
                f"/api/v1/rag/cases/{cid}/query",
                headers=_hdr(tok),
                json={"query": "anticipatory bail bnss", "top_k": 3},
            )
        else:
            r = client.get("/api/v1/workflow/notifications", headers=_hdr(tok))
        return (time.perf_counter() - t0) * 1000.0, r.status_code

    total_reqs = 48
    t_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=8) as pool:
        for dur_ms, code in pool.map(_worker, range(total_reqs)):
            latencies_ms.append(dur_ms)
            if code >= 400:
                errors += 1
    total_sec = max(0.001, time.perf_counter() - t_start)

    lat_sorted = sorted(latencies_ms)
    rps = total_reqs / total_sec
    avg_ms = sum(lat_sorted) / len(lat_sorted)
    p95_ms = lat_sorted[min(len(lat_sorted) - 1, math.ceil(0.95 * len(lat_sorted)) - 1)]
    p99_ms = lat_sorted[min(len(lat_sorted) - 1, math.ceil(0.99 * len(lat_sorted)) - 1)]
    err_rate = errors / total_reqs

    print(
        f"\nPHASE11_LOAD_BENCHMARK workers=8 reqs={total_reqs} rps={rps:.2f} "
        f"avg_ms={avg_ms:.2f} p95_ms={p95_ms:.2f} p99_ms={p99_ms:.2f} error_rate={err_rate:.3f}"
    )
    assert err_rate == 0.0


def test_two_workers_claim_only_once(p11_env, monkeypatch):
    from app.services import job_queue_service as jobs
    from threading import Barrier
    _, engine, sessions = p11_env
    with sessions() as db:
        jobs.enqueue_job(db, job_type="noop_health_job")
    gate = Barrier(2, timeout=15)
    executions = []

    def sync_reads(conn, cursor, statement, parameters, context, many):
        if statement.lstrip().startswith("SELECT") and "ORDER BY background_jobs.job_id" in statement:
            gate.wait()

    def run():
        with sessions() as db:
            return jobs.process_pending_jobs(db)["completed"]

    event.listen(engine, "after_cursor_execute", sync_reads)
    monkeypatch.setattr(jobs, "_execute_job_row", lambda db, job: executions.append(job.job_id) or "ok")
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: run(), range(2)))
        assert sorted(results) == [0, 1]
        assert len(executions) == 1
    finally:
        event.remove(engine, "after_cursor_execute", sync_reads)
