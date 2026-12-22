"""Source transparency & citation validation engine for AI answers and generated petitions."""

from datetime import date
import re
from typing import Any

_CITATION_RE = re.compile(
    r"(?:\(\d{4}\)\s*\d+\s*SCC\s*\d+|AIR\s+\d{4}\s+[A-Z]+\s+\d+|\b\d{4}\s+SCC\s+OnLine\s+[A-Z]+\s+\d+|\[S\d+\]|\[PLKI\s*#?\d+[^\]]*\])",
    re.I,
)


def validate_draft_citations(
    draft_text: str,
    retrieved_sources: list[dict[str, Any]],
) -> dict[str, Any]:
    """Verify every citation/source marker in generated text traces to an authorized retrieved source."""
    text = draft_text or ""
    found_markers = list(dict.fromkeys(_CITATION_RE.findall(text)))

    source_blob = " ".join(
        f"{s.get('label', '')} {s.get('title', '')} {s.get('citation', '')} {s.get('statute', '')} {s.get('passage', '')} ref#{s.get('ref', '')}"
        for s in retrieved_sources
    ).lower()

    verified_refs: list[dict[str, Any]] = []
    unverified_markers: list[str] = []
    outdated_warnings: list[str] = []
    today_iso = date.today().isoformat()

    for marker in found_markers:
        ml = marker.lower().strip()
        if ml.startswith("[s"):
            target = next((s for s in retrieved_sources if str(s.get("label", "")).lower() == ml.strip("[]")), None)
            if target:
                verified_refs.append({
                    "citation": marker,
                    "source_title": target.get("title", ""),
                    "origin": target.get("origin", ""),
                    "page": target.get("page"),
                    "para": target.get("para"),
                    "status": target.get("verification", "Lawyer review required"),
                })
                if target.get("standing") in {"Repealed", "Amended", "Historical"}:
                    outdated_warnings.append(f"{target.get('title')}: marked {target.get('standing')} — verify current applicability.")
                elif target.get("effective") and str(target.get("effective")) > today_iso:
                    outdated_warnings.append(f"{target.get('title')}: future effective date ({target.get('effective')}).")
            else:
                unverified_markers.append(marker)
        elif ml in source_blob:
            verified_refs.append({"citation": marker, "status": "Matched retrieved source (advocate review required)"})
        else:
            unverified_markers.append(marker)

    # Check approved sources actually referenced in text
    used_sources = []
    for s in retrieved_sources:
        title = str(s.get("title") or "").strip()
        cit = str(s.get("citation") or "").strip()
        lbl = str(s.get("label") or "").strip()
        if (lbl and f"[{lbl}]" in text) or (title and title.lower() in text.lower()) or (cit and cit.lower() in text.lower()):
            used_sources.append({
                "label": lbl,
                "title": title,
                "origin": s.get("origin", ""),
                "page": s.get("page"),
                "para": s.get("para"),
                "verification": s.get("verification", "Lawyer review required"),
            })

    return {
        "total_markers_found": len(found_markers),
        "verified_citations": verified_refs,
        "unverified_citations": unverified_markers,
        "outdated_warnings": list(dict.fromkeys(outdated_warnings)),
        "sources_referenced_in_text": used_sources,
        "hallucination_risk": "high" if unverified_markers else "low",
        "note": "Citation checks verify traceability against retrieved authorized sources only; counsel must verify primary reports.",
    }
