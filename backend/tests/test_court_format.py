from types import SimpleNamespace
from pathlib import Path
from io import BytesIO
import pytest
from docx import Document
from pypdf import PdfReader
from app.services.court_format import compose_court,PROFILES,CUSTODY
from app.services.court_export import pdf_copy,word_copy
from app.services.draft_template_service import detect_document_type_from_request
from app.schemas.rag_draft_report import DraftGenerateRequest
from app.services.draft_validation_service import pending_fields

case=SimpleNamespace(title="Demo hearing",court_name="District Court",case_number="Case 25",
                     client_name="Our client",description="")

def sample():
    file=Path(__file__).resolve().parents[2]/"example"/"custody.json"
    req=DraftGenerateRequest.model_validate_json(file.read_text(encoding="utf-8"))
    return compose_court(case,req,[])


@pytest.mark.parametrize("kind",list(PROFILES))
def test_case_type(kind):
    req=DraftGenerateRequest(document_type=kind,brief={"respondent":"Other party"})
    text=compose_court(case,req,[])
    assert "Between:-" in text and "Counsel for " in text and pending_fields(text)
    assert ("POLICE CUSTODY PETITION" in text)==(kind==CUSTODY)
    assert ("Without prejudice" not in text)
    assert ("VERIFICATION" in text)==(kind in {"Affidavit","Counter Affidavit","Written Statement"})
    if kind in {"Written Statement","Counter Affidavit"}:
        assert text.index("Other party") < text.index("Our client")
    assert "Example Nagar" not in text and "D. Sen" not in text


def test_trial_copy():
    assert detect_document_type_from_request("Draft objections to police custody petition")==CUSTODY
    s=sample()
    assert not pending_fields(s)
    assert s.index("Without prejudice") < s.index("PRAYER:-") < s.index("Counsel for")
    d=Document(BytesIO(word_copy(s)))
    assert d.styles["Normal"].font.name=="Book Antiqua"
    assert d.styles["Normal"].font.size.pt==12
    assert abs(d.sections[0].left_margin.mm-25.4)<.1
    assert d.paragraphs[0].runs[0].bold
    assert next(p for p in d.paragraphs if p.text.startswith("PRAYER:-")).runs[0].underline
    pdf=PdfReader(BytesIO(pdf_copy(s)))
    combined=" ".join(page.extract_text() for page in pdf.pages)
    assert "PRAYER" in combined and "Example Nagar" in combined and "Approved by" not in combined
