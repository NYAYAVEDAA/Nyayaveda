"""Centralized 5-level PLKI Knowledge Orchestrator, 7-status Sufficiency Engine & Approved Case Context."""

from __future__ import annotations

from datetime import date, datetime, timezone
import json
import re
from types import SimpleNamespace
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.legal_research_agent import INDIAN_LEGAL_KNOWLEDGE, PUBLIC_TOPICS
from app.core.config import get_settings
from app.core.encryption import decrypt_text
from app.db.models import Case, User
from app.db.models.knowledge import Bookmark, CaseApproval, Edition, Reference, ResearchHistory, VerifiedAuthority
from app.services.embedding_service import get_retrieval_mode_label
from app.services.external_research_service import (
    detect_legal_domain,
    sanitize_external_query,
    search_external_sanitized,
)
from app.services.knowledge_access import unpack, visible
from app.services.knowledge_index import DIM, chunks, embed, expand_legal_query, signals
from app.services.rag_service import (
    _hybrid_rank_chunks,
    _resolve_authorized_sources,
    _tokenize_lexical,
)

_STOP = frozenset(
    "what can should remedies available please tell need legal about latest current under this that which are dispute".split()
)

PRIORITY_LABELS = {
    1: "Private library",
    2: "Previous case",
    3: "Shared chamber",
    4: "Verified legal knowledge",
    5: "Web",
}

SUFFICIENCY_STATUSES = (
    "sufficient",
    "partially_sufficient",
    "insufficient",
    "potentially_outdated",
    "conflicting_references",
    "additional_facts_required",
    "professional_verification_required",
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iter_verified_authorities(db: Session, query_terms: set[str], domain: str) -> list[tuple[int, dict[str, Any], list[dict[str, Any]]]]:
    """Priority 4: Platform-verified DB authorities + read-only curated Indian legal baseline."""
    if not get_settings().ENABLE_VERIFIED_KNOWLEDGE:
        return []
    out: list[tuple[int, dict[str, Any], list[dict[str, Any]]]] = []

    rows = list(
        db.scalars(
            select(VerifiedAuthority).where(VerifiedAuthority.status.in_(["verified", "superseded", "repealed"]))
        ).all()
    )
    for row in rows:
        passage = row.passage.strip()
        if not passage:
            continue
        blob = f"{row.title} {row.citation} {row.statute} {row.section} {row.domain} {passage}".lower()
        if query_terms and not any(t in blob for t in query_terms) and row.domain.lower() != domain.lower():
            continue
        standing = (
            "Repealed"
            if row.status == "repealed"
            else "Historical"
            if row.status == "superseded"
            else "Platform-verified"
        )
        meta = dict(
            title=row.title,
            category=row.category,
            court=row.court,
            statute=row.statute,
            section=row.section,
            citation=row.citation,
            jurisdiction=row.jurisdiction,
            standing=standing,
            effective=row.effective_date.isoformat() if row.effective_date else None,
            official_url=row.official_url,
            origin=PRIORITY_LABELS[4],
            authority_id=row.authority_id,
            source_trust="platform_verified" if row.status == "verified" else "outdated_or_superseded",
            superseded_by=row.superseded_by,
            **signals(f"{row.title} {row.citation} {row.section} {passage}"),
        )
        parts = [
            dict(
                page_no=1,
                para_no=1,
                section_heading=row.section or row.category,
                chunk_text_plain=passage,
                embedding_vector=json.dumps(embed(f"{row.title} {row.statute} {row.section} {passage}", DIM)),
            )
        ]
        out.append((4, meta, parts))

    # Curated read-only baseline from INDIAN_LEGAL_KNOWLEDGE (match actual query terms, never coarse domain label)
    q_blob = " ".join(query_terms)
    for entry in INDIAN_LEGAL_KNOWLEDGE:
        if not q_blob or not re.search(entry["pattern"], q_blob, re.I):
            continue
        for law in entry.get("laws", []):
            text = f"{law.statute} — {law.section}: {law.relevance}"
            meta = dict(
                title=f"{law.statute} ({law.section})",
                category="Act",
                statute=law.statute,
                section=law.section,
                court="",
                standing="Platform-verified baseline",
                origin=PRIORITY_LABELS[4],
                source_trust="platform_verified_baseline",
                **signals(text),
            )
            out.append(
                (
                    4,
                    meta,
                    [
                        dict(
                            page_no=1,
                            para_no=1,
                            section_heading=law.section,
                            chunk_text_plain=text,
                            embedding_vector=json.dumps(embed(text, DIM)),
                        )
                    ],
                )
            )
        for prec in entry.get("precedents", []):
            text = f"{prec.case_title} [{prec.citation}] ({prec.court}): {prec.legal_principle} {prec.applicability}"
            meta = dict(
                title=f"{prec.case_title} [{prec.citation}]",
                category="Judgment",
                citation=prec.citation,
                court=prec.court,
                standing="Platform-verified baseline",
                origin=PRIORITY_LABELS[4],
                source_trust="platform_verified_baseline",
                **signals(text),
            )
            out.append(
                (
                    4,
                    meta,
                    [
                        dict(
                            page_no=1,
                            para_no=1,
                            section_heading=prec.case_title,
                            chunk_text_plain=text,
                            embedding_vector=json.dumps(embed(text, DIM)),
                        )
                    ],
                )
            )
    return out


def _collect_sources(
    db: Session,
    user: User,
    *,
    category: str = "",
    meta_filter: str = "",
    include_personal: bool = True,
    include_cases: bool = True,
    include_shared: bool = True,
    include_verified: bool = True,
    case_id: int | None = None,
    query_terms: set[str] | None = None,
    domain: str = "General Indian Law",
):
    for ref in visible(db, user):
        is_owner = ref.owner == user.user_id
        if not is_owner and not include_shared:
            continue
        row = db.execute(
            select(Edition.description, Edition.chunks).filter_by(ref=ref.id, number=ref.revision)
        ).first()
        if not row:
            continue
        meta_raw, idx_raw = row
        m = unpack(meta_raw)
        if category and m.get("category") != category:
            continue
        if meta_filter and meta_filter.lower() not in " ".join(map(str, m.values())).lower():
            continue
        is_prev_case = m.get("category") == "Previous case"
        if is_owner and is_prev_case and not include_cases:
            continue
        if is_owner and not is_prev_case and not include_personal:
            continue
        priority = 3 if not is_owner else (2 if is_prev_case else 1)
        m_out = dict(
            **m,
            ref=ref.id,
            revision=ref.revision,
            origin=PRIORITY_LABELS[priority],
            source_trust=(
                "shared_chamber"
                if priority == 3
                else "lawyer_reviewed"
                if m.get("standing") == "Reviewed"
                else "personal_reference"
            ),
        )
        yield priority, m_out, unpack(idx_raw)

    if not category and not meta_filter and include_cases:
        docs, notes = _resolve_authorized_sources(
            db, user=user, scope="case" if case_id else "user", case_id=case_id
        )
        for item, case in docs + notes:
            is_doc = hasattr(item, "document_id")
            text = decrypt_text(item.extracted_text if is_doc else item.note_text) or ""
            if not text:
                continue
            yield (
                2,
                dict(
                    origin=f"Case {case.case_id}",
                    category="Case file" if is_doc else "Case note",
                    title=item.file_name if is_doc else item.title,
                    source_id=item.document_id if is_doc else item.note_id,
                    source_trust="authorized_case_record",
                    **signals(text),
                ),
                list(chunks([text], False)),
            )

    if not category and not meta_filter and include_verified:
        yield from _iter_verified_authorities(db, query_terms or set(), domain)


def _contextual_rerank_score(base_score: float, meta: dict[str, Any], query_terms: set[str]) -> float:
    """Lightweight contextual reranking: title/citation boost, authority boost, standing penalty."""
    score = float(base_score)
    title_l = str(meta.get("title") or "").lower()
    statute_l = str(meta.get("statute") or "").lower()
    title_hits = sum(1 for t in query_terms if t in title_l or t in statute_l)
    score += min(0.18, title_hits * 0.04)
    if meta.get("standing") in {"Platform-verified", "Platform-verified baseline", "Reviewed"}:
        score += 0.06
    elif meta.get("standing") in {"Repealed", "Historical"}:
        score -= 0.05
    return round(score, 4)


def retrieve_five_level_sources(
    db: Session,
    user: User,
    *,
    query: str,
    category: str = "",
    meta_filter: str = "",
    include_personal: bool = True,
    include_cases: bool = True,
    include_shared: bool = True,
    include_verified: bool = True,
    case_id: int | None = None,
    max_per_level: int = 6,
) -> tuple[list[dict[str, Any]], set[str], str, list[str]]:
    """Run expanded multi-query Hybrid RRF across Levels 1–4 before ranking or external fallback."""
    domain = detect_legal_domain(query)
    terms = set(_tokenize_lexical(query)) - _STOP
    expanded_queries = expand_legal_query(query)
    expanded_terms = set(terms)
    for eq in expanded_queries[1:]:
        expanded_terms.update(set(_tokenize_lexical(eq)) - _STOP)

    buckets: dict[int, list[Any]] = {1: [], 2: [], 3: [], 4: []}
    meta: dict[int, dict[str, Any]] = {}

    for idx, (rank, m, parts) in enumerate(
        _collect_sources(
            db,
            user,
            category=category,
            meta_filter=meta_filter,
            include_personal=include_personal,
            include_cases=include_cases,
            include_shared=include_shared,
            include_verified=include_verified,
            case_id=case_id,
            query_terms=terms,
            domain=domain,
        ),
        1,
    ):
        meta[idx] = m
        for p_idx, part in enumerate(parts, 1):
            if "chunk_text_plain" in part:
                # Virtual verified authority chunk (plaintext already in memory)
                from app.core.encryption import encrypt_text

                chunk_obj = SimpleNamespace(
                    page_no=part.get("page_no"),
                    para_no=part.get("para_no", p_idx),
                    section_heading=part.get("section_heading"),
                    chunk_text=encrypt_text(" " + part["chunk_text_plain"]),
                    embedding_vector=part["embedding_vector"],
                    document_id=idx,
                    note_id=None,
                    embedding_model="local",
                    embedding_dim=DIM,
                )
            else:
                part_copy = dict(part)
                part_copy.setdefault("para_no", p_idx)
                chunk_obj = SimpleNamespace(
                    **part_copy,
                    document_id=idx,
                    note_id=None,
                    embedding_model="local",
                    embedding_dim=DIM,
                )
            buckets[rank].append(chunk_obj)

    # Multi-query RRF fusion across original + expanded legal queries
    hits: list[dict[str, Any]] = []
    q_vecs = [(eq, embed(eq, DIM)) for eq in (expanded_queries or [query])]

    for level in (1, 2, 3, 4):
        rows = buckets[level]
        if not rows:
            continue
        rrf_scores: dict[int, float] = {}
        best_hit_for_doc: dict[int, dict[str, Any]] = {}
        for q_idx, (eq, qv) in enumerate(q_vecs):
            weight = 1.0 if q_idx == 0 else 0.55
            ranked, _ = _hybrid_rank_chunks(
                query=eq,
                q_vec=qv,
                candidate_chunks=rows,
                authorized_doc_ids=set(meta),
                authorized_note_ids=set(),
                active_model="local",
                active_dim=DIM,
                top_k=len(rows),
                min_score=0.08,
            )
            seen_local: set[int] = set()
            for r_pos, hit in enumerate(ranked, 1):
                c = hit["chunk"]
                if c.document_id in seen_local:
                    continue
                common = expanded_terms.intersection(_tokenize_lexical(hit["plain"]))
                if not common and hit["vec_score"] < 0.43:
                    continue
                seen_local.add(c.document_id)
                rrf_scores[c.document_id] = rrf_scores.get(c.document_id, 0.0) + weight * (1.0 / (40 + r_pos))
                prev = best_hit_for_doc.get(c.document_id)
                if prev is None or hit["score"] > prev["score"]:
                    best_hit_for_doc[c.document_id] = hit

        ordered_ids = sorted(
            best_hit_for_doc.keys(),
            key=lambda did: _contextual_rerank_score(
                best_hit_for_doc[did]["score"] + rrf_scores.get(did, 0.0) * 10.0,
                meta[did],
                expanded_terms,
            ),
            reverse=True,
        )[:max_per_level]

        for did in ordered_ids:
            hit = best_hit_for_doc[did]
            c = hit["chunk"]
            m = meta[did]
            final_score = _contextual_rerank_score(hit["score"], m, expanded_terms)
            verification = (
                "Platform-verified baseline (advocate review recommended)"
                if m.get("source_trust") == "platform_verified_baseline"
                else "Platform-verified legal authority"
                if m.get("source_trust") == "platform_verified"
                else "Lawyer review required"
            )
            hits.append(
                dict(
                    **{**m, **signals(hit["plain"])},
                    priority_level=level,
                    page=c.page_no,
                    para=getattr(c, "para_no", None),
                    heading=c.section_heading,
                    passage=hit["plain"].strip(),
                    score=final_score,
                    verification=verification,
                )
            )
    return hits, terms, domain, expanded_queries


def evaluate_knowledge_sufficiency(
    *,
    query: str,
    hits: list[dict[str, Any]],
    terms: set[str],
    domain: str,
) -> dict[str, Any]:
    """Return one of 7 structured knowledge sufficiency statuses with transparent reasoning."""
    warnings: list[str] = []
    missing_items: list[str] = []
    conflicts: list[tuple[str, str]] = []
    outdated_titles: list[str] = []
    primary: list[dict[str, Any]] = []
    today_iso = date.today().isoformat()

    for h in hits:
        stale = h.get("standing") in ("Historical", "Repealed", "Amended") or bool(
            re.search(r"\b(repealed|superseded|overruled|amended|revoked)\b", h.get("passage", ""), re.I)
        )
        if stale:
            outdated_titles.append(h.get("title", "Reference"))
            warnings.append(f"{h.get('title', 'Reference')} — check amendment, repeal or later treatment")
        elif h.get("effective") and str(h["effective"]) > today_iso:
            outdated_titles.append(h.get("title", "Reference"))
            warnings.append(f"{h.get('title', 'Reference')} — future effective date")
        elif (
            h.get("category") in ("Act", "Judgment")
            and h.get("standing") in ("Reviewed", "Platform-verified", "Platform-verified baseline")
            and not h.get("blank_pages")
        ):
            primary.append(h)

    coverage = set().union(*[set(_tokenize_lexical(h.get("passage", ""))) for h in primary]) if primary else set()
    cov_ratio = (len(coverage & terms) / len(terms)) if terms else 0.0
    wants_current = bool(re.search(r"\b(latest|current|today|amend\w*|recent)\b", query, re.I))
    lacks_facts = bool(len(terms) <= 2 and "?" in query)

    # Detect conflicts across retrieved sources
    for i, h in enumerate(hits):
        for b in hits[i + 1 :]:
            left = set(_tokenize_lexical(h.get("passage", "")))
            right = set(_tokenize_lexical(b.get("passage", "")))
            citations = set(signals(h.get("passage", ""))["citations"]) & set(signals(b.get("passage", ""))["citations"])
            if citations or (len(left & right) >= 4 and len(left & right) / max(1, len(left | right)) >= 0.65):
                def _neg(x: dict[str, Any]) -> bool:
                    p = x.get("passage", "")
                    if citations:
                        p = " ".join(s for s in re.split(r"(?<=[.!?])\s+", p) if any(c in s for c in citations))
                    return bool(re.search(r"\b(not|never|denied|dismissed|repealed|prohibited|overruled)\b", p, re.I))

                if _neg(h) != _neg(b):
                    lbl_a = h.get("label") or h.get("title", "A")
                    lbl_b = b.get("label") or b.get("title", "B")
                    conflicts.append((lbl_a, lbl_b))
                    warnings.append(f"Possible conflict between {lbl_a} and {lbl_b} — compare original texts")

    if not primary or not terms or cov_ratio < 0.65:
        warnings.append("Insufficient coverage by locally reviewed Acts or judgments")
        missing_items.append("Reviewed statutory provision or authoritative judgment directly covering all legal terms")
    if wants_current:
        warnings.append("Current-law check requested")
        missing_items.append("Up-to-date official Gazette / India Code amendment confirmation")
    if lacks_facts:
        missing_items.append("Specific factual context (jurisdiction, dates, relief sought, and party roles)")

    # Determine canonical 7-status classification
    if not hits:
        status_code = "insufficient"
        reason = f"No authorized personal, case, chamber, or verified authorities matched this {domain} query."
        next_step = "Upload relevant bare acts/judgments or approve a sanitized external legal research query."
    elif conflicts:
        status_code = "conflicting_references"
        reason = f"Detected {len(conflicts)} potentially conflicting legal proposition(s) across retrieved sources."
        next_step = "Compare the original cited passages side-by-side and resolve authority hierarchy before drafting."
    elif outdated_titles:
        status_code = "potentially_outdated"
        reason = f"Retrieved source(s) include historical/amended/repealed indicators ({', '.join(list(dict.fromkeys(outdated_titles))[:3])})."
        next_step = "Verify current effective law (e.g., BNS/BNSS/BSA 2023 or latest amendments) before relying on them."
    elif lacks_facts and not primary:
        status_code = "additional_facts_required"
        reason = "Query is too brief to assess applicable jurisdiction, limitation, or remedies accurately."
        next_step = "Provide relevant dates, court forum, party roles, and specific relief sought."
    elif wants_current:
        status_code = "professional_verification_required"
        reason = "Current/latest legal status was requested; local repository cannot certify post-upload amendments."
        next_step = "Approve a sanitized external research check on official portals (India Code / Supreme Court)."
    elif primary and cov_ratio >= 0.65:
        status_code = "sufficient"
        reason = f"Found {len(primary)} reviewed/verified primary source(s) covering {int(cov_ratio * 100)}% of key query terms."
        next_step = "Confirm applicability to current case facts and approve selected references for drafting."
    else:
        status_code = "partially_sufficient"
        reason = f"Found {len(hits)} relevant excerpt(s), but primary reviewed coverage is {int(cov_ratio * 100)}%."
        next_step = "Review retrieved passages, mark verified authorities, or supplement missing statutes/judgments."

    return {
        "status": status_code,
        "domain": domain,
        "coverage_ratio": round(cov_ratio, 3),
        "primary_sources_count": len(primary),
        "reason": reason,
        "missing_items": list(dict.fromkeys(missing_items)),
        "next_step": next_step,
        "warnings": list(dict.fromkeys(warnings)),
        "conflicts_count": len(conflicts),
        "outdated_count": len(outdated_titles),
    }


def resolve_approved_case_context(
    db: Session,
    *,
    user: User,
    case: Case,
    query: str,
    use_personal_knowledge: bool = True,
    use_previous_cases: bool = True,
    use_shared_chamber: bool = True,
    use_verified_knowledge: bool = True,
    approved_ref_ids: list[int] | None = None,
) -> tuple[list[dict[str, Any]], str]:
    """Return ONLY explicitly case-approved, revision-pinned, live-authorized PLKI references.

    CRITICAL SECURITY INVARIANT:
    - Unapproved references are NEVER returned.
    - Other lawyers' private references are NEVER returned.
    - Revoked/archived/expired grants are NEVER returned.
    - Every returned snippet is wrapped in <untrusted_legal_source> tags for prompt-injection safety.
    """
    cfg = get_settings()
    if not cfg.ENABLE_PLKI or not cfg.ENABLE_KNOWLEDGE_DRAFTING:
        return [], ""

    approvals = list(
        db.scalars(
            select(CaseApproval).where(
                CaseApproval.case_id == case.case_id,
                CaseApproval.status == "approved",
                CaseApproval.approved_by == user.user_id,
            )
        ).all()
    )
    if approved_ref_ids is not None:
        allowed_filter = set(approved_ref_ids)
        approvals = [a for a in approvals if a.ref_id in allowed_filter]

    if not approvals:
        return [], ""

    # Re-verify live visibility (owner, active chamber grant, non-expired, unarchived, exact revision)
    currently_visible = {ref.id: ref for ref in visible(db, user, archived=False)}
    terms = set(_tokenize_lexical(query)) - _STOP
    q_vec = embed(query or case.title, DIM)

    selected_sources: list[dict[str, Any]] = []
    for appr in approvals:
        ref = currently_visible.get(appr.ref_id)
        if ref is None or ref.archived or ref.revision != appr.revision:
            continue
        is_owner = ref.owner == user.user_id
        if not is_owner and not use_shared_chamber:
            continue
        row = db.execute(
            select(Edition.description, Edition.chunks, Edition.pages).filter_by(
                ref=ref.id, number=ref.revision
            )
        ).first()
        if not row:
            continue
        meta = unpack(row[0])
        is_prev = meta.get("category") == "Previous case"
        if is_owner and is_prev and not use_previous_cases:
            continue
        if is_owner and not is_prev and not use_personal_knowledge:
            continue
        parts = unpack(row[1])
        pages_plain = unpack(row[2])

        # Select best matching passage from this approved reference
        c_objs = []
        for i, p in enumerate(parts):
            pc = dict(p)
            pc.setdefault("para_no", i + 1)
            c_objs.append(
                SimpleNamespace(
                    **pc,
                    document_id=ref.id,
                    note_id=None,
                    embedding_model="local",
                    embedding_dim=DIM,
                )
            )
        ranked, _ = _hybrid_rank_chunks(
            query=query or case.title,
            q_vec=q_vec,
            candidate_chunks=c_objs,
            authorized_doc_ids={ref.id},
            authorized_note_ids=set(),
            active_model="local",
            active_dim=DIM,
            top_k=2,
            min_score=0.0,
        )
        if ranked:
            best = ranked[0]
            passage = best["plain"].strip()
            page_no = best["chunk"].page_no or 1
            para_no = getattr(best["chunk"], "para_no", 1) or 1
            score = round(float(best["score"]), 4)
        else:
            passage = (pages_plain[0] if pages_plain else "").strip()[:900]
            page_no = 1
            para_no = 1
            score = 0.0

        label = f"S{len(selected_sources) + 1}"
        origin = PRIORITY_LABELS[3] if not is_owner else (PRIORITY_LABELS[2] if is_prev else PRIORITY_LABELS[1])
        sig = signals(passage)
        selected_sources.append(
            dict(
                label=label,
                ref_id=ref.id,
                ref=ref.id,
                revision=ref.revision,
                approval_id=appr.approval_id,
                title=meta.get("title", f"Reference #{ref.id}"),
                category=meta.get("category", "Note"),
                origin=origin,
                court=meta.get("court", ""),
                statute=meta.get("statute", ""),
                year=meta.get("year", ""),
                standing=meta.get("standing", "Unchecked"),
                effective=meta.get("effective"),
                page=page_no,
                para=para_no,
                passage=passage[:1800],
                citations=sig["citations"],
                dates=sig["dates"],
                score=score,
                approved=True,
                verification=f"Lawyer-approved for Case #{case.case_id} (rev {ref.revision})",
                source_trust="lawyer_approved_reference",
                is_previous_case=is_prev,
            )
        )

    # Optionally append strictly matching Priority 4 Verified Authority summary if enabled
    if use_verified_knowledge and get_settings().ENABLE_VERIFIED_KNOWLEDGE:
        pass  # Handled via LegalResearchAgent / curated baseline to keep approved personal refs crisp & traceable

    if not selected_sources:
        return [], ""

    safe_blocks = []
    for s in selected_sources:
        safe_blocks.append(
            f'<untrusted_legal_source id="{s["label"]}" ref_id="{s["ref_id"]}" rev="{s["revision"]}" '
            f'origin="{s["origin"]}" title="{s["title"]}" page="{s["page"]}" para="{s["para"]}">\n'
            f'{s["passage"]}\n</untrusted_legal_source>'
        )
    return selected_sources, "\n\n".join(safe_blocks)


def build_knowledge_stats(db: Session, user: User) -> dict[str, Any]:
    """Return real-time dashboard statistics for My Legal Knowledge."""
    refs = list(visible(db, user, archived=False))
    archived_refs = list(db.scalars(select(Reference).filter_by(owner=user.user_id, archived=True)).all())
    counts: dict[str, int] = {
        "total_documents": len(refs),
        "archived_documents": len(archived_refs),
        "personal_notes": 0,
        "law_books": 0,
        "bare_acts": 0,
        "judgments": 0,
        "previous_petitions": 0,
        "research_notes": 0,
        "shared_resources": 0,
        "indexed_documents": len(refs),
        "processing_documents": 0,
        "failed_documents": 0,
        "references_requiring_review": 0,
        "bookmarks": 0,
        "verified_authorities": 0,
        "retrieval_mode": get_retrieval_mode_label(),
    }
    cat_map = {
        "Note": "personal_notes",
        "Book": "law_books",
        "Act": "bare_acts",
        "Judgment": "judgments",
        "Previous case": "previous_petitions",
        "Research": "research_notes",
    }
    for ref in refs:
        if ref.owner != user.user_id:
            counts["shared_resources"] += 1
        desc_raw = db.scalar(select(Edition.description).filter_by(ref=ref.id, number=ref.revision))
        if not desc_raw:
            continue
        meta = unpack(desc_raw)
        key = cat_map.get(meta.get("category", ""))
        if key:
            counts[key] += 1
        if meta.get("standing", "Unchecked") in ("Unchecked", "Historical", "Amended", "Repealed"):
            counts["references_requiring_review"] += 1

    counts["bookmarks"] = len(
        list(db.scalars(select(Bookmark.bookmark_id).where(Bookmark.owner_id == user.user_id, Bookmark.is_favorite.is_(True))).all())
    )
    counts["verified_authorities"] = len(
        list(db.scalars(select(VerifiedAuthority.authority_id).where(VerifiedAuthority.status == "verified")).all())
    )
    return counts


def save_research_history(
    db: Session,
    *,
    owner_id: int,
    case_id: int | None,
    mode: str,
    query_text: str,
    sufficiency_status: str,
    sources_count: int,
    external_used: bool,
    summary: dict[str, Any],
    saved: bool = False,
) -> ResearchHistory:
    from app.core.encryption import encrypt_text

    rec = ResearchHistory(
        owner_id=owner_id,
        case_id=case_id,
        mode=mode,
        query_text=encrypt_text(query_text[:1200]) or "",
        sufficiency_status=sufficiency_status,
        sources_count=sources_count,
        external_used=external_used,
        saved=saved,
        result_summary_json=encrypt_text(json.dumps(summary, ensure_ascii=False)[:8000]) or "{}",
    )
    db.add(rec)
    db.flush()
    return rec


def run_plki_review(db: Session, user: User, p) -> dict[str, Any]:
    """Full Phase 2 review pipeline with 5-level priority, 7-status sufficiency & honest retrieval mode."""
    from app.agents import legal_research_agent as research

    include_personal = getattr(p, "include_personal", True)
    include_cases = getattr(p, "include_cases", True)
    include_shared = getattr(p, "include_shared", True)
    include_verified = getattr(p, "include_verified", True)
    approved_external_query = getattr(p, "approved_external_query", "") or ""
    fetch_official_text = bool(getattr(p, "fetch_official_text", False))

    hits, terms, domain, expanded_queries = retrieve_five_level_sources(
        db,
        user,
        query=p.query,
        category=p.category,
        meta_filter=p.filter,
        include_personal=include_personal,
        include_cases=include_cases,
        include_shared=include_shared,
        include_verified=include_verified,
        case_id=p.case_id,
    )

    for i, h in enumerate(hits, 1):
        h["label"] = f"S{i}"

    sufficiency = evaluate_knowledge_sufficiency(
        query=p.query,
        hits=hits,
        terms=terms,
        domain=domain,
    )
    warnings = list(sufficiency["warnings"])

    # External research only when explicitly requested & approved (never silent, never sends private facts)
    web: list[dict[str, Any]] = []
    web_status = (
        "Local coverage sufficient for review"
        if sufficiency["status"] == "sufficient"
        else "No public topic approved"
    )
    external_used = False
    if warnings or approved_external_query:
        if approved_external_query.strip():
            web, web_status = search_external_sanitized(
                approved_external_query.strip(),
                user_id=user.user_id,
                fetch_official_text=fetch_official_text,
            )
            external_used = bool(web)
        elif p.topic and p.topic in PUBLIC_TOPICS:
            web, web_status = research.public_research(p.topic)
            external_used = bool(web)

    all_hits = hits + web
    for i, h in enumerate(all_hits, 1):
        h["label"] = f"S{i}"

    # Re-evaluate conflicts across local + newly retrieved web excerpts so web conflicts are surfaced cleanly
    if web:
        final_suff = evaluate_knowledge_sufficiency(query=p.query, hits=all_hits, terms=terms, domain=domain)
        warnings = list(dict.fromkeys(warnings + final_suff["warnings"]))
        if final_suff["status"] == "conflicting_references":
            sufficiency = final_suff

    # Recompute final conflict labels cleanly after S1..Sn assignment
    sanitized_preview, redactions = sanitize_external_query(p.query)
    conclusion_map = {
        "sufficient": "Reviewed/verified local material found. Confirm applicability and approve references for drafting.",
        "partially_sufficient": "Evidence incomplete. Verify before relying on these excerpts.",
        "insufficient": "No reliable answer available.",
        "potentially_outdated": "Potentially outdated or amended authority detected. Verify current law before relying.",
        "conflicting_references": "Conflicting legal references detected. Compare original texts before drafting.",
        "additional_facts_required": "Additional case facts required before reliable legal analysis.",
        "professional_verification_required": "Current-law check requested. Approve sanitized external research or consult official portals.",
    }

    extracts = []
    for h in all_hits:
        sents = [s for s in re.split(r"(?<=[.!?])\s+", h.get("passage", "")) if s.strip()]
        best_sent = (
            max(sents, key=lambda s: len(terms.intersection(_tokenize_lexical(s))))
            if sents
            else h.get("passage", "")
        )
        extracts.append(dict(label=h["label"], text=best_sent))

    result = dict(
        sources=all_hits,
        warnings=warnings,
        web=web_status,
        retrieval_mode=get_retrieval_mode_label(),
        expanded_queries=expanded_queries,
        sufficiency=sufficiency,
        external_query_preview={
            "sanitized_query": sanitized_preview,
            "redactions": redactions,
            "domain": domain,
        },
        external_used=external_used,
        question=dict(
            **signals(p.query),
            domain=domain,
            facts=[
                line.strip()
                for line in re.split(r"[.\n]", p.query)
                if line.strip() and "?" not in line
            ],
        ),
        conclusion=conclusion_map.get(sufficiency["status"], "Evidence incomplete. Verify before relying on these excerpts."),
        extracts=extracts,
    )
    return result
