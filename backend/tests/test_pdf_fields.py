from app.services.draft_validation_service import pending_fields
from app.services.draft_template_service import list_templates
from app.services.pdf_render import LegalPDF
from pypdf import PdfReader
from io import BytesIO


def test_template_fields_and_numbered_citations():
    for template in list_templates():
        for field in template.placeholder_fields:
            assert field in pending_fields(field)
    assert not pending_fields("Court record [12] and [2025] SCC")


def test_pdf_telugu():
    pdf = LegalPDF("Statement", "Case", "Reviewed")
    pdf.line_text("తెలుగు న్యాయం")
    page = PdfReader(BytesIO(bytes(pdf.output()))).pages[0]
    text = page.extract_text()
    assert "తెలుగు" in text and "■" not in text
