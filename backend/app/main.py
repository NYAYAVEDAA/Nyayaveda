"""FastAPI application entrypoint for NYAYAVEDA."""

from contextlib import asynccontextmanager
import logging
import time
import uuid

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.api.v1.router import api_router
from app.core.config import get_settings, validate_runtime_security
from app.core.metrics import record_request_metric
from app.core.permissions import Role
from app.core.rate_limit import get_rate_limit_backend
from app.core.security import hash_password
import app.db.models  # noqa: F401 — ensure all SQLAlchemy models are registered
from app.db.models import User
from app.db.session import Base, SessionLocal, _build_engine, _normalize_database_url, engine, get_db
from app.services.job_queue_service import request_worker_shutdown


def ensure_schema_extensions(target_engine=engine) -> None:
    """Safely add new columns to existing local/Postgres tables without wiping user data."""
    inspector = inspect(target_engine)
    table_names = set(inspector.get_table_names())

    with target_engine.begin() as conn:
        if "users" in table_names:
            cols = {col["name"] for col in inspector.get_columns("users")}
            if "token_version" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 1"))

        if "lawyer_profiles" in table_names:
            cols = {col["name"] for col in inspector.get_columns("lawyer_profiles")}
            if "languages" not in cols:
                conn.execute(
                    text(
                        "ALTER TABLE lawyer_profiles ADD COLUMN languages VARCHAR(255) NOT NULL DEFAULT 'English, Hindi'"
                    )
                )
            if "consultation_modes" not in cols:
                conn.execute(
                    text(
                        "ALTER TABLE lawyer_profiles ADD COLUMN consultation_modes VARCHAR(100) NOT NULL DEFAULT 'online, in_person'"
                    )
                )

        if "lawyer_onboarding" in table_names:
            cols = {col["name"] for col in inspector.get_columns("lawyer_onboarding")}
            if "otp_attempts" not in cols:
                conn.execute(text("ALTER TABLE lawyer_onboarding ADD COLUMN otp_attempts INTEGER NOT NULL DEFAULT 0"))
            if "otp_locked_until" not in cols:
                conn.execute(text("ALTER TABLE lawyer_onboarding ADD COLUMN otp_locked_until TIMESTAMP"))
            if "verified_at" not in cols:
                conn.execute(text("ALTER TABLE lawyer_onboarding ADD COLUMN verified_at TIMESTAMP"))

        if "case_reports" in table_names:
            cols = {col["name"] for col in inspector.get_columns("case_reports")}
            if "source_doc_ids" not in cols:
                conn.execute(text("ALTER TABLE case_reports ADD COLUMN source_doc_ids TEXT NOT NULL DEFAULT '[]'"))

        if "ai_runs" in table_names:
            cols = {col["name"] for col in inspector.get_columns("ai_runs")}
            if "review_status" not in cols:
                conn.execute(text("ALTER TABLE ai_runs ADD COLUMN review_status VARCHAR(40) NOT NULL DEFAULT 'unverified'"))
            if "reviewed_output_ref" not in cols:
                conn.execute(text("ALTER TABLE ai_runs ADD COLUMN reviewed_output_ref TEXT"))
            if "reviewed_by" not in cols:
                conn.execute(text("ALTER TABLE ai_runs ADD COLUMN reviewed_by INTEGER"))
            if "review_notes" not in cols:
                conn.execute(text("ALTER TABLE ai_runs ADD COLUMN review_notes TEXT"))
            if "reviewed_at" not in cols:
                conn.execute(text("ALTER TABLE ai_runs ADD COLUMN reviewed_at TIMESTAMP"))

        if "documents" in table_names:
            cols = {col["name"] for col in inspector.get_columns("documents")}
            if "firm_id" not in cols:
                conn.execute(text("ALTER TABLE documents ADD COLUMN firm_id INTEGER"))
            if "content_sha256" not in cols:
                conn.execute(text("ALTER TABLE documents ADD COLUMN content_sha256 VARCHAR(64)"))
            if "rag_status" not in cols:
                conn.execute(text("ALTER TABLE documents ADD COLUMN rag_status VARCHAR(50) NOT NULL DEFAULT 'pending'"))
            if "rag_error" not in cols:
                conn.execute(text("ALTER TABLE documents ADD COLUMN rag_error TEXT"))
            if "doc_metadata_json" not in cols:
                conn.execute(text("ALTER TABLE documents ADD COLUMN doc_metadata_json TEXT"))

        if "document_embeddings" in table_names:
            cols = (set(conn.execute(text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema=current_schema() AND table_name='document_embeddings'"
            )).scalars()) if target_engine.dialect.name == "postgresql" else
                    {col["name"] for col in inspector.get_columns("document_embeddings")})
            if "firm_id" not in cols:
                conn.execute(text("ALTER TABLE document_embeddings ADD COLUMN firm_id INTEGER"))
            if "owner_id" not in cols:
                conn.execute(text("ALTER TABLE document_embeddings ADD COLUMN owner_id INTEGER"))
            if "section_heading" not in cols:
                conn.execute(text("ALTER TABLE document_embeddings ADD COLUMN section_heading VARCHAR(255)"))
            if "embedding_vector" not in cols:
                conn.execute(text("ALTER TABLE document_embeddings ADD COLUMN embedding_vector TEXT"))
            if "embedding_model" not in cols:
                conn.execute(text("ALTER TABLE document_embeddings ADD COLUMN embedding_model VARCHAR(120) NOT NULL DEFAULT 'nyaya-legal-multilingual-v1'"))
            if "embedding_dim" not in cols:
                conn.execute(text("ALTER TABLE document_embeddings ADD COLUMN embedding_dim INTEGER NOT NULL DEFAULT 384"))
            if "token_count" not in cols:
                conn.execute(text("ALTER TABLE document_embeddings ADD COLUMN token_count INTEGER NOT NULL DEFAULT 0"))

        if "cases" in table_names:
            cols = {col["name"] for col in inspector.get_columns("cases")}
            if "client_id" not in cols:
                conn.execute(text("ALTER TABLE cases ADD COLUMN client_id INTEGER"))
            if "priority" not in cols:
                conn.execute(text("ALTER TABLE cases ADD COLUMN priority VARCHAR(20) NOT NULL DEFAULT 'medium'"))
            if "closed_at" not in cols:
                conn.execute(text("ALTER TABLE cases ADD COLUMN closed_at TIMESTAMP"))
            if "archived_at" not in cols:
                conn.execute(text("ALTER TABLE cases ADD COLUMN archived_at TIMESTAMP"))
            if "is_deleted" not in cols:
                conn.execute(text("ALTER TABLE cases ADD COLUMN is_deleted BOOLEAN NOT NULL DEFAULT FALSE"))

        if "consultations" in table_names:
            cols = {col["name"] for col in inspector.get_columns("consultations")}
            if "duration_minutes" not in cols:
                conn.execute(text("ALTER TABLE consultations ADD COLUMN duration_minutes INTEGER NOT NULL DEFAULT 30"))
            if "timezone" not in cols:
                conn.execute(text("ALTER TABLE consultations ADD COLUMN timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata'"))
            if "case_id" not in cols:
                conn.execute(text("ALTER TABLE consultations ADD COLUMN case_id INTEGER"))
            if "assigned_lawyer_id" not in cols:
                conn.execute(text("ALTER TABLE consultations ADD COLUMN assigned_lawyer_id INTEGER"))
            if "cancellation_reason" not in cols:
                conn.execute(text("ALTER TABLE consultations ADD COLUMN cancellation_reason TEXT"))
            if "reschedule_count" not in cols:
                conn.execute(text("ALTER TABLE consultations ADD COLUMN reschedule_count INTEGER NOT NULL DEFAULT 0"))
            if "ai_summary_json" not in cols:
                conn.execute(text("ALTER TABLE consultations ADD COLUMN ai_summary_json TEXT"))

        if "ai_drafts" in table_names:
            cols = {col["name"] for col in inspector.get_columns("ai_drafts")}
            if "jurisdiction" not in cols:
                conn.execute(text("ALTER TABLE ai_drafts ADD COLUMN jurisdiction VARCHAR(160) NOT NULL DEFAULT 'India - General'"))
            if "template_version" not in cols:
                conn.execute(text("ALTER TABLE ai_drafts ADD COLUMN template_version VARCHAR(40) NOT NULL DEFAULT '2.0.0'"))
            if "current_version" not in cols:
                conn.execute(text("ALTER TABLE ai_drafts ADD COLUMN current_version INTEGER NOT NULL DEFAULT 1"))
            if "validation_status" not in cols:
                conn.execute(text("ALTER TABLE ai_drafts ADD COLUMN validation_status VARCHAR(60) NOT NULL DEFAULT 'needs_information'"))
            if "validation_report_json" not in cols:
                conn.execute(text("ALTER TABLE ai_drafts ADD COLUMN validation_report_json TEXT NOT NULL DEFAULT '{}'"))
            if "source_references_json" not in cols:
                conn.execute(text("ALTER TABLE ai_drafts ADD COLUMN source_references_json TEXT NOT NULL DEFAULT '[]'"))
            if "clarification_questions_json" not in cols:
                conn.execute(text("ALTER TABLE ai_drafts ADD COLUMN clarification_questions_json TEXT NOT NULL DEFAULT '[]'"))
            if "approved_at" not in cols:
                conn.execute(text("ALTER TABLE ai_drafts ADD COLUMN approved_at TIMESTAMP"))

        if "plki_grants" in table_names:
            cols = {col["name"] for col in inspector.get_columns("plki_grants")}
            if "expires_at" not in cols:
                col_type = "TIMESTAMPTZ" if target_engine.dialect.name == "postgresql" else "TIMESTAMP"
                conn.execute(text(f"ALTER TABLE plki_grants ADD COLUMN expires_at {col_type} NULL"))

        index_ddl = (
            ("firm_members", "CREATE INDEX IF NOT EXISTS ix_firm_members_firm_user_status ON firm_members (firm_id, user_id, status)"),
            ("case_members", "CREATE INDEX IF NOT EXISTS ix_case_members_case_user_status ON case_members (case_id, user_id, access_status)"),
            ("document_permissions", "CREATE INDEX IF NOT EXISTS ix_doc_perms_doc_user_view ON document_permissions (document_id, user_id, can_view)"),
            ("note_permissions", "CREATE INDEX IF NOT EXISTS ix_note_perms_note_user_view ON note_permissions (note_id, user_id, can_view)"),
            ("lawyer_onboarding", "CREATE INDEX IF NOT EXISTS ix_onboarding_user_status ON lawyer_onboarding (user_id, approval_status)"),
            ("audit_logs", "CREATE INDEX IF NOT EXISTS ix_audit_logs_timestamp ON audit_logs (timestamp)"),
            ("documents", "CREATE INDEX IF NOT EXISTS ix_documents_case_sha256 ON documents (case_id, content_sha256)"),
            ("document_embeddings", "CREATE INDEX IF NOT EXISTS ix_embeddings_case_firm_doc ON document_embeddings (case_id, firm_id, document_id)"),
            ("orchestration_runs", "CREATE INDEX IF NOT EXISTS ix_orchestration_case_status ON orchestration_runs (case_id, status)"),
            ("draft_versions", "CREATE INDEX IF NOT EXISTS ix_draft_versions_draft_num ON draft_versions (draft_id, version_number)"),
            ("case_status_history", "CREATE INDEX IF NOT EXISTS ix_case_status_hist_case ON case_status_history (case_id, changed_at)"),
            ("court_hearings", "CREATE INDEX IF NOT EXISTS ix_court_hearings_case_date ON court_hearings (case_id, hearing_date)"),
            ("case_deadlines", "CREATE INDEX IF NOT EXISTS ix_case_deadlines_case_due ON case_deadlines (case_id, due_at)"),
            ("case_tasks", "CREATE INDEX IF NOT EXISTS ix_case_tasks_case_status ON case_tasks (case_id, status)"),
            ("case_activities", "CREATE INDEX IF NOT EXISTS ix_case_activities_case_created ON case_activities (case_id, created_at)"),
            ("notifications", "CREATE INDEX IF NOT EXISTS ix_notifications_user_read ON notifications (user_id, is_read, created_at)"),
            ("consultation_messages", "CREATE INDEX IF NOT EXISTS ix_consult_msg_conv_created ON consultation_messages (consultation_id, created_at)"),
            ("user_sessions", "CREATE INDEX IF NOT EXISTS ix_user_sessions_user_active ON user_sessions (user_id, is_active)"),
            ("privacy_consents", "CREATE INDEX IF NOT EXISTS ix_privacy_consents_user_purpose ON privacy_consents (user_id, purpose)"),
            ("background_jobs", "CREATE INDEX IF NOT EXISTS ix_bg_jobs_status_sched ON background_jobs (status, scheduled_for)"),
            ("cases", "CREATE INDEX IF NOT EXISTS ix_cases_owner_status_updated ON cases (owner_id, status, updated_at DESC)"),
            ("documents", "CREATE INDEX IF NOT EXISTS ix_documents_case_uploaded ON documents (case_id, uploaded_at DESC)"),
            ("ai_runs", "CREATE INDEX IF NOT EXISTS ix_ai_runs_case_agent_status ON ai_runs (case_id, agent, status)"),
            ("ai_drafts", "CREATE INDEX IF NOT EXISTS ix_ai_drafts_case_updated ON ai_drafts (case_id, updated_at DESC)"),
            ("audit_logs", "CREATE INDEX IF NOT EXISTS ix_audit_logs_user_action_ts ON audit_logs (user_id, action, timestamp DESC)"),
        )
        for tbl, stmt in index_ddl:
            if tbl in table_names:
                conn.execute(text(stmt))

        # PostgreSQL pgvector & tsvector GIN auto-provisioning when extension is available
        settings = get_settings()
        if target_engine.dialect.name == "postgresql" and settings.RAG_ENABLE_PGVECTOR and "document_embeddings" in table_names:
            has_vec = conn.execute(
                text("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
            ).scalar()
            if has_vec:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                cols = set(conn.execute(text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema=current_schema() AND table_name='document_embeddings'"
                )).scalars())
                if "embedding_vec" not in cols:
                    conn.execute(
                        text(f"ALTER TABLE document_embeddings ADD COLUMN embedding_vec vector({int(settings.EMBEDDING_DIM)})")
                    )
                conn.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_embeddings_vec_cosine "
                        "ON document_embeddings USING hnsw (embedding_vec vector_cosine_ops)"
                    )
                )


def seed_default_admin(session_factory=SessionLocal) -> None:
    """Create a bootstrap admin account only when explicitly enabled and non-empty password is set."""
    settings = get_settings()
    if not settings.SEED_DEFAULT_ADMIN or not settings.DEFAULT_ADMIN_PASSWORD:
        return
    with session_factory() as db:
        existing_admin = db.scalar(select(User).where(User.role == Role.ADMIN.value))
        if existing_admin is None:
            admin = User(
                name=settings.DEFAULT_ADMIN_NAME,
                email=settings.DEFAULT_ADMIN_EMAIL.lower(),
                password_hash=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
                role=Role.ADMIN.value,
                status="active",
                token_version=1,
            )
            db.add(admin)
            db.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    validate_runtime_security(settings)
    active_url, _ = _normalize_database_url(settings.DATABASE_URL)
    if str(engine.url) == active_url:
        active_engine = engine
        active_session_cls = SessionLocal
    else:
        active_engine = _build_engine()
        active_session_cls = sessionmaker(autocommit=False, autoflush=False, bind=active_engine)

    try:
        Base.metadata.create_all(bind=active_engine)
        ensure_schema_extensions(active_engine)
        seed_default_admin(active_session_cls)
        yield
    finally:
        request_worker_shutdown()
        if active_engine is not engine:
            active_engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Correlation-ID", "X-Session-Mode"],
    )

    from fastapi.exceptions import RequestValidationError

    @app.exception_handler(RequestValidationError)
    async def safe_validation_error(request: Request, exc: RequestValidationError):
        # Exclude Pydantic input, validator context and malformed body values.
        errors = []
        for e in exc.errors():
            location = [x if isinstance(x, int) or str(x).isidentifier() else "field" for x in e["loc"]]
            message = e["msg"] if e["type"] != "value_error" else "Check this field."
            if location and location[-1] in ("password", "new_password"):
                message = "Use at least 8 characters including uppercase, lowercase, number and symbol. Maximum 72 UTF-8 bytes."
            errors.append({"loc": location, "type": e["type"], "msg": message})
        return JSONResponse(status_code=422, content={"detail": errors})

    sec_logger = logging.getLogger("nyaya.security")

    @app.middleware("http")
    async def add_security_headers_and_limits(request: Request, call_next):
        correlation_id = uuid.uuid4().hex
        content_len = request.headers.get("content-length")
        if content_len and content_len.isdigit() and int(content_len) > settings.MAX_REQUEST_SIZE_BYTES:
            return JSONResponse(
                status_code=413,
                content={"detail": "Request payload exceeds maximum allowed size."},
                headers={"X-Correlation-ID": correlation_id},
            )

        t0 = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        route = getattr(request.scope.get("route"), "path", "unmatched")
        record_request_metric(
            method=request.method,
            path=route,
            status_code=response.status_code,
            duration_ms=elapsed_ms,
        )
        response.headers.setdefault("X-Correlation-ID", correlation_id)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        response.headers.setdefault("Content-Security-Policy", settings.CONTENT_SECURITY_POLICY)
        if settings.ENVIRONMENT == "production" or request.url.scheme == "https":
            response.headers.setdefault(
                "Strict-Transport-Security",
                f"max-age={settings.HSTS_MAX_AGE_SECONDS}; includeSubDomains",
            )
        if request.url.path.startswith(settings.API_V1_PREFIX):
            response.headers.setdefault("Cache-Control", "no-store")
        sec_logger.info(
            "corr_id=%s method=%s path=%s status=%s",
            correlation_id,
            request.method,
            route,
            response.status_code,
        )
        return response

    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get("/health", tags=["System"])
    def health_check():
        return {"status": "ok", "service": settings.APP_NAME, "version": settings.APP_VERSION}

    @app.get("/health/ready", tags=["System"])
    def readiness_check(db: Session = Depends(get_db)):
        db_ok = False
        try:
            db.execute(text("SELECT 1"))
            db_ok = True
        except Exception:
            db_ok = False
        rl_backend = get_rate_limit_backend()
        status_label = "ready" if db_ok else "degraded"
        code = 200 if db_ok else 503
        return JSONResponse(
            status_code=code,
            content={"status": status_label, "database": db_ok, "rate_limit_backend": rl_backend},
        )

    return app


app = create_app()
