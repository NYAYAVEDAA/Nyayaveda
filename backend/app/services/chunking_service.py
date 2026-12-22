"""Legal-document-aware hierarchical chunking preserving pages, headings, and clauses."""

from dataclasses import dataclass
import re

_PAGE_RE = re.compile(r"(\[Page \d+\])")
_HEADING_RE = re.compile(
    r"^(?:"
    r"#{1,4}\s+.+"
    r"|(?:ARTICLE|SECTION|CLAUSE|ORDER|RULE|CHAPTER|SCHEDULE|ANNEXURE|EXHIBIT)\s+[A-Z0-9IVX.-]+.*"
    r"|(?:PRAYER|FACTS|GROUNDS|ISSUES|BACKGROUND|RELIEF\s+SOUGHT|ARGUMENTS|CONCLUSION)\s*:?$"
    r"|\d{1,2}(?:\.\d{1,2})*\s+[A-Z][A-Za-z0-9 ,()/&-]{2,90}"
    r"|[A-Z][A-Z0-9 ,()/&-]{4,80}:?"
    r")$"
)


@dataclass(frozen=True)
class LegalChunk:
    page_no: int
    section_heading: str | None
    chunk_index: int
    text: str
    token_count: int


def _is_heading(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) > 120:
        return False
    if stripped.endswith(".") and not re.match(r"^(?:SECTION|ARTICLE|CLAUSE|ORDER|\d+\.)", stripped, re.IGNORECASE):
        return False
    if re.match(r"^(?:వాస్తవాలు|కారణాలు|నేపథ్యం|तथ्य|आधार|प्रार्थना|உண்மைகள்|காரணங்கள்)\s*:?$", stripped):
        return True
    return bool(_HEADING_RE.match(stripped))


def _split_long_paragraph(para: str, chunk_size: int, overlap: int) -> list[str]:
    """Split an oversized legal paragraph cleanly along sentence/clause boundaries."""
    if len(para) <= chunk_size:
        return [para]

    # Prefer sentence boundaries, then semicolons/newlines
    units = re.split(r"(?<=[.!?;])\s+|\n+", para)
    pieces: list[str] = []
    current = ""

    for unit in units:
        u = unit.strip()
        if not u:
            continue
        if len(u) > chunk_size:
            if current:
                pieces.append(current.strip())
                current = ""
            # Fallback word-boundary split for giant run-on blocks
            start = 0
            while start < len(u):
                end = min(len(u), start + chunk_size)
                if end < len(u):
                    space_idx = u.rfind(" ", start + max(1, chunk_size // 2), end)
                    if space_idx > start:
                        end = space_idx
                slice_txt = u[start:end].strip()
                if slice_txt:
                    pieces.append(slice_txt)
                if end >= len(u):
                    break
                start = max(start + 1, end - overlap)
            continue

        candidate = f"{current} {u}".strip() if current else u
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                pieces.append(current.strip())
                # Keep trailing sentence overlap up to `overlap` chars
                tail = current[-overlap:].strip() if overlap > 0 else ""
                if tail and " " in tail:
                    tail = tail[tail.find(" ") + 1 :].strip()
                current = f"{tail} {u}".strip() if (tail and len(tail) + len(u) + 1 <= chunk_size) else u
            else:
                current = u

    if current.strip():
        pieces.append(current.strip())
    return pieces


def chunk_legal_document(
    text: str,
    *,
    chunk_size: int = 750,
    overlap: int = 120,
) -> list[LegalChunk]:
    """Split extracted legal text into structured, traceable chunks with page & heading metadata."""
    clean = (text or "").strip()
    if not clean:
        return []

    chunk_size = max(200, chunk_size)
    overlap = max(0, min(overlap, chunk_size // 2))

    page_blocks = _PAGE_RE.split(clean)
    chunks: list[LegalChunk] = []
    current_page = 1
    current_heading: str | None = None
    chunk_idx = 0
    seen_texts: set[tuple[int, str | None, str]] = set()

    for block in page_blocks:
        page_match = re.match(r"\[Page (\d+)\]", block.strip())
        if page_match:
            current_page = int(page_match.group(1))
            continue

        segment = block.strip()
        if not segment:
            continue

        # Partition segment into sections/paragraphs while tracking headings
        # PDF extractors frequently omit blank lines around headings.
        blocks_with_headings: list[tuple[str | None, str]] = []
        buf: list[str] = []
        pending_heading = False
        for line in segment.splitlines():
            if _is_heading(line):
                if buf:
                    blocks_with_headings.append((current_heading, "\n".join(buf).strip()))
                    buf.clear()
                elif pending_heading and current_heading:
                    blocks_with_headings.append((current_heading, current_heading))
                current_heading = line.strip().lstrip("#").strip()[:255]
                pending_heading = True
            elif line.strip():
                buf.append(line.strip())
                pending_heading = False
            elif buf and buf[-1]:
                buf.append("")
        if buf:
            blocks_with_headings.append((current_heading, "\n".join(buf).strip()))
        elif pending_heading and current_heading:
            blocks_with_headings.append((current_heading, current_heading))

        if not blocks_with_headings:
            blocks_with_headings.append((current_heading, segment))

        for heading, section_body in blocks_with_headings:
            sub_paras = [p.strip() for p in re.split(r"\n{2,}", section_body) if p.strip()]
            acc = ""
            for sp in sub_paras:
                for piece in _split_long_paragraph(sp, chunk_size, overlap):
                    candidate = f"{acc}\n\n{piece}".strip() if acc else piece
                    if len(candidate) <= chunk_size:
                        acc = candidate
                    else:
                        if acc:
                            final_text = f"{heading}: {acc}" if (heading and not acc.startswith(heading)) else acc
                            norm = re.sub(r"\s+", " ", final_text.lower()).strip()
                            if (current_page, heading, norm) not in seen_texts:
                                seen_texts.add((current_page, heading, norm))
                                chunks.append(
                                    LegalChunk(
                                        page_no=current_page,
                                        section_heading=heading,
                                        chunk_index=chunk_idx,
                                        text=final_text,
                                        token_count=len(re.findall(r"\S+", final_text)),
                                    )
                                )
                                chunk_idx += 1
                            tail = acc[-overlap:].strip() if overlap > 0 else ""
                            if tail and " " in tail:
                                tail = tail[tail.find(" ") + 1 :].strip()
                            acc = f"{tail}\n{piece}".strip() if (tail and len(tail) + len(piece) + 1 <= chunk_size) else piece
                        else:
                            acc = piece
            if acc.strip():
                final_text = f"{heading}: {acc}" if (heading and not acc.startswith(heading)) else acc
                norm = re.sub(r"\s+", " ", final_text.lower()).strip()
                if (current_page, heading, norm) not in seen_texts:
                    seen_texts.add((current_page, heading, norm))
                    chunks.append(
                        LegalChunk(
                            page_no=current_page,
                            section_heading=heading,
                            chunk_index=chunk_idx,
                            text=final_text,
                            token_count=len(re.findall(r"\S+", final_text)),
                        )
                    )
                    chunk_idx += 1

    return chunks
