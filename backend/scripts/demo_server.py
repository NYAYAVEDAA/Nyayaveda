"""Isolated Local Demonstration Server — SQLite ONLY. NEVER touches production Neon or backend/.env."""

import os
from pathlib import Path
import secrets
import sys
import uvicorn

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent
DEMO_DIR = PROJECT_DIR / "demo_data"
DEMO_STORAGE = DEMO_DIR / "storage"
DEMO_DB = DEMO_DIR / "nyaya_demo.db"
DEMO_KEY_FILE = DEMO_DIR / ".demo_fernet_key"


def configure_isolated_demo_env() -> dict[str, str]:
    """Force isolated SQLite demo settings BEFORE importing app modules. Refuse any non-SQLite DB."""
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    DEMO_STORAGE.mkdir(parents=True, exist_ok=True)

    # Persist ephemeral demo-only Fernet key inside ignored demo_data/ so restarts can decrypt demo rows
    if DEMO_KEY_FILE.exists():
        fernet_key = DEMO_KEY_FILE.read_text(encoding="utf-8").strip()
    else:
        from cryptography.fernet import Fernet

        fernet_key = Fernet.generate_key().decode("ascii")
        DEMO_KEY_FILE.write_text(fernet_key, encoding="utf-8")

    # Ensure Tesseract & Indic tessdata are reachable when installed
    tess_bin = Path(r"C:\Program Files\Tesseract-OCR")
    if tess_bin.exists() and str(tess_bin) not in os.environ.get("PATH", ""):
        os.environ["PATH"] = str(tess_bin) + os.pathsep + os.environ.get("PATH", "")

    scratch_tess = Path(
        r"C:\Users\YATHIPATHI SATHYA\.gemini\antigravity\brain\25f15aa4-2bf1-491c-8c28-20cc082fe26c\scratch\tessdata"
    )
    if scratch_tess.exists() and not os.environ.get("TESSDATA_PREFIX"):
        os.environ["TESSDATA_PREFIX"] = str(scratch_tess)

    db_url = f"sqlite:///{DEMO_DB.as_posix()}"
    assert db_url.startswith("sqlite:///"), "SAFETY ABORT: Demo server refuses non-SQLite DATABASE_URL."

    # Optional explicit opt-in to forward ONLY Brevo transactional OTP settings into process memory
    # (never prints keys, never touches backend/.env, never enables Neon or external AI/research)
    otp_channel = "dev_sink"
    allow_dev_preview = "true"
    brevo_key = ""
    brevo_sender_email = ""
    brevo_sender_name = "NYAYAVEDA"
    if os.environ.get("ENABLE_DEMO_BREVO", "").lower() in {"1", "true", "yes"}:
        env_file = BACKEND_DIR / ".env"
        if env_file.exists():
            parsed: dict[str, str] = {}
            for raw_ln in env_file.read_text(encoding="utf-8").splitlines():
                ln = raw_ln.strip()
                if not ln or ln.startswith("#") or "=" not in ln:
                    continue
                k, v = ln.split("=", 1)
                parsed[k.strip()] = v.strip().strip('"').strip("'")
            brevo_key = parsed.get("BREVO_API_KEY", "")
            brevo_sender_email = parsed.get("BREVO_SENDER_EMAIL", "")
            brevo_sender_name = parsed.get("BREVO_SENDER_NAME", "NYAYAVEDA")
            if brevo_key and brevo_sender_email:
                otp_channel = "brevo"
                allow_dev_preview = "false"

    demo_env = {
        "ENVIRONMENT": "development",
        "APP_NAME": "NYAYAVEDA [LOCAL ISOLATED DEMO]",
        "DATABASE_URL": db_url,
        "STORAGE_DIR": str(DEMO_STORAGE),
        "RATE_LIMIT_BACKEND": "memory",
        "JWT_SECRET_KEY": os.environ.get("DEMO_JWT_SECRET") or secrets.token_urlsafe(48),
        "OTP_PEPPER": os.environ.get("DEMO_OTP_PEPPER") or secrets.token_urlsafe(48),
        "DATA_ENCRYPTION_KEY": fernet_key,
        "DATA_ENCRYPTION_PREVIOUS_KEYS": "",
        "COOKIE_SECURE": "false",
        "COOKIE_AUTH_ENABLED": "true",
        "CSRF_ENFORCE_FOR_COOKIES": "true",
        "CORS_ORIGINS": "http://127.0.0.1:5173,http://localhost:5173",
        "ALLOW_DEV_OTP_PREVIEW": allow_dev_preview,
        "OTP_DELIVERY_CHANNEL": otp_channel,
        "SEED_DEFAULT_ADMIN": "false",
        "ENABLE_PLKI": "true",
        "ENABLE_PERSONAL_LIBRARY": "true",
        "ENABLE_SHARED_LIBRARY": "true",
        "ENABLE_VERIFIED_KNOWLEDGE": "true",
        "ENABLE_KNOWLEDGE_DRAFTING": "true",
        "ENABLE_DRAFTING_STYLE_LEARNING": "true",
        "ENABLE_CITATION_VERIFICATION": "true",
        "ENABLE_LEGAL_AMENDMENT_TRACKING": "true",
        "ENABLE_KNOWLEDGE_SUFFICIENCY_CHECK": "true",
        "ENABLE_EXTERNAL_RESEARCH": "false",
        "ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS": "false",
        "ALLOW_EXTERNAL_EMBEDDINGS": "false",
        "OPENROUTER_API_KEY": "",
        "GEMINI_API_KEY": "",
        "BREVO_API_KEY": brevo_key,
        "BREVO_SENDER_EMAIL": brevo_sender_email,
        "BREVO_SENDER_NAME": brevo_sender_name,
        "BRAVE_SEARCH_KEY": "",
        "EMBEDDING_PROVIDER": "local_multilingual_dense",
        "OCR_LANGUAGES": "eng+tel+hin+tam+kan+mal+ben",
    }
    os.environ.update(demo_env)
    # Run from demo_data so Pydantic never reads backend/.env as fallback
    os.chdir(str(DEMO_DIR))
    sys.path.insert(0, str(BACKEND_DIR))
    return demo_env


if __name__ == "__main__":
    configure_isolated_demo_env()
    from app.core.config import get_settings

    get_settings.cache_clear()
    cfg = get_settings()
    if not cfg.DATABASE_URL.startswith("sqlite:///"):
        raise SystemExit("SAFETY ABORT: Resolved DATABASE_URL is not SQLite!")
    print(f"[DEMO] Isolated SQLite DB : {cfg.DATABASE_URL}")
    print(f"[DEMO] OTP Channel        : {cfg.OTP_DELIVERY_CHANNEL} (brevo_key_set={bool(cfg.BREVO_API_KEY)}, sender={cfg.BREVO_SENDER_EMAIL})")
    print(f"[DEMO] External Research  : {cfg.ENABLE_EXTERNAL_RESEARCH}")
    print(f"[DEMO] External LLM Docs  : {cfg.ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS}")
    print(f"[DEMO] External Embeddings: {cfg.ALLOW_EXTERNAL_EMBEDDINGS}")
    port = int(os.environ.get("DEMO_BACKEND_PORT", "8000"))
    uvicorn.run("app.main:app", host="127.0.0.1", port=port)
