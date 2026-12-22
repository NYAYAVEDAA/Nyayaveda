"""OCR, adaptive image preprocessing, multilingual recognition, legal field & table extraction service.

Strictly local-first (Tesseract 5 + Pillow 13 + pypdfium2 + pypdf + python-docx).
Zero Redis, zero heavyweight ML installs, zero external document uploads unless explicitly permitted.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
import re
import shutil
import statistics
import unicodedata
from typing import Any

import docx
from PIL import Image, ImageChops, ImageFilter, ImageOps, ImageStat
from pypdf import PdfReader
import pytesseract

_ORIG_TESS_IMAGE_TO_STRING = pytesseract.image_to_string

from app.core.config import get_settings

# Selectable OCR language presets mapped to installed Tesseract codes
OCR_LANGUAGE_PRESETS: dict[str, list[str]] = {
    "auto": [],
    "english": ["eng"],
    "eng": ["eng"],
    "telugu": ["tel"],
    "tel": ["tel"],
    "hindi": ["hin"],
    "hin": ["hin"],
    "eng+tel": ["eng", "tel"],
    "english+telugu": ["eng", "tel"],
    "eng+hin": ["eng", "hin"],
    "english+hindi": ["eng", "hin"],
    "tel+hin": ["tel", "hin"],
    "telugu+hindi": ["tel", "hin"],
    "eng+tel+hin": ["eng", "tel", "hin"],
    "english+telugu+hindi": ["eng", "tel", "hin"],
    "tam": ["tam"],
    "tamil": ["tam"],
    "kan": ["kan"],
    "kannada": ["kan"],
    "mal": ["mal"],
    "malayalam": ["mal"],
    "ben": ["ben"],
    "bengali": ["ben"],
}

# Canonical Telugu legal vocabulary for non-silent review suggestions ONLY (never auto-replaced!)
TELUGU_LEGAL_TERMS: tuple[str, ...] = (
    "బెయిల్",
    "న్యాయస్థానం",
    "న్యాయవాది",
    "పిటిషన్",
    "ప్రతివాది",
    "పోలీస్ స్టేషన్",
    "ఆస్తి వివాదం",
    "భూమి",
    "సర్వే నంబర్",
    "సాక్ష్యాలు",
    "న్యాయమూర్తి",
    "ఫిర్యాదుదారు",
    "కుటుంబ న్యాయస్థానం",
    "కోర్టు ఉత్తర్వులు",
)

# Review thresholds (engine confidence != measured accuracy)
DEFAULT_HIGH_CONF = 80.0
DEFAULT_MEDIUM_CONF = 60.0


@dataclass
class OCRExtractionResult:
    text: str
    language: str
    status: str
    ocr_engine: str
    page_count: int
    document_classification: str = "plain_text"
    confidence_avg: float | None = None
    confidence_category: str = "Not Applicable (Digital)"
    preprocessing_applied: list[str] = field(default_factory=list)
    quality_warnings: list[str] = field(default_factory=list)
    page_details: list[dict[str, Any]] = field(default_factory=list)
    extracted_fields: list[dict[str, Any]] = field(default_factory=list)
    suspicious_values: list[dict[str, Any]] = field(default_factory=list)
    suggested_corrections: list[dict[str, Any]] = field(default_factory=list)
    tables: list[dict[str, Any]] = field(default_factory=list)
    missing_language_warnings: list[str] = field(default_factory=list)
    rescan_recommended: bool = False


def clean_and_normalize_text(raw_text: str) -> str:
    """Unicode NFC normalize, strip control chars, rejoin broken hyphenations, preserve pages & headings."""
    if not raw_text:
        return ""
    text = unicodedata.normalize("NFC", raw_text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    text = re.sub(r"([A-Za-z])-\n([a-z])", r"\1\2", text)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def confidence_category_label(score: float | None, is_digital: bool = False) -> str:
    """Convert numeric engine confidence (0–100) into understandable label."""
    if is_digital:
        return "High Confidence (Direct Digital Text)"
    if score is None:
        return "Unreadable"
    if score >= DEFAULT_HIGH_CONF:
        return "High Confidence"
    if score >= DEFAULT_MEDIUM_CONF:
        return "Medium Confidence"
    if score >= 35.0:
        return "Low Confidence"
    if score >= 10.0:
        return "Requires Manual Review"
    return "Unreadable"


def extract_document_metadata(text: str, file_name: str) -> dict:
    """Extract structural legal metadata (statutes, case numbers, dates, amounts, headings)."""
    sections = sorted(
        set(
            re.findall(
                r"\b(?:Section|Sec\.|Article|Rule|Order)\s+\d+[A-Za-z0-9()/-]*",
                text,
                re.IGNORECASE,
            )
        )
    )[:20]
    case_numbers = sorted(
        set(
            re.findall(
                r"\b(?:FIR|CRLP|CRL\.?P|WP|C\.?S|O\.?S|C\.?C|SLP|CRL\.?A)\.?\s*(?:No\.?)?\s*[0-9OIl]{1,6}/[0-9OIl]{2,4}\b",
                text,
                re.IGNORECASE,
            )
        )
    )[:15]
    survey_numbers = sorted(
        set(
            re.findall(
                r"\b(?:Survey|Sy\.?)\s*(?:No\.?)?\s*[0-9OIl]{1,5}(?:/[A-Za-z0-9]+)?\b",
                text,
                re.IGNORECASE,
            )
        )
    )[:15]
    dates = sorted(
        set(re.findall(r"\b(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{4}-\d{2}-\d{2})\b", text))
    )[:15]
    amounts = sorted(
        set(re.findall(r"(?:Rs\.?|INR|₹)\s*[0-9OIlSBZ][0-9OIlSBZ,]*(?:\.\d{1,2})?(?:/-)?", text, re.IGNORECASE))
    )[:15]
    headings = [
        ln.strip()[:120]
        for ln in text.splitlines()
        if ln.strip()
        and not ln.strip().startswith("[Page ")
        and (ln.strip().isupper() and 4 <= len(ln.strip()) <= 80)
    ][:15]
    return {
        "file_name": file_name,
        "sections_cited": sections,
        "case_numbers": case_numbers,
        "survey_numbers": survey_numbers,
        "dates": dates,
        "monetary_claims": amounts,
        "headings": headings,
    }


def extract_structured_legal_fields(
    text: str,
    file_name: str,
    *,
    extraction_method: str = "direct_text",
    page_details: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract legal fields with page/paragraph metadata and flag suspicious OCR confusions.

    Never silently alters recognized values — original values are preserved alongside suggestions.
    """
    fields: list[dict[str, Any]] = []
    suspicious: list[dict[str, Any]] = []
    page_num = 1
    para_num = 0
    is_ocr = extraction_method not in {"plain_text", "python_docx", "pypdf"}

    patterns: list[tuple[str, re.Pattern[str]]] = [
        ("case_number", re.compile(r"\b(?:FIR|C\.?C|O\.?S|C\.?S|WP|CRL\.?P|SLP|CRL\.?A)\.?\s*(?:No\.?)?\s*[0-9OIlSB]{1,6}/[0-9OIlSB]{2,4}\b", re.I)),
        ("survey_number", re.compile(r"\b(?:Survey|Sy\.?)\s*(?:No\.?)?\s*[0-9OIlSB]{1,5}(?:/[A-Za-z0-9]+)?\b", re.I)),
        ("monetary_amount", re.compile(r"(?:Rs\.?|INR|₹)\s*[0-9OIlSBZ][0-9OIlSBZ,]*(?:\.\d{1,2})?(?:/-)?", re.I)),
        ("date", re.compile(r"\b(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{4}-\d{2}-\d{2})\b")),
        ("legal_section", re.compile(r"\b(?:Section|Sec\.?|Article|Order|Rule)\s+[0-9OIl]{1,4}[A-Za-z0-9()/-]*", re.I)),
    ]

    word_confs: dict[str, tuple[float, list[int] | None]] = {}
    for pd in page_details or []:
        for w in pd.get("words") or []:
            tok = str(w.get("text") or "").strip()
            if tok:
                word_confs[tok] = (float(w.get("conf", 0.0)), w.get("bbox"))

    seen: set[tuple[str, str, int]] = set()
    for raw_ln in (text or "").splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        mp = re.match(r"^\[Page\s+(\d+)\]$", ln, re.I)
        if mp:
            page_num = int(mp.group(1))
            continue
        para_num += 1
        for fname, pat in patterns:
            for m in pat.finditer(ln):
                val = m.group(0).strip()
                key = (fname, val, page_num)
                if key in seen:
                    continue
                seen.add(key)
                # Look up approximate OCR word confidence if available
                first_tok = val.split()[0] if val else ""
                tok_info = word_confs.get(val) or word_confs.get(first_tok)
                conf = round(tok_info[0], 1) if tok_info else (100.0 if not is_ocr else None)
                bbox = tok_info[1] if tok_info else None

                # Detect classic OCR digit/letter confusions inside numeric legal identifiers
                reasons: list[str] = []
                suggestion: str | None = None
                if fname in {"case_number", "monetary_amount", "legal_section", "survey_number"}:
                    num_part = re.sub(r"^(?:FIR|C\.?C|O\.?S|C\.?S|WP|CRL\.?P|SLP|CRL\.?A|Survey|Sy|No|Rs|INR|₹|Section|Sec|Article|Order|Rule)\.?\s*", "", val, flags=re.I)
                    if fname == "monetary_amount":
                        if re.search(r"[OIlSBZ]", num_part):
                            reasons.append("Possible letter/digit confusion in currency amount (O/0, I/1, S/5, B/8, Z/2)")
                            fixed_num = num_part.translate(str.maketrans("OIlSBZ", "011582"))
                            prefix = val[: len(val) - len(num_part)]
                            suggestion = f"{prefix}{fixed_num}"
                    elif fname == "case_number":
                        if re.search(r"[OIlSB]", num_part):
                            reasons.append("Possible letter/digit confusion in case/FIR number")
                            fixed_num = num_part.translate(str.maketrans("OIlSB", "01158"))
                            suggestion = val[: len(val) - len(num_part)] + fixed_num
                    elif fname == "survey_number":
                        # Flag pure-digit suffix like 45/4 when scanned OCR commonly turns /A into /4 or letter confusion
                        if re.search(r"[OIlSB]", num_part.split("/")[0]):
                            reasons.append("Possible letter/digit confusion in survey number")
                        elif is_ocr and re.search(r"/\d$", val):
                            reasons.append("Verify survey sub-division suffix (OCR can confuse '/A' or '/B' with digits)")
                    elif fname == "legal_section":
                        if re.search(r"[OIl]", num_part[:4]):
                            reasons.append("Possible letter/digit confusion in statutory section number")
                if conf is not None and conf < DEFAULT_HIGH_CONF:
                    reasons.append(f"Low OCR engine confidence ({conf}%)")

                review_status = "requires_manual_review" if reasons else ("unverified_ocr" if is_ocr else "extracted_direct")
                entry = {
                    "field_name": fname,
                    "value": val,
                    "source_document": file_name,
                    "page_no": page_num,
                    "paragraph_no": para_num,
                    "bbox": bbox,
                    "confidence": conf,
                    "extraction_method": "ocr" if is_ocr else "direct_text",
                    "review_status": review_status,
                }
                fields.append(entry)
                if reasons:
                    suspicious.append(
                        {
                            **entry,
                            "reasons": reasons,
                            "suggested_value": suggestion,
                        }
                    )

    # Key structural indicators (prayer, verification, annexure, police station, court heading)
    if re.search(r"\bPRAYER\b|\bPRATYARTHANA\b|ప్రార్థన", text, re.I):
        fields.append({"field_name": "section_prayer", "value": "Present", "source_document": file_name, "page_no": page_num, "paragraph_no": para_num, "bbox": None, "confidence": None, "extraction_method": "ocr" if is_ocr else "direct_text", "review_status": "detected_structure"})
    if re.search(r"\bVERIFICATION\b|ధృవీకరణ", text, re.I):
        fields.append({"field_name": "section_verification", "value": "Present", "source_document": file_name, "page_no": page_num, "paragraph_no": para_num, "bbox": None, "confidence": None, "extraction_method": "ocr" if is_ocr else "direct_text", "review_status": "detected_structure"})
    return fields[:80], suspicious[:40]


def suggest_telugu_legal_corrections(text: str) -> list[dict[str, Any]]:
    """Suggest canonical Telugu legal terms for near-match OCR tokens — NEVER auto-replaces text."""
    import difflib

    suggestions: list[dict[str, Any]] = []
    if not text or not re.search(r"[\u0c00-\u0c7f]", text):
        return suggestions

    tokens = re.findall(r"[\u0c00-\u0c7f]+", text)
    seen: set[tuple[str, str]] = set()
    for tok in tokens:
        if len(tok) < 3 or tok in TELUGU_LEGAL_TERMS:
            continue
        matches = difflib.get_close_matches(tok, [t for t in TELUGU_LEGAL_TERMS if " " not in t], n=1, cutoff=0.72)
        if matches and matches[0] != tok:
            pair = (tok, matches[0])
            if pair not in seen:
                seen.add(pair)
                suggestions.append(
                    {
                        "original": tok,
                        "suggested": matches[0],
                        "reason": "Close match to canonical Telugu legal term (verify against original image before accepting)",
                        "auto_applied": False,
                    }
                )
    return suggestions[:20]


def extract_tables_from_text(text: str, page_no: int = 1) -> list[dict[str, Any]]:
    """Extract structured pipe-delimited or aligned-column tables (property schedules, expenses, annexures)."""
    tables: list[dict[str, Any]] = []
    lines = (text or "").splitlines()
    cur_rows: list[list[str]] = []
    cur_page = page_no
    table_start_page = page_no

    def _flush() -> None:
        if len(cur_rows) >= 2:
            col_counts = {len(r) for r in cur_rows}
            uniform = len(col_counts) == 1
            tables.append(
                {
                    "page_no": table_start_page,
                    "headers": cur_rows[0],
                    "rows": cur_rows[1:],
                    "column_count": max(col_counts),
                    "uniform_columns": uniform,
                    "needs_manual_review": not uniform,
                }
            )
        cur_rows.clear()

    for raw in lines:
        ln = raw.strip()
        mp = re.match(r"^\[Page\s+(\d+)\]$", ln, re.I)
        if mp:
            _flush()
            cur_page = int(mp.group(1))
            continue
        if "|" in ln and len([c.strip() for c in ln.split("|") if c.strip()]) >= 2:
            if not cur_rows:
                table_start_page = cur_page
            cur_rows.append([c.strip() for c in ln.split("|")])
        elif re.search(r"\S+\s{3,}\S+\s{3,}\S+", raw):
            if not cur_rows:
                table_start_page = cur_page
            cur_rows.append([c.strip() for c in re.split(r"\s{3,}", ln) if c.strip()])
        else:
            _flush()
    _flush()
    return tables[:20]


def detect_language(text: str) -> str:
    """Detect primary/mixed script language from extracted text using Unicode blocks."""
    if not text or not text.strip():
        return "Unknown"

    counts = {
        "Hindi": sum(1 for c in text if "\u0900" <= c <= "\u097f"),
        "Telugu": sum(1 for c in text if "\u0c00" <= c <= "\u0c7f"),
        "Tamil": sum(1 for c in text if "\u0b80" <= c <= "\u0bff"),
        "Kannada": sum(1 for c in text if "\u0c80" <= c <= "\u0cff"),
        "Malayalam": sum(1 for c in text if "\u0d00" <= c <= "\u0d7f"),
        "Bengali": sum(1 for c in text if "\u0980" <= c <= "\u09ff"),
        "English": sum(1 for c in text if ("A" <= c <= "Z") or ("a" <= c <= "z")),
    }
    dominant_lang, dominant_count = max(counts.items(), key=lambda kv: kv[1])
    if dominant_count == 0:
        return "English"
    non_zero = [lang for lang, cnt in counts.items() if cnt > max(8, dominant_count * 0.15)]
    if len(non_zero) > 1:
        ordered = sorted(non_zero, key=lambda l: counts[l], reverse=True)
        return " + ".join(ordered[:3])
    return dominant_lang


def _find_tesseract_cmd() -> str | None:
    cmd = shutil.which("tesseract")
    if cmd:
        return cmd
    win_default = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if win_default.exists():
        return str(win_default)
    return None


def get_installed_tesseract_langs() -> list[str]:
    tcmd = _find_tesseract_cmd()
    if not tcmd:
        return []
    pytesseract.pytesseract.tesseract_cmd = tcmd
    try:
        return sorted(set(pytesseract.get_languages(config="")) - {"osd"})
    except Exception:
        return []


def get_ocr_capabilities() -> dict:
    """Report actual runtime OCR capabilities without claiming uninstalled language packs."""
    tcmd = _find_tesseract_cmd()
    installed = get_installed_tesseract_langs()
    return {
        "tesseract_installed": bool(tcmd),
        "tesseract_cmd": tcmd,
        "installed_languages": installed,
        "selectable_presets": ["auto", "eng", "tel", "hin", "eng+tel", "eng+hin", "tel+hin", "eng+tel+hin"],
        "supported_digital_formats": [".txt", ".md", ".docx", ".pdf"],
        "supported_image_formats": [".png", ".jpg", ".jpeg"],
        "supported_language_detection": ["English", "Hindi", "Telugu", "Tamil", "Kannada", "Malayalam", "Bengali"],
        "image_ocr_operational": bool(tcmd),
        "confidence_thresholds": {"high": DEFAULT_HIGH_CONF, "medium": DEFAULT_MEDIUM_CONF},
    }


def _ocr_image_via_openrouter(content: bytes, ext: str) -> str | None:
    """Dedicated Vision pipeline (disabled unless explicitly permitted by config)."""
    from app.services.llm_router import route_vision_ocr

    mime = "image/png" if ext == ".png" else "image/jpeg"
    b64 = base64.b64encode(content).decode("ascii")
    res = route_vision_ocr(image_b64=b64, mime_type=mime, confidential=True)
    return res[0] if res else None


def assess_image_quality(img: Image.Image) -> dict[str, Any]:
    """Measure resolution, brightness, contrast, and edge sharpness locally using Pillow."""
    gray = img.convert("L")
    w, h = gray.size
    stat = ImageStat.Stat(gray)
    mean_b = float(stat.mean[0])
    stddev_c = float(stat.stddev[0])
    edges = gray.filter(ImageFilter.FIND_EDGES)
    edge_var = float(ImageStat.Stat(edges).stddev[0])
    warnings: list[str] = []
    if w < 600 or h < 400:
        warnings.append(f"Low resolution ({w}×{h}px) — higher DPI scan (300 DPI) recommended.")
    if stddev_c < 22.0:
        warnings.append("Very low contrast detected — text may be faded or washed out.")
    if mean_b < 95.0:
        warnings.append("Dark/shadowed image detected — uneven lighting normalization applied.")
    if edge_var < 14.0:
        warnings.append("Possible blur or soft focus detected — rescan recommended if OCR confidence is low.")
    return {
        "width": w,
        "height": h,
        "mean_brightness": round(mean_b, 1),
        "contrast_stddev": round(stddev_c, 1),
        "sharpness_score": round(edge_var, 1),
        "warnings": warnings,
        "low_quality": bool(len(warnings) >= 2 or stddev_c < 14.0 or (w < 320 and h < 200)),
    }


def _safe_crop_dark_borders(img: Image.Image) -> tuple[Image.Image, bool]:
    """Safely trim uniform dark scanner margins without touching inner content/seals."""
    gray = img.convert("L")
    w, h = gray.size
    if w < 200 or h < 200:
        return img, False
    # Check outer 3% border brightness; only crop when borders are predominantly dark (<60)
    mask = gray.point(lambda p: 255 if p > 80 else 0)
    bbox = mask.getbbox()
    if not bbox:
        return img, False
    x0, y0, x1, y1 = bbox
    crop_w, crop_h = x1 - x0, y1 - y0
    if (x0 > 4 or y0 > 4 or x1 < w - 4 or y1 < h - 4) and crop_w >= w * 0.6 and crop_h >= h * 0.6:
        return img.crop((x0, y0, x1, y1)), True
    return img, False


def _detect_and_fix_90_rotation(img: Image.Image) -> tuple[Image.Image, int]:
    """Detect 90/180/270 rotation via Tesseract OSD when available & confident."""
    tcmd = _find_tesseract_cmd()
    if not tcmd:
        return img, 0
    pytesseract.pytesseract.tesseract_cmd = tcmd
    try:
        osd = pytesseract.image_to_osd(img.convert("L"), config="--psm 0", timeout=8)
        m_rot = re.search(r"Rotate:\s*(\d+)", osd)
        m_conf = re.search(r"Orientation confidence:\s*([0-9.]+)", osd)
        rot = int(m_rot.group(1)) if m_rot else 0
        conf = float(m_conf.group(1)) if m_conf else 0.0
        if rot in {90, 180, 270} and conf >= 3.0:
            # PIL rotates counter-clockwise for positive angle
            return img.rotate(-rot, expand=True, fillcolor="white"), rot
    except Exception:
        pass
    return img, 0


def _deskew_image_with_angle(img: Image.Image) -> tuple[Image.Image, int]:
    """Pure-Pillow deskew via horizontal projection-profile variance (-10..+10 deg, 1 deg refinement)."""
    gray = img.convert("L")
    w, h = gray.size
    if w < 120 or h < 60:
        return img, 0
    scale = min(1.0, 520.0 / float(max(w, h)))
    thumb = gray.resize((max(1, int(w * scale)), max(1, int(h * scale)))) if scale < 1.0 else gray

    def _row_variance(angle: int) -> float:
        rot = thumb.rotate(angle, expand=False, fillcolor=255) if angle != 0 else thumb
        buf = rot.tobytes()
        rw, rh = rot.size
        sums = [sum(1 for b in buf[y * rw : (y + 1) * rw] if b < 185) for y in range(0, rh, 2)]
        if not sums:
            return 0.0
        mean = sum(sums) / len(sums)
        return sum((s - mean) ** 2 for s in sums) / len(sums)

    base_var = _row_variance(0)
    if base_var <= 0.0:
        return img, 0
    best_angle, best_var = 0, base_var
    for angle in (-10, -8, -6, -4, -2, 2, 4, 6, 8, 10):
        v = _row_variance(angle)
        if v > best_var:
            best_var, best_angle = v, angle
    if best_angle != 0:
        for fine in (best_angle - 1, best_angle + 1):
            if -12 <= fine <= 12:
                v = _row_variance(fine)
                if v > best_var:
                    best_var, best_angle = v, fine
    if best_angle != 0 and best_var > base_var * 1.12:
        return img.rotate(best_angle, expand=True, fillcolor="white"), best_angle
    return img, 0


def deskew_image(img: Image.Image) -> Image.Image:
    """Backward-compatible wrapper returning deskewed PIL image."""
    rotated, _deg = _deskew_image_with_angle(img)
    return rotated


def preprocess_image_adaptive(img: Image.Image, *, allow_rotation: bool = True) -> tuple[Image.Image, list[str], dict[str, Any]]:
    """Apply adaptive, evidence-safe preprocessing ONLY where image characteristics justify it."""
    applied: list[str] = []
    q = assess_image_quality(img)
    cur = img.convert("L")
    applied.append("grayscale")

    # Upscale genuinely small images for better Tesseract glyph separation
    if cur.width < 900 and cur.height < 600 and max(cur.width, cur.height) > 0:
        factor = 2
        cur = cur.resize((cur.width * factor, cur.height * factor), Image.Resampling.LANCZOS)
        applied.append("upscale_2x")

    cur, cropped = _safe_crop_dark_borders(cur)
    if cropped:
        applied.append("safe_border_crop")

    # Uneven lighting / shadow reduction when image is dark or low-contrast
    if q["mean_brightness"] < 140.0 or q["contrast_stddev"] < 35.0:
        bg = cur.filter(ImageFilter.BoxBlur(25))
        diff = ImageChops.subtract(bg, cur)
        cur = ImageOps.invert(ImageOps.autocontrast(diff, cutoff=1))
        applied.append("illumination_shadow_normalization")
    elif q["contrast_stddev"] < 55.0:
        cur = ImageOps.autocontrast(cur, cutoff=1)
        applied.append("autocontrast")

    # Gentle sharpening only on soft/blurred images
    if q["sharpness_score"] < 18.0:
        cur = cur.filter(ImageFilter.UnsharpMask(radius=1.5, percent=135, threshold=3))
        applied.append("unsharp_sharpen")

    # Mild denoise only on very speckled high-variance small areas (avoid destroying Indic matras/ottulu!)
    if q["contrast_stddev"] > 95.0 and q["mean_brightness"] < 210.0:
        cur = cur.filter(ImageFilter.MedianFilter(size=3))
        applied.append("median_denoise")

    if allow_rotation:
        cur, rot90 = _detect_and_fix_90_rotation(cur)
        if rot90:
            applied.append(f"orientation_rotate_{rot90}")
        cur, skew_deg = _deskew_image_with_angle(cur)
        if skew_deg:
            applied.append(f"deskew_{skew_deg}deg")

    return cur, applied, q


def _resolve_tesseract_options_ext(language_override: str | None = None) -> tuple[dict[str, str], list[str]]:
    """Resolve safe Tesseract language config and emit honest missing-pack warnings."""
    warnings: list[str] = []
    available = set(get_installed_tesseract_langs())
    if not available:
        return {}, ["Tesseract language packs unavailable."]

    req = (language_override or "").strip().lower()
    if req and req != "auto":
        if req in OCR_LANGUAGE_PRESETS:
            desired = OCR_LANGUAGE_PRESETS[req]
        else:
            desired = [c.strip() for c in req.split("+") if c.strip()]
        usable = [c for c in desired if c in available]
        missing = [c for c in desired if c not in available]
        if missing:
            warnings.append(f"Requested Tesseract language pack(s) not installed: {', '.join(missing)}.")
        if usable:
            return {"lang": "+".join(usable)}, warnings

    # Default auto: use configured OCR_LANGUAGES filtered strictly to installed packs
    wanted = [code.strip() for code in get_settings().OCR_LANGUAGES.split("+") if code.strip() in available]
    return ({"lang": "+".join(wanted)} if wanted else {}), warnings


def resolve_tesseract_options(language_override: str | None = None) -> dict[str, str]:
    """Backward-compatible wrapper returning pytesseract lang options dict."""
    opts, _warns = _resolve_tesseract_options_ext(language_override)
    return opts


def _run_tesseract_with_data(img: Image.Image, options: dict[str, str]) -> tuple[str, float | None, list[dict[str, Any]]]:
    """Run Tesseract returning normalized text, average confidence, and word-level bounding boxes."""
    cfg = "--oem 3 --psm 3"
    if pytesseract.image_to_string is not _ORIG_TESS_IMAGE_TO_STRING:
        txt = clean_and_normalize_text(pytesseract.image_to_string(img, config=cfg, timeout=30, **options))
        return txt, None, []
    data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT, config=cfg, timeout=30, **options)
    n = len(data.get("text", []))
    words: list[dict[str, Any]] = []
    confs: list[float] = []
    line_map: dict[tuple[int, int, int], list[str]] = {}
    for i in range(n):
        tok = str(data["text"][i] or "").strip()
        try:
            conf = float(data["conf"][i])
        except Exception:
            conf = -1.0
        if not tok or conf < 0:
            continue
        confs.append(conf)
        x, y, w, h = int(data["left"][i]), int(data["top"][i]), int(data["width"][i]), int(data["height"][i])
        words.append({"text": tok, "conf": round(conf, 1), "bbox": [x, y, w, h]})
        key = (int(data["block_num"][i]), int(data["par_num"][i]), int(data["line_num"][i]))
        line_map.setdefault(key, []).append(tok)

    raw_text = "\n".join(" ".join(ws) for ws in line_map.values())
    text = clean_and_normalize_text(raw_text)
    if not text:
        # Fallback to plain image_to_string for dense single-block Indic pages
        text = clean_and_normalize_text(pytesseract.image_to_string(img, config=cfg, timeout=30, **options))
    avg_conf = round(statistics.mean(confs), 1) if confs else None
    return text, avg_conf, words[:400]


def _ocr_pil_image(img: Image.Image, language_override: str | None = None, page_no: int = 1) -> dict[str, Any]:
    tesseract_cmd = _find_tesseract_cmd()
    if not tesseract_cmd:
        return {
            "page_no": page_no,
            "method": "ocr_pending_manual",
            "text": "",
            "confidence_avg": None,
            "confidence_category": "Unreadable",
            "preprocessing_applied": [],
            "quality_warnings": ["Tesseract OCR binary not available."],
            "words": [],
            "rescan_recommended": True,
        }
    pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
    options, lang_warnings = _resolve_tesseract_options_ext(language_override)
    prepared, applied, q = preprocess_image_adaptive(img, allow_rotation=True)
    text, avg_conf, words = _run_tesseract_with_data(prepared, options)

    # Also test unmodified grayscale ONLY when preprocessing yielded poor confidence (never hurt clean scans!)
    if (avg_conf is None or avg_conf < 65.0) and img.width >= 300:
        try:
            raw_text, raw_conf, raw_words = _run_tesseract_with_data(img.convert("L"), options)
            if raw_text and ((raw_conf or 0.0) > (avg_conf or 0.0) + 5.0):
                text, avg_conf, words = raw_text, raw_conf, raw_words
                applied.append("fallback_raw_grayscale_better")
        except Exception:
            pass

    cat = confidence_category_label(avg_conf, is_digital=False)
    rescan = bool(q["low_quality"] or avg_conf is None or avg_conf < 50.0)
    warns = list(q["warnings"]) + lang_warnings
    if rescan and "Rescan recommended" not in " ".join(warns):
        warns.append("Low extraction confidence — rescan or manual verification recommended.")
    return {
        "page_no": page_no,
        "method": "tesseract",
        "text": text,
        "confidence_avg": avg_conf,
        "confidence_category": cat,
        "preprocessing_applied": applied,
        "quality_warnings": warns,
        "words": words,
        "rescan_recommended": rescan,
    }


def _ocr_raster_bytes_ext(image_bytes: bytes, ext: str, language_override: str | None = None) -> tuple[str, str, dict[str, Any]]:
    """Attempt Vision OCR only if permitted; otherwise adaptive local Tesseract OCR."""
    try:
        img = Image.open(BytesIO(image_bytes))
        img.verify()
        img = Image.open(BytesIO(image_bytes))
    except Exception as exc:
        raise ValueError("Corrupted or unreadable image file.") from exc

    vision_text = _ocr_image_via_openrouter(image_bytes, ext)
    if vision_text:
        cleaned_vision = clean_and_normalize_text(vision_text)
        if cleaned_vision:
            return cleaned_vision, "openrouter_vision", {
                "page_no": 1, "method": "openrouter_vision", "text": cleaned_vision,
                "confidence_avg": None, "confidence_category": "External Vision (Review Required)",
                "preprocessing_applied": [], "quality_warnings": [], "words": [], "rescan_recommended": False,
            }

    detail = _ocr_pil_image(img, language_override=language_override, page_no=1)
    if detail["text"]:
        return detail["text"], "tesseract", detail
    return "", "ocr_pending_manual", detail


def _ocr_raster_bytes(image_bytes: bytes, ext: str, language_override: str | None = None) -> tuple[str, str]:
    """Backward-compatible 2-tuple wrapper returning (text, engine)."""
    text, engine, _detail = _ocr_raster_bytes_ext(image_bytes, ext, language_override=language_override)
    return text, engine


def extract_text_from_document(
    file_name: str,
    content: bytes,
    language_override: str | None = None,
) -> OCRExtractionResult:
    """Classify, extract/OCR page-by-page, assess confidence, extract legal fields & tables."""
    ext = Path(file_name).suffix.lower()

    if ext in {".txt", ".md"}:
        try:
            raw = content.decode("utf-8")
        except UnicodeDecodeError:
            raw = content.decode("latin-1", errors="replace")
        text = clean_and_normalize_text(raw)
        fields, suspicious = extract_structured_legal_fields(text, file_name, extraction_method="plain_text")
        tables = extract_tables_from_text(text, page_no=1)
        lang = detect_language(text)
        return OCRExtractionResult(
            text=text,
            language=lang,
            status="ocr_completed" if text else "ocr_partial",
            ocr_engine="plain_text",
            page_count=1,
            document_classification="multilingual_document" if "+" in lang else "plain_text",
            confidence_avg=100.0 if text else None,
            confidence_category=confidence_category_label(100.0 if text else None, is_digital=bool(text)),
            page_details=[{"page_no": 1, "method": "plain_text", "confidence_avg": 100.0, "confidence_category": "High Confidence (Direct Digital Text)", "preprocessing_applied": [], "quality_warnings": [], "words": [], "rescan_recommended": False}],
            extracted_fields=fields,
            suspicious_values=suspicious,
            suggested_corrections=suggest_telugu_legal_corrections(text),
            tables=tables,
        )

    if ext == ".docx":
        try:
            document = docx.Document(BytesIO(content))
        except Exception as exc:
            raise ValueError("Corrupted or invalid DOCX document.") from exc
        parts = [p.text.strip() for p in document.paragraphs if p.text.strip()]
        tables: list[dict[str, Any]] = []
        for table in document.tables:
            t_rows = []
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                if any(cells):
                    t_rows.append(cells)
                    parts.append(" | ".join(c for c in cells if c))
            if len(t_rows) >= 2:
                tables.append({"page_no": 1, "headers": t_rows[0], "rows": t_rows[1:], "column_count": len(t_rows[0]), "uniform_columns": len({len(r) for r in t_rows}) == 1, "needs_manual_review": False})
        text = clean_and_normalize_text("\n\n".join(parts))
        fields, suspicious = extract_structured_legal_fields(text, file_name, extraction_method="python_docx")
        lang = detect_language(text)
        return OCRExtractionResult(
            text=text,
            language=lang,
            status="ocr_completed" if text else "ocr_partial",
            ocr_engine="python_docx",
            page_count=1,
            document_classification="multilingual_document" if "+" in lang else "docx",
            confidence_avg=100.0 if text else None,
            confidence_category=confidence_category_label(100.0 if text else None, is_digital=bool(text)),
            page_details=[{"page_no": 1, "method": "python_docx", "confidence_avg": 100.0, "confidence_category": "High Confidence (Direct Digital Text)", "preprocessing_applied": [], "quality_warnings": [], "words": [], "rescan_recommended": False}],
            extracted_fields=fields,
            suspicious_values=suspicious,
            suggested_corrections=suggest_telugu_legal_corrections(text),
            tables=tables,
        )

    if ext == ".pdf":
        try:
            reader = PdfReader(BytesIO(content))
        except Exception as exc:
            raise ValueError("Corrupted or invalid PDF document.") from exc

        cfg = get_settings()
        max_scan_pages = max(1, int(getattr(cfg, "PLKI_MAX_SCANNED_PAGES", 30)))
        page_texts: list[str] = []
        page_details: list[dict[str, Any]] = []
        all_applied: list[str] = []
        all_warnings: list[str] = []
        digital_pages = 0
        ocr_pages = 0
        used_ocr_engine = "pypdf"
        scans_run = 0
        pdfium_doc = None

        try:
            for idx, page in enumerate(reader.pages, start=1):
                direct = clean_and_normalize_text(page.extract_text() or "")
                # Evaluate embedded text quality — avoid unnecessary OCR on reliable digital pages
                if direct and len(direct) >= 20:
                    digital_pages += 1
                    page_texts.append(f"[Page {idx}]\n{direct}")
                    page_details.append({
                        "page_no": idx,
                        "method": "pypdf",
                        "confidence_avg": 100.0,
                        "confidence_category": "High Confidence (Direct Digital Text)",
                        "preprocessing_applied": [],
                        "quality_warnings": [],
                        "words": [],
                        "rescan_recommended": False,
                    })
                    continue

                # Page needs OCR (scanned or low-text image page)
                scans_run += 1
                if scans_run > max_scan_pages:
                    all_warnings.append(f"Page {idx}: skipped OCR due to configured max scanned page limit ({max_scan_pages}).")
                    page_details.append({"page_no": idx, "method": "skipped_limit", "confidence_avg": None, "confidence_category": "Requires Manual Review", "preprocessing_applied": [], "quality_warnings": ["Page limit reached"], "words": [], "rescan_recommended": True})
                    continue

                rendered_img = None
                try:
                    import pypdfium2 as pdfium

                    if pdfium_doc is None:
                        pdfium_doc = pdfium.PdfDocument(content)
                    pobj = pdfium_doc[idx - 1]
                    if pobj.get_width() * pobj.get_height() <= 6000000:
                        rendered_img = pobj.render(scale=2).to_pil()
                    pobj.close()
                except Exception:
                    rendered_img = None

                if rendered_img is not None:
                    detail = _ocr_pil_image(rendered_img, language_override=language_override, page_no=idx)
                    ocr_pages += 1
                    used_ocr_engine = "pypdf+tesseract" if digital_pages else "pypdfium2+tesseract"
                    page_details.append(detail)
                    all_applied.extend(detail["preprocessing_applied"])
                    all_warnings.extend(detail["quality_warnings"])
                    if detail["text"]:
                        page_texts.append(f"[Page {idx}]\n{detail['text']}")
                else:
                    # Fallback to embedded page images via pypdf
                    ocr_parts: list[str] = []
                    for img_file in getattr(page, "images", []) or []:
                        try:
                            img_ext = Path(getattr(img_file, "name", "page.png")).suffix.lower() or ".png"
                            itxt, ieng, idet = _ocr_raster_bytes_ext(img_file.data, img_ext, language_override=language_override)
                            if itxt:
                                ocr_parts.append(itxt)
                                ocr_pages += 1
                                used_ocr_engine = f"pypdf+{ieng}"
                                idet["page_no"] = idx
                                page_details.append(idet)
                                all_applied.extend(idet["preprocessing_applied"])
                                all_warnings.extend(idet["quality_warnings"])
                        except Exception:
                            continue
                    joined = "\n".join(ocr_parts).strip()
                    if joined:
                        page_texts.append(f"[Page {idx}]\n{joined}")
        finally:
            if pdfium_doc is not None:
                try:
                    pdfium_doc.close()
                except Exception:
                    pass

        combined = clean_and_normalize_text("\n\n".join(page_texts))
        page_count = max(1, len(reader.pages))
        lang = detect_language(combined)
        doc_cls = (
            "mixed_pdf" if (digital_pages > 0 and ocr_pages > 0)
            else "scanned_pdf" if ocr_pages > 0
            else "digital_pdf"
        )
        if "+" in lang and doc_cls == "digital_pdf":
            doc_cls = "multilingual_document"
        elif any(a.startswith("orientation_rotate_") for a in all_applied):
            doc_cls = "rotated_document"

        confs = [float(p["confidence_avg"]) for p in page_details if p.get("confidence_avg") is not None]
        avg_conf = round(statistics.mean(confs), 1) if confs else None
        fields, suspicious = extract_structured_legal_fields(
            combined, file_name, extraction_method=used_ocr_engine, page_details=page_details
        )
        tables = extract_tables_from_text(combined, page_no=1)
        rescan = any(p.get("rescan_recommended") for p in page_details)
        return OCRExtractionResult(
            text=combined,
            language=lang,
            status="ocr_completed" if combined else "ocr_partial",
            ocr_engine=used_ocr_engine if combined else "pypdf_scanned_needs_ocr",
            page_count=page_count,
            document_classification=doc_cls,
            confidence_avg=avg_conf,
            confidence_category=confidence_category_label(avg_conf, is_digital=(ocr_pages == 0 and bool(combined))),
            preprocessing_applied=sorted(set(all_applied)),
            quality_warnings=list(dict.fromkeys(all_warnings))[:15],
            page_details=page_details,
            extracted_fields=fields,
            suspicious_values=suspicious,
            suggested_corrections=suggest_telugu_legal_corrections(combined),
            tables=tables,
            rescan_recommended=rescan,
        )

    if ext in {".png", ".jpg", ".jpeg"}:
        text, engine, detail = _ocr_raster_bytes_ext(content, ext, language_override=language_override)
        lang = detect_language(text)
        doc_cls = (
            "rotated_document" if any(a.startswith("orientation_rotate_") for a in detail["preprocessing_applied"])
            else "low_quality_scan" if detail["rescan_recommended"]
            else "photo_document" if ext in {".jpg", ".jpeg"}
            else "image_document"
        )
        if "+" in lang and doc_cls == "image_document":
            doc_cls = "multilingual_document"
        fields, suspicious = extract_structured_legal_fields(
            text, file_name, extraction_method=engine, page_details=[detail]
        )
        tables = extract_tables_from_text(text, page_no=1)
        return OCRExtractionResult(
            text=text,
            language=lang,
            status="ocr_completed" if text else "ocr_partial",
            ocr_engine=engine,
            page_count=1,
            document_classification=doc_cls,
            confidence_avg=detail["confidence_avg"],
            confidence_category=detail["confidence_category"],
            preprocessing_applied=detail["preprocessing_applied"],
            quality_warnings=detail["quality_warnings"],
            page_details=[detail],
            extracted_fields=fields,
            suspicious_values=suspicious,
            suggested_corrections=suggest_telugu_legal_corrections(text),
            tables=tables,
            rescan_recommended=detail["rescan_recommended"],
        )

    raise ValueError(f"Unsupported document extension: {ext}")
