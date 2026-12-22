from types import SimpleNamespace
from pathlib import Path
from app.schemas.rag_draft_report import DraftGenerateRequest
from app.services.pleading_service import compose, extract, acceptable

EXAMPLE = Path(__file__).resolve().parents[2] / "example"
case = SimpleNamespace(title="renewal of the licence for stall 17", case_number="Demo 17/2026",
                       court_name="Fictional Court of Example Nagar", description="The Petitioner operates a bookstall at the municipal market under a licence issued by the Board.", client_name="Anika Rao")


def example():
    req = DraftGenerateRequest.model_validate_json((EXAMPLE/"brief.json").read_text(encoding="utf8"))
    records = extract([(1,"record.txt",(EXAMPLE/"record.txt").read_text(encoding="utf8"))], "MB-214")
    return compose(case,req,records)


def test_petition():
    text = example()
    assert "Annexure 1, p. 4" in text and "B. The scope" in text
    assert text.index("INTERIM PRAYER") < text.index("FINAL PRAYER") < text.index("VERIFICATION")
    assert "inward entry 74" in text and "sole reason" in text


def test_missing_fields_and_paired_record():
    text = (EXAMPLE/"record.txt").read_text(encoding="utf8")
    rows = extract([(1,"record.txt","x"*4000+"\n"+text)], "MB-214")
    draft = compose(case,DraftGenerateRequest(document_type="Petition"),rows)
    assert "Apparent inconsistency" in draft and "[VERIFY SPECIFIC FINAL RELIEF" in draft
    rows = extract([(1,"record.txt",text.replace("MB-214 under","MB-999 under"))],"")
    assert "Apparent inconsistency" not in compose(case,DraftGenerateRequest(document_type="Petition"),rows)


def test_weak_or_invented_revisions_are_rejected():
    base = example()
    assert not acceptable("Some facts",base,{},False,True)
    assert not acceptable(base+" (2099) 12 SCC 999",base,{"original":base},False,True)
