"""Private source review — delegates to centralized 5-level PLKI orchestrator while preserving legacy API."""

from app.services.plki_orchestrator import (
    retrieve_five_level_sources,
    run_plki_review,
)


def lookup(db, user, p):
    hits, terms, _domain, _expanded = retrieve_five_level_sources(
        db,
        user,
        query=p.query,
        category=getattr(p, "category", ""),
        meta_filter=getattr(p, "filter", ""),
        include_personal=getattr(p, "include_personal", True),
        include_cases=getattr(p, "include_cases", True),
        include_shared=getattr(p, "include_shared", True),
        include_verified=getattr(p, "include_verified", False),
        case_id=getattr(p, "case_id", None),
    )
    return hits, terms


def review(db, user, p):
    return run_plki_review(db, user, p)
