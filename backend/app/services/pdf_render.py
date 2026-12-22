"""Local, shaped Unicode PDF rendering. No client text leaves this process."""
from pathlib import Path
from fpdf import FPDF

FONT_DIR = Path(__file__).resolve().parents[1] / "fonts"


class LegalPDF(FPDF):
    def __init__(self, title, header, footer):
        super().__init__()
        self.heading = header
        self.notice = footer
        self.set_title(title)
        self.set_margins(18, 24, 18)
        self.set_auto_page_break(True, margin=24)
        fonts = sorted(FONT_DIR.glob("*.ttf"))
        for path in fonts:
            self.add_font(path.stem, fname=str(path))
        self.set_font("latin", size=11)
        self.set_fallback_fonts([p.stem for p in fonts if p.stem != "latin"])
        self.set_text_shaping(True)
        self.add_page()

    def header(self):
        self.set_y(8)
        self.line_text(self.heading[:120], 8, True)
        self.set_y(max(self.get_y(), 24))

    def footer(self):
        self.set_y(-19)
        self.line_text(f"Page {self.page_no()}   |   {self.notice}", 8, True)

    def line_text(self, text, size=11, accent=False):
        self.set_font("latin", size=size)
        self.set_text_color(*((20, 74, 99) if accent else (28, 36, 47)))
        self.multi_cell(0, size * .56, str(text), new_x="LMARGIN", new_y="NEXT")

    def section(self, text):
        self.ln(3)
        self.line_text(text, 13, True)
