"""Test normal session lifecycle and data minimisation using synthetic clients."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db.session import SessionLocal
from app.db.models import UserSession
from app.core.config import get_settings, validate_runtime_security, Settings
from app.core.security import decode_token
from app.services.embedding_service import _embed_via_openai_compatible_batch

ROOT = "/api/v1/auth"


@pytest.fixture
def pair():
    with TestClient(app) as client:
        data = dict(email=f"{uuid4().hex}@example.com", password="Testing#1234")
        first = client.post(ROOT+"/register", json=dict(**data, name="Demo Counsel", role="senior"))
        second = client.post(ROOT+"/login", json=data)
        assert first.status_code == 201 and second.status_code == 200
        yield client, first.json(), second.json()


def headers(tokens):
    return {"Authorization": "Bearer " + tokens["access_token"]}


def test_revoke_only_one_device(pair):
    c, a, b = pair
    sid = decode_token(a["access_token"])["sid"]
    assert c.post(f"{ROOT}/sessions/{sid}/revoke",headers=headers(b)).is_success
    assert c.get(ROOT+"/me",headers=headers(a)).status_code == 401
    assert c.post(ROOT+"/refresh",json={"refresh_token":a["refresh_token"]}).status_code == 401
    assert c.get(ROOT+"/me",headers=headers(b)).status_code == 200


@pytest.mark.parametrize("reason",["absent","expired","idle"])
def test_session_lifetime(pair, reason):
    c, a, b = pair
    with SessionLocal() as db:
        s = db.get(UserSession,decode_token(a["access_token"])["sid"])
        past = datetime.now(timezone.utc)-timedelta(days=2)
        if reason == "absent":
            db.delete(s)
        elif reason == "expired":
            s.expires_at = past
        else:
            s.last_seen_at = past
        db.commit()
    assert c.get(ROOT+"/me",headers=headers(a)).status_code == 401
    assert c.post(ROOT+"/refresh",json={"refresh_token":a["refresh_token"]}).status_code == 401
    assert c.get(ROOT+"/me",headers=headers(b)).is_success


def test_cookie_only_and_lock(pair):
    c, a, b = pair
    h={"X-Session-Mode":"cookie"}
    data=dict(email=f"{uuid4().hex}@example.com",password="Testing#1234")
    for endpoint in ("/register","/login","/refresh"):
        if endpoint=="/refresh":
            h["X-CSRF-Token"]=c.cookies["nyaya_csrf_token"]
        result=c.post(ROOT+endpoint,headers=h,json={} if endpoint=="/refresh" else dict(**data,name="Demo User"))
        assert result.is_success and not result.json()["access_token"] and not result.json()["refresh_token"]
    assert c.get(ROOT+"/me").is_success
    assert c.post(ROOT+"/lock").status_code==403
    assert c.post(ROOT+"/lock", headers={"X-CSRF-Token":c.cookies["nyaya_csrf_token"]}).status_code==204
    assert c.get(ROOT+"/me").status_code==401
    assert c.get(ROOT+"/me",headers=headers(a)).is_success


def test_no_password_in_errors():
    with TestClient(app) as c:
        for value in ("quietprivate","VeryLong1#"*10):
            r=c.post(ROOT+"/register",json=dict(name="Sam",email="example@example.com",password=value))
            assert r.status_code==422 and value not in r.text and "input" not in r.text
            assert "no-store" in r.headers["cache-control"]


def test_explicit_embedding_permission(monkeypatch):
    monkeypatch.setattr(get_settings(),"ALLOW_EXTERNAL_EMBEDDINGS",False)
    with pytest.raises(RuntimeError, match="Remote embedding disabled"):
        _embed_via_openai_compatible_batch(["fixture"],api_base="https://example.invalid",api_key="test",model="mock",dim=8)


def test_production_settings():
    s=Settings(ENVIRONMENT="production",CSRF_ENFORCE_FOR_COOKIES=False,
               CORS_ORIGINS="*",DATA_ENCRYPTION_KEY="invalid")
    with pytest.raises(RuntimeError) as exc:
        validate_runtime_security(s)
    for field in ("CSRF","CORS_ORIGINS","DATA_ENCRYPTION_KEY"):
        assert field in str(exc.value)


def test_report_access_requires_current_sources():
    from types import SimpleNamespace
    from unittest.mock import Mock
    from app.services.report_service import _can_access_report
    lawyer = SimpleNamespace(role="junior", user_id=3)
    case = SimpleNamespace(case_id=4, owner_id=2)
    db = Mock()
    db.scalar.return_value = SimpleNamespace(access_status="active")
    db.get.return_value = None
    for source in ("invalid", "[9]", '["unknown"]', "{}"):
        report = SimpleNamespace(generated_by=3, source_doc_ids=source)
        assert not _can_access_report(db, report, case, lawyer)


def test_session_list_highlights_device_and_expiration(pair):
    c, a, b = pair
    with SessionLocal() as db:
        previous = db.get(UserSession, decode_token(a["access_token"])["sid"])
        previous.last_seen_at = datetime.now(timezone.utc)-timedelta(days=1)
        db.commit()
    devices = c.get(ROOT+"/sessions", headers=headers(b)).json()
    assert sum(x["current"] for x in devices)==1
    assert all(x["current"]==x["is_active"] and x["expired"]!=x["current"] for x in devices)
