"""Produce a court copy without workspace labels or internal review comments."""
from io import BytesIO
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.shared import Mm, Pt
from .court_format import blocks
from .pdf_render import LegalPDF, FONT_DIR


def word_copy(text):
    doc=Document()
    section=doc.sections[0]
    section.page_width,section.page_height=Mm(210),Mm(297)
    section.left_margin=section.right_margin=section.top_margin=section.bottom_margin=Mm(25.4)
    style=doc.styles["Normal"]
    style.font.name="Book Antiqua"
    style.font.size=Pt(12)
    for kind,value in blocks(text):
        p=doc.add_paragraph()
        f=p.paragraph_format
        f.space_before=Pt(0)
        f.space_after=Pt(9 if kind in {"body","numbered","lead","prayer","role"} else 4)
        f.line_spacing=1.5 if kind in {"body","numbered","lead"} else 1.0
        f.widow_control=True
        f.keep_with_next=kind in {"title","lead","court","number","caption","right","prayer"} or value.startswith("Date:")
        p.alignment=({"court":Align.CENTER,"title":Align.CENTER,"role":Align.RIGHT,"right":Align.RIGHT,
                      "body":Align.JUSTIFY,"numbered":Align.JUSTIFY,"prayer":Align.JUSTIFY}.get(kind,Align.LEFT))
        if kind=="numbered":
            f.left_indent=Mm(9)
            f.first_line_indent=Mm(-9)
            value=value.replace(" ","\t",1)
            f.tab_stops.add_tab_stop(Mm(9))
        if kind=="prayer":
            r=p.add_run("PRAYER:-")
            r.bold=r.underline=True
            value=value[len("PRAYER:-"):]
        run=p.add_run(value)
        run.bold=kind in {"court","title"}
    data=BytesIO()
    doc.save(data)
    return data.getvalue()


class CourtPDF(LegalPDF):
    def header(self):
        pass

    def footer(self):
        pass


def pdf_copy(text):
    pdf=CourtPDF("Court pleading","","")
    for style,weight in (("","Regular"),("B","Bold")):
        pdf.add_font("court",style=style,fname=str(FONT_DIR/"court"/f"NotoSerif-{weight}.ttf"))
    pdf.set_fallback_fonts([p.stem for p in sorted(FONT_DIR.glob("*.ttf"))],exact_match=False)
    pdf.set_margins(25.4,25.4,25.4)
    pdf.set_auto_page_break(True,margin=25.4)
    pdf.set_xy(25.4,25.4)
    for kind,value in blocks(text):
        height=6.35 if kind in {"body","numbered","lead"} else 5.3
        if kind in {"right","title","prayer","lead"} and pdf.will_page_break(74 if kind=="prayer" else 32):
            pdf.add_page()
        pdf.set_font("court", "B" if kind in {"court","title"} else "",12)
        align={"court":"C","title":"C","right":"R","role":"R","body":"J","numbered":"J","prayer":"J"}.get(kind,"L")
        if kind=="prayer":
            pdf.set_font("court","BU",12)
            pdf.cell(0,6,"PRAYER:-",new_x="LMARGIN",new_y="NEXT")
            pdf.set_font("court","",12)
            value=value[len("PRAYER:-"):].strip()
        if value:
            pdf.multi_cell(0,height,value,align=align,new_x="LMARGIN",new_y="NEXT")
        pdf.ln(3 if kind in {"body","numbered","role","lead"} else 1.4)
    return bytes(pdf.output())
