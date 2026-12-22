"""Centralized Enterprise Multi-Model LLM & Vision Router for NYAYAVEDA.

Features:
- Sequential text fallback: NVIDIA Nemotron Ultra -> GLM 5.3 -> Gemini (only if eligible/authorized) -> OpenRouter Free Router
- Dedicated multimodal Vision routing: NVIDIA Nemotron 3.5 Super VL (never sends raw images to text-only models)
- Reusable pooled httpx.Client, Retry-After support, exponential backoff, per-model cooldowns
- Permanent auth failure (401/403) fast-fail without credential hammering
- Privacy-preserving sanitized telemetry & safe model health-check endpoint
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re
from threading import Lock
import time
from typing import Any, Callable
import uuid

import httpx

from app.core.config import get_settings
from app.core.metrics import record_ai_metric

_LOCK = Lock()
_HTTP_CLIENT: httpx.Client | None = None
_COOLDOWN_UNTIL: dict[str, float] = {}
_EXECUTION_LOGS: deque[dict[str, Any]] = deque(maxlen=300)

_RECOVERABLE_STATUSES = {400, 404, 408, 429, 500, 502, 503, 504}
_AUTH_ERROR_STATUSES = {401, 403}


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_shared_http_client() -> httpx.Client:
    """Return a reusable pooled httpx.Client instance."""
    global _HTTP_CLIENT
    with _LOCK:
        if _HTTP_CLIENT is None or _HTTP_CLIENT.is_closed:
            _HTTP_CLIENT = httpx.Client(
                limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
                timeout=30.0,
            )
        return _HTTP_CLIENT


def reset_llm_router_state() -> None:
    """Clear per-model cooldowns and telemetry buffer (primarily for isolated tests)."""
    with _LOCK:
        _COOLDOWN_UNTIL.clear()
        _EXECUTION_LOGS.clear()


def _is_model_in_cooldown(model_id: str) -> bool:
    with _LOCK:
        until = _COOLDOWN_UNTIL.get(model_id, 0.0)
        if until <= time.monotonic():
            _COOLDOWN_UNTIL.pop(model_id, None)
            return False
        return True


def _set_model_cooldown(model_id: str, seconds: float) -> None:
    if seconds <= 0:
        return
    with _LOCK:
        _COOLDOWN_UNTIL[model_id] = max(_COOLDOWN_UNTIL.get(model_id, 0.0), time.monotonic() + seconds)


def _record_execution_event(
    *,
    request_id: str,
    agent_name: str,
    model_name: str,
    provider: str,
    attempt: int,
    status: str,
    response_time_ms: float,
    token_usage: dict[str, Any] | None = None,
    http_status: int | None = None,
    fallback_reason: str | None = None,
    validation_result: str = "not_run",
    resolved_model: str | None = None,
) -> None:
    """Record strictly sanitized model telemetry — NEVER logs API keys, headers, prompts, or case contents."""
    safe_usage = None
    if isinstance(token_usage, dict):
        safe_usage = {
            k: token_usage.get(k)
            for k in ("prompt_tokens", "completion_tokens", "total_tokens", "promptTokenCount", "candidatesTokenCount", "totalTokenCount")
            if token_usage.get(k) is not None
        }
    entry = {
        "request_id": request_id,
        "timestamp": _utcnow_iso(),
        "agent_name": agent_name,
        "model_name": model_name,
        "resolved_model": resolved_model or model_name,
        "provider": provider,
        "attempt": attempt,
        "status": status,
        "response_time_ms": round(response_time_ms, 1),
        "token_usage": safe_usage,
        "http_status": http_status,
        "fallback_reason": (fallback_reason or "")[:180] or None,
        "validation_result": validation_result,
    }
    with _LOCK:
        _EXECUTION_LOGS.append(entry)


def get_router_telemetry_snapshot(limit: int = 50) -> dict[str, Any]:
    """Return recent sanitized model routing executions and active cooldowns."""
    settings = get_settings()
    now = time.monotonic()
    with _LOCK:
        logs = list(_EXECUTION_LOGS)[-max(1, limit) :]
        cooldowns = {
            k: round(v - now, 1)
            for k, v in _COOLDOWN_UNTIL.items()
            if v > now
        }
    eligible_text = [
        {"model_id": t.model_id, "provider": t.provider, "eligible": t.eligible, "skip_reason": t.skip_reason}
        for t in get_text_model_chain(settings)
    ]
    return {
        "fallback_enabled": settings.ENABLE_MODEL_FALLBACK,
        "max_model_retries": settings.MAX_MODEL_RETRIES,
        "allow_paid_fallback": settings.ALLOW_PAID_MODEL_FALLBACK,
        "text_model_chain": eligible_text,
        "vision_model": settings.MODEL_NVIDIA_VL,
        "active_cooldowns_seconds": cooldowns,
        "recent_executions": list(reversed(logs)),
    }


@dataclass(frozen=True)
class ModelCandidate:
    model_id: str
    provider: str  # "openrouter" | "gemini_direct"
    eligible: bool
    skip_reason: str | None = None
    is_free_tier: bool = True


def _is_free_openrouter_model(model_id: str) -> bool:
    low = model_id.strip().lower()
    return low.endswith(":free") or low == "openrouter/free"


def get_text_model_chain(settings=None) -> list[ModelCandidate]:
    """Build exact sequential text fallback chain enforcing free-tier and Gemini eligibility rules."""
    settings = settings or get_settings()
    raw_ids = [settings.OPENROUTER_DEFAULT_MODEL]
    if settings.ENABLE_MODEL_FALLBACK:
        raw_ids.extend(
            [
                settings.MODEL_NVIDIA_ULTRA,
                settings.MODEL_CHINESE,
                settings.MODEL_GEMINI,
                settings.MODEL_FREE_ROUTER,
            ]
        )
    deduped = list(dict.fromkeys(m.strip() for m in raw_ids if m and m.strip()))

    chain: list[ModelCandidate] = []
    for mid in deduped:
        low = mid.lower()
        # Priority 3 / Gemini check: never waste calls on suspended direct key or non-free OpenRouter Gemini unless configured
        if "gemini" in low:
            if settings.GEMINI_API_KEY:
                direct_id = mid.split("/", 1)[-1]
                chain.append(
                    ModelCandidate(
                        model_id=direct_id,
                        provider="gemini_direct",
                        eligible=True,
                        is_free_tier=True,
                    )
                )
            elif _is_free_openrouter_model(mid) and settings.OPENROUTER_API_KEY:
                chain.append(ModelCandidate(model_id=mid, provider="openrouter", eligible=True, is_free_tier=True))
            elif settings.ALLOW_PAID_MODEL_FALLBACK and settings.OPENROUTER_API_KEY:
                chain.append(ModelCandidate(model_id=mid, provider="openrouter", eligible=True, is_free_tier=False))
            else:
                chain.append(
                    ModelCandidate(
                        model_id=mid,
                        provider="gemini_direct",
                        eligible=False,
                        skip_reason="Gemini skipped automatically (no active GEMINI_API_KEY / suspended GCP project / non-free on OpenRouter).",
                        is_free_tier=False,
                    )
                )
            continue

        is_free = _is_free_openrouter_model(mid)
        if not settings.OPENROUTER_API_KEY:
            chain.append(
                ModelCandidate(
                    model_id=mid,
                    provider="openrouter",
                    eligible=False,
                    skip_reason="OPENROUTER_API_KEY not configured.",
                    is_free_tier=is_free,
                )
            )
        elif not is_free and not settings.ALLOW_PAID_MODEL_FALLBACK:
            chain.append(
                ModelCandidate(
                    model_id=mid,
                    provider="openrouter",
                    eligible=False,
                    skip_reason="Skipped non-free model because ALLOW_PAID_MODEL_FALLBACK=false.",
                    is_free_tier=False,
                )
            )
        else:
            chain.append(
                ModelCandidate(
                    model_id=mid,
                    provider="openrouter",
                    eligible=True,
                    is_free_tier=is_free,
                )
            )
    return chain


def redact_sensitive_pii(text: str) -> str:
    """Mask common Indian PII/financial identifiers prior to external LLM transmission."""
    if not text:
        return text
    redacted = re.sub(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b", "[REDACTED_AADHAAR]", text)
    redacted = re.sub(r"\b[A-Z]{5}\d{4}[A-Z]\b", "[REDACTED_PAN]", redacted)
    redacted = re.sub(r"\b\d{12,16}\b", "[REDACTED_ACCOUNT_NO]", redacted)
    redacted = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[REDACTED_EMAIL]", redacted)
    redacted = re.sub(r"(?:\+91[\-\s]?)?\b[6-9]\d{9}\b", "[REDACTED_PHONE]", redacted)
    return redacted


def _strip_json_fences(raw_text: str) -> str:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()
    return cleaned


def _parse_and_validate_json(raw_text: str, required_keys: tuple[str, ...]) -> tuple[dict[str, Any] | None, str]:
    cleaned = _strip_json_fences(raw_text)
    if not cleaned:
        return None, "empty_response"
    try:
        parsed = json.loads(cleaned)
    except Exception:
        return None, "malformed_json"
    if not isinstance(parsed, dict):
        return None, "non_object_json"
    for rk in required_keys:
        val = parsed.get(rk)
        if val is None or (isinstance(val, str) and not val.strip()):
            return None, f"missing_required_key:{rk}"
    return parsed, "passed"


def _parse_retry_after(resp: Any, default_cooldown: float) -> float:
    headers = getattr(resp, "headers", None) or {}
    raw = headers.get("Retry-After") or headers.get("retry-after")
    if not raw:
        return default_cooldown
    try:
        return max(1.0, min(300.0, float(raw)))
    except Exception:
        return default_cooldown


def _extract_openrouter_content(payload: dict[str, Any]) -> tuple[str, str | None, dict[str, Any] | None]:
    choices = payload.get("choices") or []
    if not choices or not isinstance(choices[0], dict):
        return "", payload.get("model"), payload.get("usage")
    msg = choices[0].get("message") or {}
    content = msg.get("content")
    if isinstance(content, list):
        text = " ".join(str(p.get("text", "")) for p in content if isinstance(p, dict)).strip()
    else:
        text = str(content or "").strip()
    return text, payload.get("model"), payload.get("usage")


def route_json_completion(
    *,
    system_prompt: str,
    user_prompt: str,
    agent_key: str = "general_ai",
    required_keys: tuple[str, ...] = (),
    timeout: float | None = None,
    confidential: bool = False,
    http_post: Callable[..., Any] | None = None,
) -> dict[str, Any] | None:
    """Execute sequential multi-model JSON inference with privacy gate, validation, retries & cooldowns."""
    settings = get_settings()
    if confidential and not settings.ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS:
        return None

    chain = get_text_model_chain(settings)
    if not any(c.eligible for c in chain):
        return None

    req_id = uuid.uuid4().hex[:12]
    eff_timeout = float(timeout or settings.LLM_TIMEOUT_SECONDS or 25.0)
    safe_user = redact_sensitive_pii(user_prompt) if settings.REDACT_PII_FOR_EXTERNAL_LLM else user_prompt
    safe_user = safe_user[:24000]
    output_budget = 8192 if agent_key in {"legal_drafting", "legal_drafting_improve"} else 2048
    retries_per_model = max(1, int(settings.MAX_MODEL_RETRIES))
    post_callable = http_post or get_shared_http_client().post
    base_url = settings.OPENROUTER_BASE_URL.rstrip("/")
    cooldown_sec = float(max(5, int(settings.LLM_COOLDOWN_SECONDS)))
    t_overall = time.perf_counter()

    for candidate in chain:
        if not candidate.eligible:
            _record_execution_event(
                request_id=req_id,
                agent_name=agent_key,
                model_name=candidate.model_id,
                provider=candidate.provider,
                attempt=0,
                status="skipped",
                response_time_ms=0.0,
                fallback_reason=candidate.skip_reason,
                validation_result="skipped",
            )
            continue

        if _is_model_in_cooldown(candidate.model_id):
            _record_execution_event(
                request_id=req_id,
                agent_name=agent_key,
                model_name=candidate.model_id,
                provider=candidate.provider,
                attempt=0,
                status="skipped",
                response_time_ms=0.0,
                fallback_reason="cooldown_active",
                validation_result="skipped",
            )
            continue

        use_response_format = True
        auth_abort = False

        for attempt in range(1, retries_per_model + 1):
            t0 = time.perf_counter()
            http_status: int | None = None
            try:
                if candidate.provider == "gemini_direct":
                    url = f"{settings.GEMINI_API_BASE.rstrip('/')}/models/{candidate.model_id}:generateContent"
                    headers = {
                        "x-goog-api-key": settings.GEMINI_API_KEY,
                        "Content-Type": "application/json",
                    }
                    body: dict[str, Any] = {
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                        "contents": [{"role": "user", "parts": [{"text": safe_user}]}],
                        "generationConfig": {"temperature": 0.1, "maxOutputTokens": output_budget},
                    }
                    if use_response_format:
                        body["generationConfig"]["responseMimeType"] = "application/json"
                    resp = post_callable(url, headers=headers, json=body, timeout=eff_timeout)
                else:
                    url = f"{base_url}/chat/completions"
                    headers = {
                        "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                        "Content-Type": "application/json",
                    }
                    body = {
                        "model": candidate.model_id,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": safe_user},
                        ],
                        "temperature": 0.1,
                        "max_tokens": output_budget,
                    }
                    if use_response_format:
                        body["response_format"] = {"type": "json_object"}
                    resp = post_callable(url, headers=headers, json=body, timeout=eff_timeout)

                http_status = int(getattr(resp, "status_code", 200))
                latency_ms = (time.perf_counter() - t0) * 1000.0

                if http_status in _AUTH_ERROR_STATUSES:
                    _set_model_cooldown(candidate.model_id, cooldown_sec)
                    _record_execution_event(
                        request_id=req_id,
                        agent_name=agent_key,
                        model_name=candidate.model_id,
                        provider=candidate.provider,
                        attempt=attempt,
                        status="failed",
                        response_time_ms=latency_ms,
                        http_status=http_status,
                        fallback_reason=f"auth_error_http_{http_status}",
                        validation_result="failed",
                    )
                    auth_abort = True
                    break

                if http_status == 400 and use_response_format:
                    # Retry once without response_format if provider rejects json_object parameter
                    use_response_format = False
                    _record_execution_event(
                        request_id=req_id,
                        agent_name=agent_key,
                        model_name=candidate.model_id,
                        provider=candidate.provider,
                        attempt=attempt,
                        status="failed",
                        response_time_ms=latency_ms,
                        http_status=400,
                        fallback_reason="response_format_rejected_retrying_plain_json",
                        validation_result="failed",
                    )
                    continue

                if http_status in {429, 404, 502, 503}:
                    wait_cool = _parse_retry_after(resp, cooldown_sec) if http_status in {429, 503} else cooldown_sec
                    _set_model_cooldown(candidate.model_id, wait_cool)
                    _record_execution_event(
                        request_id=req_id,
                        agent_name=agent_key,
                        model_name=candidate.model_id,
                        provider=candidate.provider,
                        attempt=attempt,
                        status="failed",
                        response_time_ms=latency_ms,
                        http_status=http_status,
                        fallback_reason=f"http_{http_status}_fallback",
                        validation_result="failed",
                    )
                    break

                if http_status >= 400:
                    _record_execution_event(
                        request_id=req_id,
                        agent_name=agent_key,
                        model_name=candidate.model_id,
                        provider=candidate.provider,
                        attempt=attempt,
                        status="failed",
                        response_time_ms=latency_ms,
                        http_status=http_status,
                        fallback_reason=f"http_{http_status}",
                        validation_result="failed",
                    )
                    if attempt < retries_per_model and settings.ENVIRONMENT != "test":
                        time.sleep(min(2.0, 0.25 * (2 ** (attempt - 1))))
                    continue

                resp.raise_for_status()
                payload = resp.json()

                if candidate.provider == "gemini_direct":
                    cands = payload.get("candidates") or []
                    parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
                    raw_text = " ".join(str(p.get("text", "")) for p in parts if isinstance(p, dict)).strip()
                    resolved_model = candidate.model_id
                    usage = payload.get("usageMetadata")
                else:
                    raw_text, resolved_model, usage = _extract_openrouter_content(payload)

                parsed, val_status = _parse_and_validate_json(raw_text, required_keys)
                if parsed is not None:
                    _record_execution_event(
                        request_id=req_id,
                        agent_name=agent_key,
                        model_name=candidate.model_id,
                        provider=candidate.provider,
                        attempt=attempt,
                        status="success",
                        response_time_ms=latency_ms,
                        token_usage=usage,
                        http_status=http_status,
                        validation_result=val_status,
                        resolved_model=resolved_model,
                    )
                    record_ai_metric(
                        agent_key="openrouter_llm",
                        duration_ms=(time.perf_counter() - t_overall) * 1000.0,
                        success=True,
                    )
                    return parsed

                _record_execution_event(
                    request_id=req_id,
                    agent_name=agent_key,
                    model_name=candidate.model_id,
                    provider=candidate.provider,
                    attempt=attempt,
                    status="failed",
                    response_time_ms=latency_ms,
                    token_usage=usage,
                    http_status=http_status,
                    fallback_reason=f"validation_failed:{val_status}",
                    validation_result=val_status,
                    resolved_model=resolved_model,
                )
                if attempt < retries_per_model and settings.ENVIRONMENT != "test":
                    time.sleep(min(1.5, 0.2 * (2 ** (attempt - 1))))

            except Exception as exc:
                latency_ms = (time.perf_counter() - t0) * 1000.0
                _record_execution_event(
                    request_id=req_id,
                    agent_name=agent_key,
                    model_name=candidate.model_id,
                    provider=candidate.provider,
                    attempt=attempt,
                    status="failed",
                    response_time_ms=latency_ms,
                    http_status=http_status,
                    fallback_reason=type(exc).__name__,
                    validation_result="error",
                )
                if attempt < retries_per_model and settings.ENVIRONMENT != "test":
                    time.sleep(min(2.0, 0.25 * (2 ** (attempt - 1))))

        if auth_abort:
            break

    record_ai_metric(
        agent_key="openrouter_llm",
        duration_ms=(time.perf_counter() - t_overall) * 1000.0,
        success=False,
    )
    return None


def route_vision_ocr(
    *,
    image_b64: str,
    mime_type: str,
    prompt_text: str = "Extract all readable text accurately from this legal document image. Preserve headings, dates, numbers, and names.",
    confidential: bool = True,
    timeout: float | None = None,
    http_post: Callable[..., Any] | None = None,
) -> tuple[str, str] | None:
    """Dedicated Vision pipeline using ONLY multimodal models (never routes images to text-only models)."""
    settings = get_settings()
    if not settings.OPENROUTER_API_KEY:
        return None
    if confidential and not settings.ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS:
        return None

    vision_model = (settings.MODEL_NVIDIA_VL or "").strip()
    if not vision_model or _is_model_in_cooldown(vision_model):
        return None

    req_id = uuid.uuid4().hex[:12]
    eff_timeout = float(timeout or settings.LLM_TIMEOUT_SECONDS or 25.0)
    post_callable = http_post or get_shared_http_client().post
    url = f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions"

    t0 = time.perf_counter()
    http_status: int | None = None
    try:
        resp = post_callable(
            url,
            headers={
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": vision_model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt_text},
                            {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_b64}"}},
                        ],
                    }
                ],
                "temperature": 0.0,
                "max_tokens": 2048,
            },
            timeout=eff_timeout,
        )
        http_status = int(getattr(resp, "status_code", 200))
        latency_ms = (time.perf_counter() - t0) * 1000.0
        if http_status in _AUTH_ERROR_STATUSES | {429, 404, 502, 503}:
            _set_model_cooldown(vision_model, float(settings.LLM_COOLDOWN_SECONDS))
            _record_execution_event(
                request_id=req_id,
                agent_name="vision_ocr",
                model_name=vision_model,
                provider="openrouter",
                attempt=1,
                status="failed",
                response_time_ms=latency_ms,
                http_status=http_status,
                fallback_reason=f"vision_http_{http_status}_fallback_to_local_ocr",
                validation_result="failed",
            )
            return None

        resp.raise_for_status()
        payload = resp.json()
        text, resolved, usage = _extract_openrouter_content(payload)
        if not text or len(text.strip()) < 2:
            _record_execution_event(
                request_id=req_id,
                agent_name="vision_ocr",
                model_name=vision_model,
                provider="openrouter",
                attempt=1,
                status="failed",
                response_time_ms=latency_ms,
                token_usage=usage,
                http_status=http_status,
                fallback_reason="empty_vision_text_fallback_to_local_ocr",
                validation_result="empty_response",
                resolved_model=resolved,
            )
            return None

        _record_execution_event(
            request_id=req_id,
            agent_name="vision_ocr",
            model_name=vision_model,
            provider="openrouter",
            attempt=1,
            status="success",
            response_time_ms=latency_ms,
            token_usage=usage,
            http_status=http_status,
            validation_result="passed",
            resolved_model=resolved,
        )
        record_ai_metric(agent_key="vision_ocr", duration_ms=latency_ms, success=True)
        return text, resolved or vision_model
    except Exception as exc:
        latency_ms = (time.perf_counter() - t0) * 1000.0
        _record_execution_event(
            request_id=req_id,
            agent_name="vision_ocr",
            model_name=vision_model,
            provider="openrouter",
            attempt=1,
            status="failed",
            response_time_ms=latency_ms,
            http_status=http_status,
            fallback_reason=f"{type(exc).__name__}_fallback_to_local_ocr",
            validation_result="error",
        )
        record_ai_metric(agent_key="vision_ocr", duration_ms=latency_ms, success=False)
        return None


def check_models_health(*, live_probe: bool = False, http_post: Callable[..., Any] | None = None) -> dict[str, Any]:
    """Safely inspect model eligibility/cooldowns and optionally send lightweight synthetic live probes."""
    settings = get_settings()
    chain = get_text_model_chain(settings)
    vision_id = (settings.MODEL_NVIDIA_VL or "").strip()
    entries: list[ModelCandidate] = list(chain)
    if vision_id:
        entries.append(
            ModelCandidate(
                model_id=vision_id,
                provider="openrouter",
                eligible=bool(settings.OPENROUTER_API_KEY),
                skip_reason=None if settings.OPENROUTER_API_KEY else "OPENROUTER_API_KEY not configured.",
                is_free_tier=True,
            )
        )

    post_callable = http_post or get_shared_http_client().post
    results: list[dict[str, Any]] = []
    for item in entries:
        if not item.eligible:
            results.append(
                {
                    "model_id": item.model_id,
                    "provider": item.provider,
                    "status": "NOT_CONFIGURED",
                    "reason": item.skip_reason,
                    "response_time_ms": None,
                }
            )
            continue

        if _is_model_in_cooldown(item.model_id):
            results.append(
                {
                    "model_id": item.model_id,
                    "provider": item.provider,
                    "status": "RATE_LIMITED",
                    "reason": "Active cooldown window",
                    "response_time_ms": None,
                }
            )
            continue

        if not live_probe:
            results.append(
                {
                    "model_id": item.model_id,
                    "provider": item.provider,
                    "status": "AVAILABLE",
                    "reason": "Configured and eligible (passive check; pass live=true for synthetic inference probe).",
                    "response_time_ms": None,
                }
            )
            continue

        t0 = time.perf_counter()
        try:
            resp = post_callable(
                f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": item.model_id,
                    "messages": [{"role": "user", "content": "Reply with OK only."}],
                    "temperature": 0.0,
                    "max_tokens": 180,
                },
                timeout=15.0,
            )
            ms = round((time.perf_counter() - t0) * 1000.0, 1)
            code = int(getattr(resp, "status_code", 200))
            if code in _AUTH_ERROR_STATUSES:
                health = "AUTHENTICATION_FAILED"
                reason = f"HTTP {code}"
            elif code == 429:
                health = "RATE_LIMITED"
                reason = "HTTP 429"
            elif code >= 400:
                health = "UNAVAILABLE"
                reason = f"HTTP {code}"
            else:
                text, resolved, _u = _extract_openrouter_content(resp.json())
                health = "AVAILABLE" if text else "DEGRADED"
                reason = f"resolved={resolved or item.model_id}" if text else "empty_content"
            results.append(
                {
                    "model_id": item.model_id,
                    "provider": item.provider,
                    "status": health,
                    "reason": reason,
                    "response_time_ms": ms,
                }
            )
        except Exception as exc:
            results.append(
                {
                    "model_id": item.model_id,
                    "provider": item.provider,
                    "status": "UNAVAILABLE",
                    "reason": type(exc).__name__,
                    "response_time_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                }
            )

    return {
        "checked_at": _utcnow_iso(),
        "live_probe": live_probe,
        "models": results,
    }
