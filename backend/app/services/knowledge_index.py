"""Bounded local-only extraction. Never contact a vision or embedding provider."""

from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
import json, re, threading
from fastapi import HTTPException
from app.core.config import get_settings
from app.core.encryption import encrypt_bytes, encrypt_text
from app.core.upload_security import validate_uploaded_file
from app.services.chunking_service import chunk_legal_document
from app.services.embedding_service import embed_texts, _embed_local_multilingual_dense as _hash_embed
from app.db.models.knowledge import Edition

pdf_lock = threading.Lock()
DIM = 256
TYPES = ["Book", "Act", "Judgment", "Note", "Previous case", "Research", "Template"]

# Multilingual & statutory transition query expansion (IPC/CrPC/IEA <-> BNS/BNSS/BSA + EN/HI/TE)
_LEGAL_SYNONYMS: dict[str, tuple[str, ...]] = {
    "bail": ("anticipatory", "regular bail", "bnss 480", "bnss 482", "crpc 438", "crpc 437", "जमानत", "బెయిల్"),
    "anticipatory": ("bail", "bnss 482", "crpc 438", "apprehension of arrest", "अग्रिम जमानत"),
    "custody": ("remand", "police custody", "bnss 187", "crpc 167", "detention"),
    "remand": ("police custody", "judicial custody", "bnss 187", "crpc 167"),
    "420": ("cheating", "bns 318", "ipc 420", "dishonest inducement"),
    "318": ("cheating", "ipc 420", "bns 318"),
    "438": ("anticipatory bail", "bnss 482", "crpc 438"),
    "482": ("quash", "bnss 528", "anticipatory bail", "bnss 482"),
    "528": ("quash", "inherent powers", "crpc 482", "bnss 528"),
    "65b": ("electronic evidence", "bsa 63", "certificate"),
    "63": ("electronic evidence", "iea 65b", "bsa 63"),
    "41a": ("notice of appearance", "bnss 35", "arnesh kumar"),
    "35": ("notice of appearance", "crpc 41a", "bnss 35"),
    "partition": ("co-parcener", "ancestral property", "preliminary decree", "share", "విభజన", "बंटवारा"),
    "maintenance": ("alimony", "bnss 144", "crpc 125", "spouse", "child"),
    "injunction": ("stay", "order 39", "balance of convenience", "irreparable injury"),
    "cheque": ("138", "negotiable instruments", "dishonour", "statutory notice"),
    "divorce": ("dissolution", "hindu marriage act", "section 13", "cruelty"),
    "జमानत": ("bail", "anticipatory", "bnss 480", "bnss 482"),
    "जमानत": ("bail", "anticipatory", "bnss 480", "bnss 482"),
    "బెయిల్": ("bail", "anticipatory", "bnss 480", "bnss 482"),
    "విభజన": ("partition", "ancestral property", "decree"),
    "बंटवारा": ("partition", "ancestral property", "decree"),
    "ఆస్తి": ("property", "title", "partition", "possession"),
    "संपत्ति": ("property", "title", "partition", "possession"),
}


def embed(text: str, dim: int = DIM) -> list[float]:
    """Use local transformer when enabled & installed; otherwise deterministic local hash fallback."""
    provider = get_settings().EMBEDDING_PROVIDER
    if provider == "local_transformer":
        try:
            vec = embed_texts([text])[0]
            if len(vec) == dim:
                return vec
        except Exception:
            pass
    return _hash_embed(text, dim)


def expand_legal_query(query: str) -> list[str]:
    """Generate focused query variants using Indian statutory transition & multilingual legal synonyms."""
    base = (query or "").strip()
    if not base:
        return []
    ql = base.lower()
    expansions: list[str] = [base]
    added_terms: list[str] = []
    for key, syns in _LEGAL_SYNONYMS.items():
        if key in ql:
            for syn in syns[:3]:
                if syn.lower() not in ql and syn not in added_terms:
                    added_terms.append(syn)
    if added_terms:
        expansions.append(base + " " + " ".join(added_terms[:6]))
        expansions.append(" ".join(added_terms[:6]))
    return list(dict.fromkeys(expansions))[:3]


def content_fingerprint(text: str) -> str:
    """Normalized whitespace SHA-256 fingerprint for near-exact duplicate detection."""
    norm = re.sub(r"\s+", " ", (text or "").strip().lower())
    return sha256(norm.encode("utf-8", errors="ignore")).hexdigest()[:24]


def pack(value):
    return encrypt_text(json.dumps(value, ensure_ascii=False))


def ocr(image):
    import pytesseract
    from app.services.ocr_service import deskew_image, resolve_tesseract_options

    if image.width * image.height > 20000000:
        raise ValueError()
    options = resolve_tesseract_options()
    prepared = deskew_image(image)
    return pytesseract.image_to_string(prepared, timeout=20, **options).strip()


def extract(raw, ext):
    if ext == ".txt":
        return [raw.decode("utf-8-sig")]
    if ext == ".docx":
        from docx import Document

        with ZipFile(BytesIO(raw)) as archive:
            if sum(x.file_size for x in archive.infolist()) > 32000000:
                raise ValueError()
        doc = Document(BytesIO(raw))
        return [
            "\n".join(
                [p.text for p in doc.paragraphs]
                + [
                    " | ".join(c.text for c in row.cells)
                    for t in doc.tables
                    for row in t.rows
                ]
            )
        ]
    if ext != ".pdf":
        from PIL import Image

        with Image.open(BytesIO(raw)) as im:
            return [ocr(im)]
    import pypdfium2 as pdf

    cfg = get_settings()
    max_pdf_pages = max(1, int(getattr(cfg, "PLKI_MAX_PDF_PAGES", 350)))
    max_scan_pages = max(1, int(getattr(cfg, "PLKI_MAX_SCANNED_PAGES", 30)))
    pages = []
    with pdf_lock:
        source = pdf.PdfDocument(raw)
        try:
            if len(source) > max_pdf_pages:
                raise ValueError()
            scans = 0
            for page in source:
                text = page.get_textpage().get_text_bounded().strip()
                if not text:
                    scans += 1
                    if scans > max_scan_pages or page.get_width() * page.get_height() > 5000000:
                        raise ValueError()
                    text = ocr(page.render(scale=2).to_pil())
                pages.append(text)
                page.close()
        finally:
            source.close()
    return pages


def signals(text):
    return dict(
        citations=list(
            dict.fromkeys(
                re.findall(
                    r"(?i)\b(?:section|article|rule|sec\.)\s*\d+[a-z]*(?:\(\w+\))*|\(\d{4}\)\s*\d+\s*SCC\s*\d+|AIR\s+\d{4}\s+\w+\s+\d+",
                    text,
                )
            )
        )[:35],
        dates=re.findall(
            r"\b(?:\d{4}-\d\d-\d\d|\d{1,2}[./-]\d{1,2}[./-]\d{4})\b", text
        )[:10],
        case_numbers=re.findall(
            r"(?i)\b(?:appeal|case|petition|crime|suit)\s*(?:no\.?)?\s*\d+[\s/]+(?:of )?\d{4}",
            text,
        )[:5],
        courts=re.findall(
            r"(?i)\b(?:Supreme Court of India|(?:[A-Za-z]+ ){0,2}High Court)\b", text
        )[:3],
    )


def chunks(pages, physical=True):
    for n, text in enumerate(pages, 1):
        for para_idx, c in enumerate(chunk_legal_document(text), 1):
            yield dict(
                page_no=n if physical else None,
                para_no=para_idx,
                section_heading=c.section_heading,
                chunk_text=encrypt_text(" " + c.text),
                embedding_vector=json.dumps(embed(c.text, DIM)),
            )


def index(ref, number, raw, name, metadata):
    name, ext = validate_uploaded_file(
        filename=name,
        content=raw,
        allowed_extensions={".txt", ".pdf", ".docx", ".jpg", ".jpeg", ".png"},
        max_size_mb=10,
    )
    if raw.startswith(b"NYAYA_ENC_V1:"):
        raise HTTPException(422, "Reserved file header")
    try:
        pages = extract(raw, ext)
        text = "\n".join(pages)
        if not text.strip() or len(text) > 1500000:
            raise ValueError()
        parts = list(chunks(pages, ext not in {".docx", ".txt"}))
        if not parts:
            raise ValueError()
    except Exception as exc:
        raise HTTPException(
            422,
            "Indexing failed. Check readable text, Tesseract for scans, and page limits. No revision saved.",
        ) from exc
    if metadata["category"] == "Auto":
        metadata["category"] = next(
            (
                cat
                for pat, cat in [
                    (r"judg[e]?ment|SCC \d", "Judgment"),
                    (r"bare act|enacted|legislation", "Act"),
                    (r"chapter", "Book"),
                    (r"prayer|affidavit", "Template"),
                ]
                if re.search(pat, text, re.I)
            ),
            "Research",
        )
    languages = [
        lang
        for pat, lang in [
            (r"[అ-౿]", "Telugu"),
            (r"[ऀ-ॿ]", "Devanagari"),
            (r"[a-zA-Z]", "Latin"),
            (r"[஀-௿]", "Tamil"),
            (r"[ಀ-೿]", "Kannada"),
            (r"[ഀ-ൿ]", "Malayalam"),
            (r"[ঀ-৿]", "Bengali"),
        ]
        if re.search(pat, text)
    ]
    metadata.update(
        filename=name,
        languages=languages,
        blank_pages=[i + 1 for i, p in enumerate(pages) if not p.strip()],
        content_fingerprint=content_fingerprint(text),
        page_count=len(pages),
        chunk_count=len(parts),
        **signals(text),
    )
    return Edition(
        ref=ref,
        number=number,
        original=encrypt_bytes(raw),
        description=pack(metadata),
        pages=pack(pages),
        chunks=pack(parts),
    )
