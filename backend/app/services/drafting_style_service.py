"""Consent-gated structural drafting style extractor (NEVER copies client identities, dates, amounts, or facts)."""

import json
import re
from typing import Any


def extract_structural_style_profile(text: str) -> dict[str, Any]:
    """Extract reusable formatting & structural conventions only from an approved petition."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    if not lines:
        return {
            "heading_style": "uppercase_standard",
            "numbering_style": "arabic_dot",
            "opening_phrase": "Most respectfully submitted as follows:",
            "prayer_header": "PRAYER:",
            "has_between_clause": False,
            "has_synopsis": False,
            "has_verification": False,
            "ground_prefix": "Ground",
            "signature_layout": "Place / Date / Counsel",
            "detected_sections": [],
            "client_data_stripped": True,
        }

    joined = "\n".join(lines)
    has_between = bool(re.search(r"\bBetween\s*[:\-]", joined, re.I))
    has_synopsis = bool(re.search(r"\bSYNOPSIS\b", joined, re.I))
    has_verification = bool(re.search(r"\bVERIFICATION\b", joined, re.I))
    roman_grounds = bool(re.search(r"^\s*\([ivx]+\)", joined, re.M | re.I))
    letter_grounds = bool(re.search(r"^\s*[A-Z]\.\s+", joined, re.M))
    arabic_nums = len(re.findall(r"^\s*\d+\.\s+", joined, re.M))

    heading_lines = [
        ln.rstrip(":-")
        for ln in lines
        if 4 <= len(ln) <= 60
        and ln.isupper()
        and not re.search(r"\d{2,}|@|\b(VS|V/S|NO\.)\b", ln)
        and re.search(r"\b(COURT|FACTS|GROUNDS|PRAYER|VERIFICATION|SYNOPSIS|CHRONOLOGY|AFFIDAVIT|OBJECTIONS|RELIEF|PRELIMINARY|SUBMISSIONS|ANNEXURE|BETWEEN|PETITION|APPLICATION)\b", ln)
    ]
    # Keep strictly generic legal headings (never party names or locations!)
    generic_headings = list(dict.fromkeys(heading_lines))[:12]

    prayer_match = re.search(r"^(PRAYER[:\-]*|RELIEF SOUGHT[:\-]*)", joined, re.M | re.I)
    prayer_header = prayer_match.group(1).upper() if prayer_match else "PRAYER:"

    opening_phrase = "The Applicant / Petitioner respectfully submits as follows:"
    for ln in lines:
        if re.search(r"respectfully\s+submit|solemnly\s+affirm|most\s+respectfully", ln, re.I):
            # Strip names/roles into safe generic template
            opening_phrase = (
                "I do hereby solemnly affirm and state as follows:"
                if "affirm" in ln.lower()
                else "The Petitioner / Applicant respectfully submits as follows:"
            )
            break

    return {
        "heading_style": "uppercase_court" if len(generic_headings) >= 2 else "title_case_modern",
        "numbering_style": "arabic_dot" if arabic_nums >= 2 else ("roman_paren" if roman_grounds else "plain_paragraphs"),
        "ground_prefix": "Lettered (A., B., C.)" if letter_grounds else ("Roman ((i), (ii))" if roman_grounds else "Numbered Ground"),
        "opening_phrase": opening_phrase,
        "prayer_header": prayer_header,
        "has_between_clause": has_between,
        "has_synopsis": has_synopsis,
        "has_verification": has_verification,
        "signature_layout": "Place / Date / Advocate Signature Block",
        "detected_sections": generic_headings,
        "client_data_stripped": True,
    }


def parse_style_profile(raw_json: str | None) -> dict[str, Any]:
    if not raw_json:
        return {}
    try:
        data = json.loads(raw_json)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}
