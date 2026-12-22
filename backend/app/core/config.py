"""Application configuration settings with production security validation."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEFAULT_JWT = "dev-secret-change-me-in-production-32chars"
INSECURE_DEFAULT_OTP_PEPPER = "dev-otp-pepper-change-me-in-production-32chars"
INSECURE_DEFAULT_ADMIN_PW = "Admin@1234"


class Settings(BaseSettings):
    """Typed environment settings for NYAYAVEDA."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ENVIRONMENT: Literal["development", "test", "production"] = "development"
    SESSION_IDLE_MINUTES: int = Field(default=30, ge=2, le=1440)
    ALLOW_EXTERNAL_EMBEDDINGS: bool = False
    ENABLE_PLKI: bool = False
    ENABLE_PERSONAL_LIBRARY: bool = True
    ENABLE_SHARED_LIBRARY: bool = False
    ENABLE_VERIFIED_KNOWLEDGE: bool = True
    ENABLE_EXTERNAL_RESEARCH: bool = False
    ENABLE_KNOWLEDGE_DRAFTING: bool = False
    ENABLE_DRAFTING_STYLE_LEARNING: bool = True
    ENABLE_CITATION_VERIFICATION: bool = True
    ENABLE_LEGAL_AMENDMENT_TRACKING: bool = True
    ENABLE_KNOWLEDGE_SUFFICIENCY_CHECK: bool = True
    BRAVE_SEARCH_KEY: str = ""
    PLKI_PUBLIC_MODEL: bool = False
    PLKI_MAX_PDF_PAGES: int = 350
    PLKI_MAX_SCANNED_PAGES: int = 30
    REGISTER_RATE_LIMIT_PER_HOUR: int = 120
    APP_NAME: str = "NYAYAVEDA API"
    APP_VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "sqlite:///./nyaya_veda.db"
    RATE_LIMIT_BACKEND: Literal["memory", "postgres"] = "memory"

    JWT_SECRET_KEY: str = INSECURE_DEFAULT_JWT
    JWT_ALGORITHM: str = "HS256"
    JWT_ISSUER: str = "nyaya-veda"
    JWT_AUDIENCE: str = "nyaya-veda-api"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Encryption at rest (Fernet URL-safe base64 32-byte key + comma-separated rotated previous keys)
    DATA_ENCRYPTION_KEY: str = ""
    DATA_ENCRYPTION_PREVIOUS_KEYS: str = ""
    DATA_RETENTION_DAYS: int = 365

    # Cookie, CSRF, Header & Request Hardening (Phase 10)
    COOKIE_AUTH_ENABLED: bool = True
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    CSRF_ENFORCE_FOR_COOKIES: bool = True
    MAX_REQUEST_SIZE_BYTES: int = 12 * 1024 * 1024
    CONTENT_SECURITY_POLICY: str = (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self';"
    )
    HSTS_MAX_AGE_SECONDS: int = 31536000
    PRIVACY_NOTICE_VERSION: str = "2026.1-DPDP"

    STORAGE_DIR: str = "./storage"
    MAX_UPLOAD_SIZE_MB: int = 10

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Bootstrap admin (never seeded with default weak password in production)
    SEED_DEFAULT_ADMIN: bool = False
    DEFAULT_ADMIN_EMAIL: str = "admin@nyayaveda.in"
    DEFAULT_ADMIN_PASSWORD: str = INSECURE_DEFAULT_ADMIN_PW
    DEFAULT_ADMIN_NAME: str = "NYAYAVEDA Admin"

    # Login & OTP Security
    LOGIN_RATE_LIMIT_PER_MINUTE: int = 10
    OTP_PEPPER: str = INSECURE_DEFAULT_OTP_PEPPER
    OTP_EXPIRE_MINUTES: int = 15
    OTP_MAX_ATTEMPTS: int = 5
    OTP_LOCKOUT_MINUTES: int = 15
    OTP_REQUEST_RATE_LIMIT_PER_HOUR: int = 5
    ALLOW_DEV_OTP_PREVIEW: bool = False
    OTP_DELIVERY_CHANNEL: Literal["smtp", "webhook", "brevo", "dev_sink"] = "dev_sink"
    OTP_SMTP_HOST: str = ""
    OTP_SMTP_PORT: int = 587
    OTP_SMTP_USER: str = ""
    OTP_SMTP_PASSWORD: str = ""
    OTP_SMTP_FROM: str = "noreply@nyayaveda.in"
    OTP_WEBHOOK_URL: str = ""
    BREVO_API_KEY: str = ""
    BREVO_SENDER_EMAIL: str = "noreply@nyayaveda.in"
    BREVO_SENDER_NAME: str = "NYAYAVEDA"
    BREVO_API_URL: str = "https://api.brevo.com/v3/smtp/email"

    # OpenRouter / External LLM Privacy Controls & Sequential Routing
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_DEFAULT_MODEL: str = "nvidia/nemotron-3-ultra-550b-a55b:free"
    MODEL_NVIDIA_ULTRA: str = "nvidia/nemotron-3-ultra-550b-a55b:free"
    MODEL_CHINESE: str = "z-ai/glm-5.3:free"
    MODEL_GEMINI: str = "google/gemini-2.5-flash"
    MODEL_FREE_ROUTER: str = "openrouter/free"
    MODEL_NVIDIA_VL: str = "nvidia/nemotron-3.5-super-vl:free"
    GEMINI_API_KEY: str = ""
    GEMINI_API_BASE: str = "https://generativelanguage.googleapis.com/v1beta"
    ENABLE_MODEL_FALLBACK: bool = True
    MAX_MODEL_RETRIES: int = 2
    ALLOW_PAID_MODEL_FALLBACK: bool = False
    LLM_TIMEOUT_SECONDS: float = 25.0
    LLM_COOLDOWN_SECONDS: int = 60
    ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS: bool = False
    REDACT_PII_FOR_EXTERNAL_LLM: bool = True

    @field_validator("OPENROUTER_API_KEY", "GEMINI_API_KEY", mode="before")
    @classmethod
    def _normalize_openrouter_placeholder(cls, v: object) -> str:
        val = str(v or "").strip()
        if val.lower() in {
            "your_actual_key",
            "your_actual_api_key",
            "sk-or-v1-...",
            "changeme",
            "replace-with-openrouter-key",
        }:
            return ""
        return val

    # Phase 3: Advanced RAG, Chunking, Dense Embeddings & pgvector
    RAG_CHUNK_SIZE: int = 750
    RAG_CHUNK_OVERLAP: int = 120
    RAG_TOP_K_DEFAULT: int = 6
    RAG_MAX_CONTEXT_CHARS: int = 9000
    RAG_MIN_RELEVANCE_SCORE: float = 0.08
    RAG_ENABLE_PGVECTOR: bool = True
    EMBEDDING_PROVIDER: Literal["local_multilingual_dense", "local_transformer", "openai_compatible"] = "local_multilingual_dense"
    EMBEDDING_MODEL: str = "nyaya-legal-multilingual-v1"
    EMBEDDING_DIM: int = 384
    EMBEDDING_BATCH_SIZE: int = 32
    EMBEDDING_API_BASE: str = ""
    EMBEDDING_API_KEY: str = ""

    # Phase 5: Multi-Agent Orchestration Policies
    ORCHESTRATOR_TASK_TIMEOUT_SECONDS: float = 45.0
    ORCHESTRATOR_MAX_RETRIES: int = 2
    OCR_LANGUAGES: str = "eng+tel+hin+tam+kan+mal+ben"
    ORCHESTRATOR_MAX_STEPS: int = 10

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def storage_root_path(self) -> Path:
        path = Path(self.STORAGE_DIR).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def verification_storage_path(self) -> Path:
        path = self.storage_root_path / "verification_docs"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def documents_storage_path(self) -> Path:
        path = self.storage_root_path / "case_documents"
        path.mkdir(parents=True, exist_ok=True)
        return path


def validate_runtime_security(settings: Settings) -> None:
    """Fail fast if unsafe defaults are used when ENVIRONMENT == 'production'."""
    if settings.ENVIRONMENT != "production":
        return

    errors: list[str] = []
    from urllib.parse import urlsplit
    from cryptography.fernet import Fernet
    if settings.COOKIE_AUTH_ENABLED and not settings.CSRF_ENFORCE_FOR_COOKIES:
        errors.append("Cookie authentication requires CSRF enforcement.")
    for origin in settings.cors_origin_list:
        url = urlsplit(origin)
        if url.scheme != "https" or not url.hostname or "*" in origin or url.username or url.query or url.fragment or url.path:
            errors.append("Set CORS_ORIGINS to explicit HTTPS origins without paths.")
            break
    if settings.JWT_SECRET_KEY == settings.OTP_PEPPER:
        errors.append("Use distinct secrets for JWT and OTP.")
    if settings.DATA_ENCRYPTION_KEY:
        try:
            Fernet(settings.DATA_ENCRYPTION_KEY.encode())
        except (ValueError, TypeError):
            errors.append("DATA_ENCRYPTION_KEY has an invalid format.")
    if settings.DATA_ENCRYPTION_PREVIOUS_KEYS:
        for prev in settings.DATA_ENCRYPTION_PREVIOUS_KEYS.split(","):
            cleaned = prev.strip()
            if not cleaned:
                continue
            try:
                Fernet(cleaned.encode())
            except (ValueError, TypeError):
                errors.append("DATA_ENCRYPTION_PREVIOUS_KEYS contains an invalid Fernet key.")
                break
    if settings.EMBEDDING_PROVIDER == "openai_compatible" and (
        not settings.ALLOW_EXTERNAL_EMBEDDINGS or not settings.EMBEDDING_API_BASE.startswith("https://")
    ):
        errors.append("Remote embeddings require explicit opt-in and HTTPS.")
    if not settings.JWT_SECRET_KEY or settings.JWT_SECRET_KEY == INSECURE_DEFAULT_JWT or len(settings.JWT_SECRET_KEY) < 32:
        errors.append("JWT_SECRET_KEY must be explicitly set (>= 32 chars) in production.")
    if not settings.OTP_PEPPER or settings.OTP_PEPPER == INSECURE_DEFAULT_OTP_PEPPER or len(settings.OTP_PEPPER) < 32:
        errors.append("OTP_PEPPER must be explicitly set (>= 32 chars) in production.")
    if not settings.DATA_ENCRYPTION_KEY:
        errors.append("DATA_ENCRYPTION_KEY must be explicitly set (Fernet key) in production.")
    if settings.COOKIE_AUTH_ENABLED and not settings.COOKIE_SECURE:
        errors.append("COOKIE_SECURE must be True in production when COOKIE_AUTH_ENABLED is enabled.")
    if settings.ALLOW_DEV_OTP_PREVIEW:
        errors.append("ALLOW_DEV_OTP_PREVIEW must be False in production.")
    if settings.OTP_DELIVERY_CHANNEL == "dev_sink":
        errors.append("OTP_DELIVERY_CHANNEL must be 'smtp', 'webhook', or 'brevo' in production.")
    if settings.OTP_DELIVERY_CHANNEL == "brevo" and (not settings.BREVO_API_KEY or not settings.BREVO_SENDER_EMAIL):
        errors.append("BREVO_API_KEY and BREVO_SENDER_EMAIL must be configured when OTP_DELIVERY_CHANNEL='brevo'.")
    if settings.OTP_DELIVERY_CHANNEL == "webhook" and not settings.OTP_WEBHOOK_URL.startswith("https://"):
        errors.append("OTP_WEBHOOK_URL must use HTTPS in production.")
    if settings.OPENROUTER_API_KEY and not settings.OPENROUTER_BASE_URL.startswith("https://"):
        errors.append("OPENROUTER_BASE_URL must use HTTPS in production.")
    if settings.OTP_DELIVERY_CHANNEL == "brevo" and not settings.BREVO_API_URL.startswith("https://"):
        errors.append("BREVO_API_URL must use HTTPS in production.")
    if settings.SEED_DEFAULT_ADMIN and settings.DEFAULT_ADMIN_PASSWORD == INSECURE_DEFAULT_ADMIN_PW:
        errors.append("DEFAULT_ADMIN_PASSWORD must not use the default password in production.")

    if errors:
        raise RuntimeError("Insecure production configuration: " + " ".join(errors))


@lru_cache
def get_settings() -> Settings:
    return Settings()
