"""Synthetic PLKI integration tests. No live provider or client data."""

import io, time, shutil, statistics
import pytest, httpx
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.db.models import User, Firm, FirmMember, Case, Note
from app.db.models.knowledge import Edition
from app.core.encryption import encrypt_text
from app.agents import llm_helper
from uuid import uuid4

url = "/api/v1/knowledge"


@pytest.fixture(scope="module")
def env():
    with pytest.MonkeyPatch.context() as m:
        for flag in [
            "ENABLE_PLKI",
            "ENABLE_SHARED_LIBRARY",
            "ENABLE_KNOWLEDGE_DRAFTING",
            "ENABLE_PERSONAL_LIBRARY",
        ]:
            m.setattr(get_settings(), flag, True)
        with TestClient(app) as client:
            actors = []
            for role in ["senior", "junior", "advocate", "public_user"]:
                email = uuid4().hex + "@example.com"
                res = client.post(
                    "/api/v1/auth/register",
                    json=dict(
                        role=role,
                        name="Test Advocate",
                        email=email,
                        password="OnlyTest@8792",
                    ),
                )
                assert res.status_code == 201, res.text
                with SessionLocal() as db:
                    uid = db.scalar(select(User.user_id).filter_by(email=email))
                actors.append(
                    (uid, dict(Authorization="Bearer " + res.json()["access_token"]))
                )
                client.cookies.clear()
            with SessionLocal() as db:
                f = Firm(name="Demo Chamber", owner_user_id=actors[0][0])
                case = Case(title="Land", category="Civil", owner_id=actors[0][0])
                db.add_all([f, case])
                db.flush()
                db.add(FirmMember(firm_id=f.firm_id, user_id=actors[1][0]))
                db.add(
                    Note(
                        case_id=case.case_id,
                        owner_id=actors[0][0],
                        note_text=encrypt_text("Riverstone confidential chronology"),
                    )
                )
                db.commit()
                yield client, actors, f.firm_id, case.case_id


def add(env, title, cat, text=None, file=None, actor=0, status=200, **meta):
    import json

    c, a, *_ = env
    r = c.post(
        url,
        headers=a[actor][1],
        data={
            "metadata": json.dumps(dict(category=cat, title=title, **meta)),
            "note": text or "",
        },
        files={"file": file} if file else None,
    )
    assert r.status_code == status, r.text
    return r.json()


def ask(env, q, actor=0, status=200, **args):
    c, a, *_ = env
    r = c.post(url + "/search", headers=a[actor][1], json=dict(query=q, **args))
    assert r.status_code == status, r.text
    return r.json()


def test_book_page_and_download(env):
    from reportlab.pdfgen.canvas import Canvas

    b = io.BytesIO()
    pdf = Canvas(b)
    for t in ["Preface", "Partition boundaries survey register"]:
        pdf.drawString(50, 700, t)
        pdf.showPage()
    pdf.save()
    r = add(env, "Manual", "Book", file=("manual.pdf", b.getvalue()))
    h = ask(env, "boundaries")["sources"][0]
    assert h["page"] == 2 and h["passage"] == "Partition boundaries survey register"
    c, a, *_ = env
    assert (
        c.get(url + "/" + str(r["id"]) + "?download=true", headers=a[0][1]).content
        == b.getvalue()
    )
    with SessionLocal() as db:
        e = db.scalar(select(Edition).filter_by(ref=r["id"]))
        assert e.original.startswith(b"NYAYA_ENC") and all(
            "boundaries" not in s for s in [e.pages, e.chunks, e.description]
        )


@pytest.mark.parametrize(
    "cat,token",
    [
        ("Note", "Possession"),
        ("Previous case", "Greenacre"),
        ("Judgment", "Easement"),
        ("Template", "Preliminary"),
    ],
)
def test_categories(env, cat, token):
    add(env, token, cat, token + " partition records")
    assert ask(env, token, category=cat)["sources"][0]["title"] == token


def test_multiple(env):
    add(env, "First", "Note", "Orchard map")
    add(env, "Second", "Previous case", "Orchard sketch")
    assert [x["title"] for x in ask(env, "orchard")["sources"]] == ["First", "Second"]


def test_existing_case(env):
    assert ask(env, "Riverstone")["sources"][0]["category"] == "Case note"
    assert not ask(env, "Riverstone", 1)["sources"]
    c, a, f, cid = env
    assert c.post(
        url + "/search", headers=a[1][1], json=dict(query="Riverstone", case_id=cid)
    ).status_code in (403, 404)


def provider(monkeypatch):
    cfg = get_settings()
    monkeypatch.setattr(cfg, "ENABLE_EXTERNAL_RESEARCH", True)
    monkeypatch.setattr(cfg, "BRAVE_SEARCH_KEY", "mock")
    calls = []

    def fake(*args, **kw):
        calls.append(kw["params"]["q"])
        return httpx.Response(
            200,
            request=httpx.Request("GET", args[0]),
            json={
                "web": {
                    "results": [
                        dict(
                            title="Fictional test",
                            url="https://www.indiacode.nic.in/demo",
                            description="Section 82 partition register is not required.",
                        )
                    ]
                }
            },
        )

    monkeypatch.setattr(httpx, "get", fake)
    return calls


def test_external_conflict_and_stale(env, monkeypatch):
    calls = provider(monkeypatch)
    add(
        env,
        "Old edition",
        "Act",
        "Section 82 partition register is required.",
        standing="Repealed",
    )
    r = ask(env, "partition register Alice-77889", topic="Partition")
    assert calls and "Alice" not in str(calls)
    assert r["sources"][-1]["verification"].startswith("Unverified")
    assert "conflict" in str(r["warnings"]) and "repeal" in str(r["warnings"])


def test_no_web_for_sufficient(env, monkeypatch):
    calls = provider(monkeypatch)
    add(env, "Review", "Act", "Lighthouse zoning", standing="Reviewed")
    assert not ask(env, "lighthouse zoning", topic="Contracts")["warnings"]
    assert not calls


def test_no_answer(env):
    assert "No reliable" in ask(env, "xyzphonetic123")["conclusion"]


def test_model_failure(env, monkeypatch):
    provider(monkeypatch)
    monkeypatch.setattr(get_settings(), "PLKI_PUBLIC_MODEL", True)
    monkeypatch.setattr(llm_helper, "call_openrouter_json", lambda **kw: None)
    assert "model unavailable" in ask(env, "unknownxyz", topic="Bail")["web"]
    monkeypatch.setattr(httpx, "get", lambda *a, **kw: 1 / 0)
    assert "unavailable" in ask(env, "unknownxyz", topic="Bail")["web"]


def test_grant_and_revoke(env):
    c, a, f, cid = env
    r = add(env, "Restricted", "Book", "Cobalt chamber only")
    path = url + "/" + str(r["id"])

    def share(i):
        return path + "/share/" + str(a[i][0])

    for i in [1, 2]:
        assert not ask(env, "cobalt", i)["sources"]
        assert c.get(path, headers=a[i][1]).status_code == 404
    ask(env, "cobalt", 3, 403)
    assert (
        c.post(share(2), params=dict(firm=f, version=1), headers=a[0][1]).status_code
        == 403
    )
    assert c.post(share(1), params=dict(firm=f, version=1), headers=a[0][1]).is_success
    assert ask(env, "cobalt", 1)["sources"][0]["origin"] == "Shared chamber"
    assert c.get(path + "?download=true", headers=a[1][1]).status_code == 403
    assert c.delete(share(1), headers=a[0][1]).is_success
    assert not ask(env, "cobalt", 1)["sources"]
    assert c.get(path, headers=a[1][1]).status_code == 404


def test_ocr(env):
    if not shutil.which("tesseract"):
        pytest.skip("Tesseract required")
    from PIL import Image, ImageDraw

    im = Image.new("RGB", (900, 160), "white")
    ImageDraw.Draw(im).text((30, 40), "MORTGAGE REGISTER", font_size=55, fill="black")
    b = io.BytesIO()
    im.save(b, "PNG")
    add(env, "Scan", "Book", file=("scan.png", b.getvalue()))
    assert ask(env, "mortgage")["sources"][0]["page"] == 1


def test_docx(env):
    from docx import Document

    doc = Document()
    doc.add_paragraph("Seabird conveyance")
    b = io.BytesIO()
    doc.save(b)
    add(env, "Word", "Auto", file=("record.docx", b.getvalue()))
    assert ask(env, "seabird")["sources"][0]["page"] is None


def test_versions_archive_delete(env):
    c, a, *_ = env
    hdr = a[0][1]
    r = add(env, "One", "Note", "Violet manuscript")
    add(env, "Duplicate", "Note", "Violet manuscript", status=409)
    path = url + "/" + str(r["id"])
    data = dict(metadata='{"title":"Two"}', rid=r["id"], version=1)
    assert (
        c.post(
            url, headers=hdr, data=data, files={"file": ("empty.pdf", b"%PDF-bad")}
        ).status_code
        == 422
    )
    assert (
        c.post(url, headers=hdr, data=dict(**data, note="Violet revision")).json()[
            "revision"
        ]
        == 2
    )
    assert c.get(path + "?version=1", headers=hdr).json()["pages"] == [
        "Violet manuscript"
    ]
    assert c.post(path + "/archive?archived=true", headers=hdr).is_success
    assert not ask(env, "violet")["sources"]
    assert c.delete(path, headers=hdr).is_success
    assert c.get(path, headers=hdr).status_code == 404


def test_benchmark(env):
    words = [
        "albatross",
        "beryllium",
        "carnation",
        "dragonfly",
        "evergreen",
        "fuchsia",
        "glacier",
        "hibiscus",
    ]
    for word in words:
        add(env, word, "Book", word + " teaching record", actor=2)
    elapsed = []
    hits = found = exact = leaks = 0
    for w in words:
        start = time.perf_counter()
        items = ask(env, w, 2)["sources"]
        elapsed.append((time.perf_counter() - start) * 1000)
        found += len(items)
        hits += sum(h["title"] == w for h in items)
        exact += sum(h["passage"] == w + " teaching record" for h in items)
        leaks += sum(h["title"] == w for h in ask(env, w, 1)["sources"])
    print("BENCH", hits, found, exact, leaks, statistics.median(elapsed), max(elapsed))
    assert hits == exact == len(words) and not leaks


def test_review_modes(env):
    add(env, "Dated record", "Previous case", "Horizon review dated 2024-03-10")
    for mode in [
        "intelligence",
        "evidence",
        "gaps",
        "notes",
        "drafting",
        "orchestrator",
    ]:
        r = ask(env, "horizon", mode=mode, case_id=env[3])
        if mode in ("drafting", "orchestrator"):
            assert "Prior argument" in str(r["guide"])
        if mode == "intelligence":
            assert "2024-03-10" in str(r["guide"])


def test_gates(env, monkeypatch):
    monkeypatch.setattr(get_settings(), "ENABLE_PLKI", False)
    ask(env, "garden", status=404)


def test_future_and_scanned_pdf(env):
    if not shutil.which("tesseract"):
        pytest.skip("Tesseract required")
    from PIL import Image, ImageDraw

    im = Image.new("RGB", (1100, 200), "white")
    ImageDraw.Draw(im).text((70, 50), "TAMARIND SURVEY", font_size=56, fill="black")
    b = io.BytesIO()
    im.save(b, "PDF", resolution=150)
    add(env, "Scan PDF", "Act", file=("scan.pdf", b.getvalue()), effective="2099-02-01")
    r = ask(env, "tamarind")
    assert r["sources"][0]["page"] == 1 and "future" in str(r["warnings"])


def test_no_noise_in_conflict_review(env):
    add(
        env,
        "First version",
        "Act",
        "Section 923 Lemonstone entry is required. Repealed later.",
    )
    add(
        env,
        "Second version",
        "Judgment",
        "Section 923 Lemonstone entry is not required.",
    )
    add(env, "Practice", "Book", "Check the Lemonstone entry and address.")
    result = ask(env, "Lemonstone entry")
    assert len([w for w in result["warnings"] if "Possible conflict" in w]) == 1


def test_withdrawn_during_public_lookup(env, monkeypatch):
    from app.agents import legal_research_agent
    from app.db.models.knowledge import Grant
    c,a,f,_=env
    r=add(env,"Restricted training source","Book","Riverside training proof")
    url_share=url+"/"+str(r["id"])+"/share/"+str(a[1][0])
    assert c.post(url_share,params=dict(firm=f,version=1),headers=a[0][1]).is_success

    def withdraw(_topic):
        with SessionLocal() as db:
            db.delete(db.get(Grant,(r["id"],a[1][0])))
            db.commit()
        return [],"Offline"

    monkeypatch.setattr(legal_research_agent,"public_research",withdraw)
    res=ask(env,"Riverside",actor=1,topic="Partition",status=409)
    assert "training proof" not in str(res)
