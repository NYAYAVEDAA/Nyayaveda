"""Enterprise Multi-Model Sequential Fallback, Vision/OCR, Security & Health-Check Tests."""

from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.agents.llm_helper import call_openrouter_json
from app.core.config import get_settings
from app.core.permissions import Role
from app.core.rate_limit import clear_rate_limits
from app.core.security import hash_password
from app.db.models import User
from app.db.session import Base, get_db
from app.main import create_app
from app.services.llm_router import (
    check_models_health,
    get_router_telemetry_snapshot,
    get_text_model_chain,
    reset_llm_router_state,
)
from app.services.matching_service import classify_legal_problem
from app.services.ocr_service import _ocr_raster_bytes


@pytest.fixture()
def router_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_router.db"
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.setenv("DATA_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-super-strong-jwt-secret-key-at-least-32-chars")
    monkeypatch.setenv("OTP_PEPPER", "test-only-otp-pepper-at-least-32-chars-long-999")
    monkeypatch.setenv("OTP_DELIVERY_CHANNEL", "dev_sink")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key-000000000000000000000")
    monkeypatch.setenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    monkeypatch.setenv("OPENROUTER_DEFAULT_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free")
    monkeypatch.setenv("MODEL_NVIDIA_ULTRA", "nvidia/nemotron-3-ultra-550b-a55b:free")
    monkeypatch.setenv("MODEL_CHINESE", "z-ai/glm-5.3:free")
    monkeypatch.setenv("MODEL_GEMINI", "google/gemini-2.5-flash")
    monkeypatch.setenv("MODEL_FREE_ROUTER", "openrouter/free")
    monkeypatch.setenv("MODEL_NVIDIA_VL", "nvidia/nemotron-3.5-super-vl:free")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("ENABLE_MODEL_FALLBACK", "true")
    monkeypatch.setenv("MAX_MODEL_RETRIES", "2")
    monkeypatch.setenv("ALLOW_PAID_MODEL_FALLBACK", "false")
    monkeypatch.setenv("ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS", "false")
    monkeypatch.setenv("REDACT_PII_FOR_EXTERNAL_LLM", "true")
    reset_llm_router_state()
    clear_rate_limits()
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
                name="Router Admin",
                email="admin@router.in",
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
        yield client

    reset_llm_router_state()
    clear_rate_limits()
    get_settings.cache_clear()


def _mock_resp(status_code: int, body: dict, headers: dict | None = None):
    return SimpleNamespace(
        status_code=status_code,
        headers=headers or {},
        json=lambda: body,
        raise_for_status=lambda: None if status_code < 400 else (_ for _ in ()).throw(RuntimeError(f"HTTP {status_code}")),
    )


def _sample_png() -> bytes:
    img = Image.new("RGB", (200, 60), color="white")
    ImageDraw.Draw(img).text((10, 20), "TEST 101", fill="black")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_sequential_chain_skips_gemini_and_paid_models_by_default(router_env):
    chain = get_text_model_chain()
    eligible = [c.model_id for c in chain if c.eligible]
    skipped = {c.model_id: c.skip_reason for c in chain if not c.eligible}
    assert eligible == [
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "z-ai/glm-5.3:free",
        "openrouter/free",
    ]
    assert "google/gemini-2.5-flash" in skipped


def test_primary_success_stops_without_extra_calls(router_env, monkeypatch: pytest.MonkeyPatch):
    calls: list[str] = []

    def fake_post(url, **kwargs):
        model = kwargs["json"]["model"]
        calls.append(model)
        return _mock_resp(
            200,
            {
                "model": model,
                "choices": [{"message": {"content": '{"primary_domain": "Criminal Law"}'}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            },
        )

    monkeypatch.setattr("app.agents.llm_helper.httpx.post", fake_post)
    out = call_openrouter_json(
        system_prompt="Return JSON",
        user_prompt="Bail matter",
        agent_key="lawyer_matching",
        required_keys=("primary_domain",),
    )
    assert out == {"primary_domain": "Criminal Law"}
    assert calls == ["nvidia/nemotron-3-ultra-550b-a55b:free"]


def test_sequential_fallback_429_and_503_to_glm_and_free_router(router_env, monkeypatch: pytest.MonkeyPatch):
    # Test 2: Primary fails (503) -> Secondary GLM succeeds
    calls: list[str] = []

    def fake_post_step1(url, **kwargs):
        model = kwargs["json"]["model"]
        calls.append(model)
        if model == "nvidia/nemotron-3-ultra-550b-a55b:free":
            return _mock_resp(503, {"error": {"message": "overloaded"}}, headers={"Retry-After": "10"})
        return _mock_resp(200, {"model": model, "choices": [{"message": {"content": '{"ok": true}'}}]})

    monkeypatch.setattr("app.agents.llm_helper.httpx.post", fake_post_step1)
    res1 = call_openrouter_json(system_prompt="JSON", user_prompt="test", agent_key="legal_research", required_keys=("ok",))
    assert res1 == {"ok": True}
    assert calls == [
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "z-ai/glm-5.3:free",
    ]

    # Reset cooldowns; Test 3 & 4 & 6: Primary 429 + GLM 429 -> Gemini skipped -> openrouter/free succeeds
    reset_llm_router_state()
    calls.clear()

    def fake_post_step2(url, **kwargs):
        model = kwargs["json"]["model"]
        calls.append(model)
        if model in {"nvidia/nemotron-3-ultra-550b-a55b:free", "z-ai/glm-5.3:free"}:
            return _mock_resp(429, {"error": {"message": "rate limit"}}, headers={"Retry-After": "15"})
        return _mock_resp(
            200,
            {
                "model": "qwen/qwen3-next:free",
                "choices": [{"message": {"content": '{"answer": "From free router"}'}}],
            },
        )

    monkeypatch.setattr("app.agents.llm_helper.httpx.post", fake_post_step2)
    res2 = call_openrouter_json(system_prompt="JSON", user_prompt="test", agent_key="rag_assistant", required_keys=("answer",))
    assert res2 == {"answer": "From free router"}
    assert calls == [
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "z-ai/glm-5.3:free",
        "openrouter/free",
    ]
    snap = get_router_telemetry_snapshot(limit=10)
    assert any(e["resolved_model"] == "qwen/qwen3-next:free" for e in snap["recent_executions"])


def test_gemini_used_as_priority_3_only_when_api_key_configured(router_env, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GEMINI_API_KEY", "AIza-test-active-key-123456")
    get_settings.cache_clear()
    calls: list[tuple[str, str]] = []

    def fake_post(url, **kwargs):
        if "generativelanguage.googleapis.com" in url:
            calls.append(("gemini_direct", url))
            return _mock_resp(
                200,
                {"candidates": [{"content": {"parts": [{"text": '{"ok": "gemini"}'}]}}]},
            )
        calls.append(("openrouter", kwargs["json"]["model"]))
        return _mock_resp(429, {"error": {"message": "busy"}})

    monkeypatch.setattr("app.agents.llm_helper.httpx.post", fake_post)
    res = call_openrouter_json(system_prompt="JSON", user_prompt="test", required_keys=("ok",))
    assert res == {"ok": "gemini"}
    assert calls[0] == ("openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free")
    assert calls[1] == ("openrouter", "z-ai/glm-5.3:free")
    assert calls[2][0] == "gemini_direct"


def test_401_auth_error_stops_immediately_without_hammering_chain(router_env, monkeypatch: pytest.MonkeyPatch):
    calls: list[str] = []

    def fake_post(url, **kwargs):
        calls.append(kwargs["json"]["model"])
        return _mock_resp(401, {"error": {"message": "Invalid credentials"}})

    monkeypatch.setattr("app.agents.llm_helper.httpx.post", fake_post)
    res = call_openrouter_json(system_prompt="JSON", user_prompt="test")
    assert res is None
    assert len(calls) == 1  # Fast-fail on permanent auth failure


def test_malformed_json_and_missing_required_keys_trigger_fallback(router_env, monkeypatch: pytest.MonkeyPatch):
    calls: list[str] = []

    def fake_post(url, **kwargs):
        model = kwargs["json"]["model"]
        calls.append(model)
        if model == "nvidia/nemotron-3-ultra-550b-a55b:free":
            return _mock_resp(200, {"choices": [{"message": {"content": "not valid json {{"}}]})
        if model == "z-ai/glm-5.3:free":
            return _mock_resp(200, {"choices": [{"message": {"content": '{"wrong_key": 123}'}}]})
        return _mock_resp(200, {"choices": [{"message": {"content": '```json\n{"draft_content": "VALID PETITION"}\n```'}}]})

    monkeypatch.setattr("app.agents.llm_helper.httpx.post", fake_post)
    res = call_openrouter_json(
        system_prompt="JSON",
        user_prompt="draft petition",
        agent_key="legal_drafting",
        required_keys=("draft_content",),
    )
    assert res == {"draft_content": "VALID PETITION"}
    assert calls.count("nvidia/nemotron-3-ultra-550b-a55b:free") == 2
    assert calls.count("z-ai/glm-5.3:free") == 2
    assert calls[-1] == "openrouter/free"


def test_vision_pipeline_uses_vl_only_and_falls_back_to_tesseract(router_env, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS", "true")
    get_settings.cache_clear()
    png = _sample_png()
    called_models: list[str] = []

    def fake_vision_ok(url, **kwargs):
        called_models.append(kwargs["json"]["model"])
        return _mock_resp(200, {"model": kwargs["json"]["model"], "choices": [{"message": {"content": "TEST 101"}}]})

    monkeypatch.setattr("app.services.llm_router.httpx.Client.post", lambda self, url, **kw: fake_vision_ok(url, **kw))
    text, engine = _ocr_raster_bytes(png, ".png")
    assert text == "TEST 101"
    assert engine == "openrouter_vision"
    assert called_models == ["nvidia/nemotron-3.5-super-vl:free"]

    # Test 10: Vision fails -> fallback to Tesseract OCR engine
    reset_llm_router_state()
    monkeypatch.setattr(
        "app.services.llm_router.httpx.Client.post",
        lambda self, url, **kw: _mock_resp(503, {"error": "down"}),
    )
    monkeypatch.setattr("app.services.ocr_service._find_tesseract_cmd", lambda: "tesseract")
    monkeypatch.setattr("app.services.ocr_service.pytesseract.image_to_string", lambda _img, **kwargs: "TESSERACT FALLBACK TEXT")
    text2, engine2 = _ocr_raster_bytes(png, ".png")
    assert text2 == "TESSERACT FALLBACK TEXT"
    assert engine2 == "tesseract"


def test_privacy_gate_blocks_confidential_docs_across_entire_fallback_chain(router_env, monkeypatch: pytest.MonkeyPatch):
    calls: list[str] = []
    monkeypatch.setattr("app.agents.llm_helper.httpx.post", lambda url, **kw: calls.append(url))
    out = call_openrouter_json(
        system_prompt="Analyze confidential doc",
        user_prompt="Secret client text",
        confidential=True,
    )
    assert out is None
    assert calls == []


def test_matching_service_uses_centralized_sequential_fallback(router_env, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        "app.services.llm_router.httpx.Client.post",
        lambda self, url, **kw: (
            _mock_resp(503, {"error": "busy"})
            if kw["json"]["model"] == "nvidia/nemotron-3-ultra-550b-a55b:free"
            else _mock_resp(
                200,
                {
                    "choices": [
                        {
                            "message": {
                                "content": '{"primary_domain": "Property & Civil Law", "urgency": "medium", "extracted_keywords": ["eviction"], "summary": "Tenant eviction notice."}'
                            }
                        }
                    ]
                },
            )
        ),
    )
    cls = classify_legal_problem("My landlord locked me out without eviction notice.")
    assert cls.classifier_source == "openrouter_llm"
    assert cls.primary_domain == "Property & Civil Law"


def test_health_check_and_admin_metrics_endpoint(router_env):
    client = router_env
    hc = check_models_health(live_probe=False)
    by_id = {m["model_id"]: m for m in hc["models"]}
    assert by_id["nvidia/nemotron-3-ultra-550b-a55b:free"]["status"] == "AVAILABLE"
    assert by_id["google/gemini-2.5-flash"]["status"] == "NOT_CONFIGURED"

    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@router.in", "password": "StrongAdmin#99"},
    ).json()["access_token"]
    r_health = client.get("/api/v1/system/models/health", headers={"Authorization": f"Bearer {admin_tok}"})
    assert r_health.status_code == 200
    r_metrics = client.get("/api/v1/system/metrics", headers={"Authorization": f"Bearer {admin_tok}"})
    assert r_metrics.status_code == 200
    assert "model_routing" in r_metrics.json()
    assert "sk-or-" not in r_metrics.text
