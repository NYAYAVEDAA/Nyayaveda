"""Phase 3 hardening tests: encryption migration compat, prod cookies/CORS, atomic DB rate limiting (no Redis), and OCR deskew."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import threading

from cryptography.fernet import Fernet
from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text

from app.core.config import Settings, get_settings, validate_runtime_security
from app.core.encryption import (
    decrypt_bytes,
    decrypt_text,
    derive_legacy_key_for_migration,
    encrypt_bytes,
    encrypt_text,
    generate_fernet_key,
    rotate_encrypted_text,
)
from app.core import rate_limit
from app.services import knowledge_index, ocr_service


@pytest.fixture(autouse=True)
def _reset_settings_cache_after_test():
    yield
    get_settings.cache_clear()


def test_encryption_dedicated_key_preserves_legacy_data_via_previous_keys(monkeypatch: pytest.MonkeyPatch):
    jwt_secret = "SyntheticJwtSecretForTestOnly-32CharsMinimum!!"

    # 1. Encrypt record under legacy JWT-derived key (DATA_ENCRYPTION_KEY unset)
    monkeypatch.setenv("JWT_SECRET_KEY", jwt_secret)
    monkeypatch.setenv("DATA_ENCRYPTION_KEY", "")
    monkeypatch.setenv("DATA_ENCRYPTION_PREVIOUS_KEYS", "")
    get_settings.cache_clear()
    legacy_ct = encrypt_text("Sensitive pleading clause 42")
    legacy_bytes = encrypt_bytes(b"RAW-PDF-PAYLOAD")

    # 2. Switch to dedicated primary DATA_ENCRYPTION_KEY with legacy key in PREVIOUS_KEYS
    new_key = generate_fernet_key()
    assert Fernet(new_key.encode())
    legacy_derived = derive_legacy_key_for_migration(jwt_secret)
    monkeypatch.setenv("DATA_ENCRYPTION_KEY", new_key)
    monkeypatch.setenv("DATA_ENCRYPTION_PREVIOUS_KEYS", legacy_derived)
    get_settings.cache_clear()

    # Old records remain readable; new writes & rotations use the dedicated primary key
    assert decrypt_text(legacy_ct) == "Sensitive pleading clause 42"
    assert decrypt_bytes(legacy_bytes) == b"RAW-PDF-PAYLOAD"
    rotated = rotate_encrypted_text(legacy_ct)
    assert rotated != legacy_ct
    assert decrypt_text(rotated) == "Sensitive pleading clause 42"

    # Dropping legacy key keeps rotated record readable
    monkeypatch.setenv("DATA_ENCRYPTION_PREVIOUS_KEYS", "")
    get_settings.cache_clear()
    assert decrypt_text(rotated) == "Sensitive pleading clause 42"


def test_production_config_validation_cookies_cors_and_no_redis(monkeypatch: pytest.MonkeyPatch):
    assert not hasattr(Settings.model_fields, "REDIS_URL")
    assert "REDIS_URL" not in Settings.model_fields
    assert not hasattr(rate_limit, "redis_ping")

    key = generate_fernet_key()
    prev = generate_fernet_key()
    base = dict(
        ENVIRONMENT="production",
        JWT_SECRET_KEY="A" * 40,
        OTP_PEPPER="B" * 40,
        DATA_ENCRYPTION_KEY=key,
        DATA_ENCRYPTION_PREVIOUS_KEYS=prev,
        COOKIE_AUTH_ENABLED=True,
        COOKIE_SECURE=True,
        CSRF_ENFORCE_FOR_COOKIES=True,
        CORS_ORIGINS="https://app.nyayaveda.example",
        ALLOW_DEV_OTP_PREVIEW=False,
        OTP_DELIVERY_CHANNEL="brevo",
        BREVO_API_KEY="synthetic-brevo-key",
        BREVO_SENDER_EMAIL="noreply@nyayaveda.example",
        RATE_LIMIT_BACKEND="postgres",
    )
    validate_runtime_security(Settings(**base))

    # Rejects invalid previous encryption key, HTTP CORS, and insecure cookies
    with pytest.raises(RuntimeError, match="DATA_ENCRYPTION_PREVIOUS_KEYS"):
        validate_runtime_security(Settings(**{**base, "DATA_ENCRYPTION_PREVIOUS_KEYS": "not-a-key"}))
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        validate_runtime_security(Settings(**{**base, "CORS_ORIGINS": "http://localhost:5173"}))
    with pytest.raises(RuntimeError, match="COOKIE_SECURE"):
        validate_runtime_security(Settings(**{**base, "COOKIE_SECURE": False}))

    # Verify /health/ready reports rate_limit_backend with no 'redis' field
    from app.main import app

    with TestClient(app) as client:
        r = client.get("/health/ready")
        assert r.status_code == 200
        body = r.json()
        assert body["database"] is True
        assert "redis" not in body
        assert body["rate_limit_backend"] in {"memory", "postgres"}


def test_atomic_db_rate_limiter_enforces_limit_under_concurrency(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "rl_test.db"
    test_engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False, "timeout": 30})
    mig_sql = (Path(__file__).resolve().parents[1] / "migrations" / "015_rate_limits.sql").read_text(encoding="utf-8")
    clean_sql = "\n".join(ln for ln in mig_sql.splitlines() if not ln.strip().startswith("--"))
    with test_engine.begin() as conn:
        for stmt in [s.strip() for s in clean_sql.split(";") if s.strip()]:
            conn.exec_driver_sql(stmt)

    import app.db.session as db_session

    monkeypatch.setattr(db_session, "engine", test_engine)
    monkeypatch.setenv("RATE_LIMIT_BACKEND", "postgres")
    get_settings.cache_clear()
    rate_limit.clear_rate_limits()

    # 20 concurrent threads racing against limit=5 must allow EXACTLY 5 and reject 15
    lock = threading.Lock()
    allowed = 0
    blocked = 0
    barrier = threading.Barrier(20)

    def _hit(_: int) -> None:
        nonlocal allowed, blocked
        barrier.wait()
        try:
            rate_limit.check_rate_limit(
                "concurrent:login:1.2.3.4",
                max_requests=5,
                window_seconds=60,
                detail="Too many attempts.",
            )
            with lock:
                allowed += 1
        except HTTPException as exc:
            assert exc.status_code == 429
            with lock:
                blocked += 1

    with ThreadPoolExecutor(max_workers=20) as pool:
        list(pool.map(_hit, range(20)))

    assert allowed == 5, f"Expected exactly 5 allowed, got {allowed}"
    assert blocked == 15, f"Expected exactly 15 blocked, got {blocked}"

    # Verify DB row persisted & clear_rate_limits() resets cleanly
    with test_engine.connect() as conn:
        cnt = conn.execute(text("SELECT count FROM rate_limit_buckets WHERE bucket_key = 'concurrent:login:1.2.3.4'")).scalar()
        assert cnt == 20
    rate_limit.clear_rate_limits()
    with test_engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM rate_limit_buckets")).scalar() == 0
    test_engine.dispose()


def test_db_rate_limiter_falls_back_gracefully_when_table_absent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    empty_engine = create_engine(f"sqlite:///{(tmp_path / 'empty.db').as_posix()}", connect_args={"check_same_thread": False})
    import app.db.session as db_session

    monkeypatch.setattr(db_session, "engine", empty_engine)
    monkeypatch.setenv("RATE_LIMIT_BACKEND", "postgres")
    get_settings.cache_clear()
    rate_limit.clear_rate_limits()

    # Falls back to in-memory limiter and still enforces 429 cleanly
    rate_limit.check_rate_limit("missing_tbl:test", max_requests=2, window_seconds=30, detail="limit")
    rate_limit.check_rate_limit("missing_tbl:test", max_requests=2, window_seconds=30, detail="limit")
    with pytest.raises(HTTPException) as exc:
        rate_limit.check_rate_limit("missing_tbl:test", max_requests=2, window_seconds=30, detail="limit")
    assert exc.value.status_code == 429
    empty_engine.dispose()


def test_ocr_language_resolution_and_plki_uses_configured_langs(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OCR_LANGUAGES", "eng+tel+missing_lang+ben")
    get_settings.cache_clear()
    monkeypatch.setattr("app.services.ocr_service.pytesseract.get_languages", lambda config="": ["eng", "tel", "hin"])
    assert ocr_service.resolve_tesseract_options() == {"lang": "eng+tel"}

    # Handles Tesseract get_languages failure gracefully
    def _boom(config=""):
        raise RuntimeError("no tessdata")

    monkeypatch.setattr("app.services.ocr_service.pytesseract.get_languages", _boom)
    assert ocr_service.resolve_tesseract_options() == {}

    # PLKI ocr() passes resolved OCR_LANGUAGES and invokes deskew_image (strictly local-only)
    from PIL import Image

    seen: dict = {}
    monkeypatch.setattr("app.services.ocr_service.pytesseract.get_languages", lambda config="": ["eng", "tel"])

    def _fake_ocr(_img, timeout=20, **kwargs):
        seen["timeout"] = timeout
        seen["kwargs"] = kwargs
        return "PLKI LOCAL TEXT"

    monkeypatch.setattr("pytesseract.image_to_string", _fake_ocr)
    out = knowledge_index.ocr(Image.new("RGB", (300, 120), "white"))
    assert out == "PLKI LOCAL TEXT"
    assert seen["kwargs"] == {"lang": "eng+tel"}


def test_production_auth_cookies_set_secure_httponly_samesite(monkeypatch: pytest.MonkeyPatch):
    from fastapi import Response
    from app.api.v1.auth import _set_auth_cookies

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("COOKIE_AUTH_ENABLED", "true")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("COOKIE_SAMESITE", "lax")
    get_settings.cache_clear()

    resp = Response()
    _set_auth_cookies(resp, access_token="acc-tok", refresh_token="ref-tok")
    headers = [v.decode("latin-1") for k, v in resp.raw_headers if k.lower() == b"set-cookie"]
    assert len(headers) == 3

    by_name = {h.split("=", 1)[0]: h for h in headers}
    assert "HttpOnly" in by_name["nyaya_access_token"]
    assert "Secure" in by_name["nyaya_access_token"]
    assert "SameSite=lax" in by_name["nyaya_access_token"]
    assert "HttpOnly" in by_name["nyaya_refresh_token"]
    assert "Secure" in by_name["nyaya_refresh_token"]
    assert "Path=/api/v1/auth" in by_name["nyaya_refresh_token"]
    assert "HttpOnly" not in by_name["nyaya_csrf_token"]
    assert "Secure" in by_name["nyaya_csrf_token"]
