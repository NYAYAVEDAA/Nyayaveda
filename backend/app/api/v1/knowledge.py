"""Module 17 & Phase 2 Advanced Personal Legal Knowledge Intelligence (PLKI) API."""

from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.agents.legal_research_agent import PUBLIC_TOPICS
from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.encryption import decrypt_bytes, decrypt_text
from app.core.permissions import Role, require_roles
from app.db.models import FirmMember, User
from app.db.models.knowledge import (
    Bookmark,
    CaseApproval,
    DraftingStyle,
    Edition,
    Grant,
    Reference,
    ResearchHistory,
    VerifiedAuthority,
)
from app.db.session import get_db
from app.services.case_service import assert_case_access, load_case_or_404
from app.services.draft_template_service import list_templates
from app.services.drafting_style_service import extract_structural_style_profile, parse_style_profile
from app.services.embedding_service import get_retrieval_mode_label
from app.services.external_research_service import sanitize_external_query
from app.services.knowledge_access import (
    active,
    delete_grants_and_approvals,
    describe,
    edition,
    get_ref,
    revoke_case_approvals_for_ref,
    unpack,
    visible,
)
from app.services.knowledge_index import TYPES, index
from app.services.knowledge_search import review
from app.services.plki_orchestrator import build_knowledge_stats, save_research_history


def private(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(
    prefix="/knowledge",
    tags=["Personal legal knowledge"],
    dependencies=[Depends(private)],
)
DB = Annotated[Session, Depends(get_db)]
Lawyer = Annotated[
    User, Depends(require_roles(Role.ADVOCATE, Role.JUNIOR, Role.SENIOR, Role.ADMIN))
]
AdminUser = Annotated[User, Depends(require_roles(Role.ADMIN))]


def enabled(user: Lawyer):
    cfg = get_settings()
    if not cfg.ENABLE_PLKI or not cfg.ENABLE_PERSONAL_LIBRARY:
        raise HTTPException(404, "Knowledge disabled")
    return user


Actor = Annotated[User, Depends(enabled)]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Metadata(BaseModel):
    model_config = ConfigDict(
        str_max_length=250, str_strip_whitespace=True, extra="forbid"
    )
    title: str = Field(min_length=1)
    category: str = "Note"
    folder: str = ""
    tags: str = ""
    court: str = ""
    statute: str = ""
    year: str = ""
    subject: str = ""
    standing: Literal["Unchecked", "Historical", "Amended", "Repealed", "Reviewed"] = (
        "Unchecked"
    )
    effective: date | None = None
    related_case: str = ""
    related_judgment: str = ""
    source_reference: str = ""
    annotations: str = ""


class Query(BaseModel):
    query: str = Field(min_length=2, max_length=1200)
    category: str = ""
    filter: str = Field(default="", max_length=200)
    topic: str = ""
    include_personal: bool = True
    include_cases: bool = True
    include_shared: bool = True
    include_verified: bool = True
    approved_external_query: str = Field(default="", max_length=200)
    fetch_official_text: bool = False
    save_history: bool = True
    case_id: int | None = None
    mode: Literal[
        "research",
        "intelligence",
        "evidence",
        "gaps",
        "notes",
        "drafting",
        "orchestrator",
    ] = "research"


class ExternalPreviewRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1200)
    case_id: int | None = None


class CaseApprovalRequest(BaseModel):
    ref_id: int
    revision: int | None = None
    purpose: str = Field(default="drafting", max_length=80)
    notes: str = Field(default="", max_length=500)


class VerifiedAuthorityCreate(BaseModel):
    title: str = Field(min_length=2, max_length=300)
    category: Literal["Act", "Judgment", "Amendment", "Rule", "Circular"] = "Act"
    citation: str = Field(default="", max_length=255)
    statute: str = Field(default="", max_length=255)
    section: str = Field(default="", max_length=120)
    jurisdiction: str = Field(default="India", max_length=160)
    court: str = Field(default="", max_length=200)
    domain: str = Field(default="General", max_length=100)
    effective_date: date | None = None
    official_url: str | None = None
    passage: str = Field(min_length=10, max_length=8000)


class VerifiedAuthorityReview(BaseModel):
    status: Literal["verified", "superseded", "repealed", "rejected"]
    superseded_by: str | None = Field(default=None, max_length=255)


class StyleCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    petition_type: str = Field(default="General", max_length=100)
    scope: Literal["personal", "chamber"] = "personal"
    firm_id: int | None = None
    consent_confirmed: bool
    sample_text: str = Field(default="", max_length=50000)
    source_ref_id: int | None = None


class StyleUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    approved: bool | None = None
    enabled: bool | None = None
    petition_type: str | None = Field(default=None, max_length=100)


def log(db, user, action, rid=None, detail=None):
    record_audit(
        db,
        user_id=user.user_id,
        action="PLKI_" + action,
        resource_id=rid,
        details=detail,
    )


@router.get("/settings")
def settings(user: Lawyer):
    cfg = get_settings()
    return dict(
        enabled=cfg.ENABLE_PLKI and cfg.ENABLE_PERSONAL_LIBRARY,
        sharing=cfg.ENABLE_SHARED_LIBRARY,
        verified_knowledge=cfg.ENABLE_VERIFIED_KNOWLEDGE,
        drafting_style=cfg.ENABLE_DRAFTING_STYLE_LEARNING,
        citation_verification=cfg.ENABLE_CITATION_VERIFICATION,
        amendment_tracking=cfg.ENABLE_LEGAL_AMENDMENT_TRACKING,
        sufficiency_check=cfg.ENABLE_KNOWLEDGE_SUFFICIENCY_CHECK,
        demo=cfg.ENVIRONMENT != "production",
        drafting=cfg.ENABLE_KNOWLEDGE_DRAFTING,
        web=bool(cfg.ENABLE_EXTERNAL_RESEARCH and cfg.BRAVE_SEARCH_KEY),
        external_research_enabled=cfg.ENABLE_EXTERNAL_RESEARCH,
        retrieval_mode=get_retrieval_mode_label(),
        topics=PUBLIC_TOPICS,
        model=cfg.PLKI_PUBLIC_MODEL,
    )


@router.get("/stats")
def stats(db: DB, user: Actor):
    return build_knowledge_stats(db, user)


@router.get("/templates")
def templates(user: Actor):
    return [
        {
            "template_id": t.template_id,
            "document_type": t.document_type,
            "jurisdiction": t.jurisdiction,
            "required_sections": list(t.required_sections),
            "description": t.description,
        }
        for t in list_templates()
    ]


@router.post("/external/preview")
def external_preview(payload: ExternalPreviewRequest, db: DB, user: Actor):
    client_names: tuple[str, ...] = ()
    case_numbers: tuple[str, ...] = ()
    if payload.case_id is not None:
        c = assert_case_access(db, load_case_or_404(db, payload.case_id), user)
        client_names = (c.client_name,) if c.client_name else ()
        case_numbers = (c.case_number,) if c.case_number else ()
    sanitized, redactions = sanitize_external_query(
        payload.query, client_names=client_names, case_numbers=case_numbers
    )
    cfg = get_settings()
    return {
        "sanitized_query": sanitized,
        "redactions": redactions,
        "external_enabled": bool(cfg.ENABLE_EXTERNAL_RESEARCH and cfg.BRAVE_SEARCH_KEY),
        "requires_approval": True,
        "note": "Private client names, emails, phones, Aadhaar/PAN, addresses and case numbers are stripped before external search.",
    }


@router.get("/history")
def list_history(db: DB, user: Actor, saved_only: bool = False):
    stmt = (
        select(ResearchHistory)
        .where(ResearchHistory.owner_id == user.user_id)
        .order_by(ResearchHistory.history_id.desc())
        .limit(100)
    )
    if saved_only:
        stmt = stmt.where(ResearchHistory.saved.is_(True))
    rows = list(db.scalars(stmt).all())
    out = []
    for r in rows:
        try:
            summary = json.loads(decrypt_text(r.result_summary_json) or "{}")
        except Exception:
            summary = {}
        out.append(
            {
                "history_id": r.history_id,
                "case_id": r.case_id,
                "mode": r.mode,
                "query_text": decrypt_text(r.query_text) or "",
                "sufficiency_status": r.sufficiency_status,
                "sources_count": r.sources_count,
                "external_used": r.external_used,
                "saved": r.saved,
                "summary": summary,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
        )
    return out


@router.patch("/history/{hid}")
def toggle_history_saved(hid: int, saved: bool, db: DB, user: Actor):
    row = db.get(ResearchHistory, hid)
    if not row or row.owner_id != user.user_id:
        raise HTTPException(404, "History item not found")
    row.saved = saved
    db.commit()
    return {"ok": True, "history_id": hid, "saved": saved}


@router.delete("/history/{hid}")
def delete_history(hid: int, db: DB, user: Actor):
    row = db.get(ResearchHistory, hid)
    if not row or row.owner_id != user.user_id:
        raise HTTPException(404, "History item not found")
    db.delete(row)
    db.commit()
    log(db, user, "HISTORY_DELETE", hid)
    return {"ok": True}


@router.get("/bookmarks")
def list_bookmarks(db: DB, user: Actor, favorites_only: bool = False):
    allowed = {r.id: r for r in visible(db, user, archived=False)}
    stmt = (
        select(Bookmark)
        .where(Bookmark.owner_id == user.user_id)
        .order_by(Bookmark.last_viewed_at.desc(), Bookmark.bookmark_id.desc())
    )
    if favorites_only:
        stmt = stmt.where(Bookmark.is_favorite.is_(True))
    out = []
    for b in db.scalars(stmt).all():
        ref = allowed.get(b.ref_id)
        if not ref:
            continue
        item = describe(db, ref, user)
        item["is_favorite"] = b.is_favorite
        item["last_viewed_at"] = b.last_viewed_at.isoformat() if b.last_viewed_at else None
        out.append(item)
    return out


@router.get("/verified")
def list_verified(db: DB, user: Actor, domain: str = "", include_pending: bool = False):
    stmt = select(VerifiedAuthority).order_by(VerifiedAuthority.authority_id.desc())
    if domain:
        stmt = stmt.where(VerifiedAuthority.domain == domain)
    if not (include_pending and user.role == Role.ADMIN.value):
        stmt = stmt.where(VerifiedAuthority.status.in_(["verified", "superseded", "repealed"]))
    return [
        {
            "authority_id": a.authority_id,
            "title": a.title,
            "category": a.category,
            "citation": a.citation,
            "statute": a.statute,
            "section": a.section,
            "jurisdiction": a.jurisdiction,
            "court": a.court,
            "domain": a.domain,
            "status": a.status,
            "effective_date": a.effective_date.isoformat() if a.effective_date else None,
            "superseded_by": a.superseded_by,
            "official_url": a.official_url,
            "passage": a.passage,
            "verified_at": a.verified_at.isoformat() if a.verified_at else None,
        }
        for a in db.scalars(stmt).all()
    ]


@router.post("/verified")
def create_verified_submission(payload: VerifiedAuthorityCreate, db: DB, user: Actor):
    if user.role not in {Role.ADMIN.value, Role.SENIOR.value}:
        raise HTTPException(403, "Only Senior Counsel or Admin may submit platform legal authorities.")
    status_val = "verified" if user.role == Role.ADMIN.value else "pending_review"
    row = VerifiedAuthority(
        title=payload.title.strip(),
        category=payload.category,
        citation=payload.citation.strip(),
        statute=payload.statute.strip(),
        section=payload.section.strip(),
        jurisdiction=payload.jurisdiction.strip(),
        court=payload.court.strip(),
        domain=payload.domain.strip(),
        status=status_val,
        effective_date=payload.effective_date,
        official_url=payload.official_url,
        passage=payload.passage.strip(),
        created_by=user.user_id,
        verified_by=user.user_id if status_val == "verified" else None,
        verified_at=_utcnow() if status_val == "verified" else None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log(db, user, "VERIFIED_SUBMIT", row.authority_id, f"status={row.status}")
    return {"authority_id": row.authority_id, "status": row.status}


@router.post("/verified/{aid}/review")
def review_verified_authority(
    aid: int, payload: VerifiedAuthorityReview, db: DB, admin: AdminUser
):
    row = db.get(VerifiedAuthority, aid)
    if not row:
        raise HTTPException(404, "Authority not found")
    row.status = payload.status
    row.superseded_by = payload.superseded_by
    row.verified_by = admin.user_id
    row.verified_at = _utcnow()
    db.commit()
    log(db, admin, "VERIFIED_REVIEW", aid, f"status={payload.status}")
    return {"ok": True, "authority_id": aid, "status": row.status}


@router.get("/cases/{case_id}/approvals")
def list_case_approvals(case_id: int, db: DB, user: Actor):
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    live_refs = {r.id: r for r in visible(db, user, archived=False)}
    rows = list(
        db.scalars(
            select(CaseApproval)
            .where(
                CaseApproval.case_id == case.case_id,
                CaseApproval.approved_by == user.user_id,
                CaseApproval.status == "approved",
            )
            .order_by(CaseApproval.approval_id.desc())
        ).all()
    )
    out = []
    for a in rows:
        ref = live_refs.get(a.ref_id)
        if not ref or ref.archived or ref.revision != a.revision:
            continue
        desc = describe(db, ref, user)
        out.append(
            {
                "approval_id": a.approval_id,
                "case_id": a.case_id,
                "ref_id": a.ref_id,
                "revision": a.revision,
                "purpose": a.purpose,
                "notes": a.notes or "",
                "title": desc.get("title", ""),
                "category": desc.get("category", ""),
                "origin": "Private library" if desc.get("mine") else "Shared chamber",
                "standing": desc.get("standing", "Unchecked"),
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
        )
    return out


@router.post("/cases/{case_id}/approvals")
def approve_ref_for_case(case_id: int, payload: CaseApprovalRequest, db: DB, user: Actor):
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    ref = get_ref(db, user, payload.ref_id, owner=False)
    if ref.archived:
        raise HTTPException(409, "Archived references cannot be approved for drafting.")
    rev = payload.revision or ref.revision
    if rev != ref.revision:
        raise HTTPException(409, "Reference revision changed. Refresh before approving.")
    existing = db.scalar(
        select(CaseApproval).where(
            CaseApproval.case_id == case.case_id,
            CaseApproval.ref_id == ref.id,
            CaseApproval.revision == rev,
            CaseApproval.approved_by == user.user_id,
        )
    )
    if existing:
        existing.status = "approved"
        existing.revoked_at = None
        existing.purpose = payload.purpose
        existing.notes = payload.notes
        appr = existing
    else:
        appr = CaseApproval(
            case_id=case.case_id,
            ref_id=ref.id,
            revision=rev,
            approved_by=user.user_id,
            status="approved",
            purpose=payload.purpose,
            notes=payload.notes,
        )
        db.add(appr)
    db.commit()
    db.refresh(appr)
    log(db, user, "CASE_APPROVE", f"case:{case.case_id}/ref:{ref.id}", f"rev={rev}")
    return {"approval_id": appr.approval_id, "case_id": case.case_id, "ref_id": ref.id, "revision": rev, "status": "approved"}


@router.delete("/cases/{case_id}/approvals/{approval_id}")
def revoke_case_approval(case_id: int, approval_id: int, db: DB, user: Actor):
    assert_case_access(db, load_case_or_404(db, case_id), user)
    appr = db.get(CaseApproval, approval_id)
    if not appr or appr.case_id != case_id or appr.approved_by != user.user_id:
        raise HTTPException(404, "Approval not found")
    appr.status = "revoked"
    appr.revoked_at = _utcnow()
    db.commit()
    log(db, user, "CASE_APPROVAL_REVOKE", f"case:{case_id}/ref:{appr.ref_id}")
    return {"ok": True}


@router.get("/styles")
def list_styles(db: DB, user: Actor):
    rows = list(
        db.scalars(
            select(DraftingStyle).order_by(DraftingStyle.style_id.desc())
        ).all()
    )
    out = []
    for s in rows:
        if s.owner_id != user.user_id:
            if s.scope != "chamber" or not s.approved or not s.firm_id:
                continue
            if not active(db, user.user_id, s.firm_id) or not active(db, s.owner_id, s.firm_id):
                continue
        out.append(
            {
                "style_id": s.style_id,
                "name": s.name,
                "petition_type": s.petition_type,
                "scope": s.scope,
                "mine": s.owner_id == user.user_id,
                "consent_confirmed": s.consent_confirmed,
                "approved": s.approved,
                "enabled": s.enabled,
                "source_ref_id": s.source_ref_id,
                "profile": parse_style_profile(s.style_profile_json),
            }
        )
    return out


@router.post("/styles")
def create_style(payload: StyleCreateRequest, db: DB, user: Actor):
    if not get_settings().ENABLE_DRAFTING_STYLE_LEARNING:
        raise HTTPException(404, "Drafting style learning disabled")
    if not payload.consent_confirmed:
        raise HTTPException(422, "Explicit lawyer consent is required before extracting structural drafting preferences.")
    text = payload.sample_text or ""
    if payload.source_ref_id is not None:
        ref = get_ref(db, user, payload.source_ref_id, owner=True)
        e = edition(db, ref)
        text = "\n".join(unpack(e.pages))
    if not text.strip():
        raise HTTPException(422, "Provide sample petition text or an owned reference ID.")
    if payload.scope == "chamber":
        if payload.firm_id is None or not active(db, user.user_id, payload.firm_id):
            raise HTTPException(403, "Active chamber membership required for chamber-scoped styles.")
    profile = extract_structural_style_profile(text)
    style = DraftingStyle(
        owner_id=user.user_id,
        firm_id=payload.firm_id if payload.scope == "chamber" else None,
        name=payload.name.strip(),
        petition_type=payload.petition_type.strip(),
        scope=payload.scope,
        consent_confirmed=True,
        approved=False,
        enabled=True,
        source_ref_id=payload.source_ref_id,
        style_profile_json=json.dumps(profile, ensure_ascii=False),
    )
    db.add(style)
    db.commit()
    db.refresh(style)
    log(db, user, "STYLE_CREATE", style.style_id)
    return {
        "style_id": style.style_id,
        "name": style.name,
        "approved": style.approved,
        "enabled": style.enabled,
        "profile": profile,
    }


@router.patch("/styles/{sid}")
def update_style(sid: int, payload: StyleUpdateRequest, db: DB, user: Actor):
    style = db.get(DraftingStyle, sid)
    if not style or style.owner_id != user.user_id:
        raise HTTPException(404, "Style not found")
    if payload.name is not None:
        style.name = payload.name.strip()
    if payload.approved is not None:
        style.approved = payload.approved
    if payload.enabled is not None:
        style.enabled = payload.enabled
    if payload.petition_type is not None:
        style.petition_type = payload.petition_type.strip()
    db.commit()
    log(db, user, "STYLE_UPDATE", sid)
    return {"ok": True, "style_id": sid, "approved": style.approved, "enabled": style.enabled}


@router.delete("/styles/{sid}")
def delete_style(sid: int, db: DB, user: Actor):
    style = db.get(DraftingStyle, sid)
    if not style or style.owner_id != user.user_id:
        raise HTTPException(404, "Style not found")
    db.delete(style)
    db.commit()
    log(db, user, "STYLE_DELETE", sid)
    return {"ok": True}


@router.get("")
def listing(db: DB, user: Actor, archived: bool = False):
    fav_ids = set(
        db.scalars(
            select(Bookmark.ref_id).where(Bookmark.owner_id == user.user_id, Bookmark.is_favorite.is_(True))
        ).all()
    )
    data = []
    for r in visible(db, user, archived):
        d = describe(db, r, user)
        d["is_favorite"] = r.id in fav_ids
        data.append(d)
    log(db, user, "LIST")
    return data


@router.post("/search")
def search(payload: Query, db: DB, user: Actor):
    if payload.topic and payload.topic not in PUBLIC_TOPICS:
        raise HTTPException(422, "Select a listed public topic")
    if payload.case_id is not None:
        assert_case_access(db, load_case_or_404(db, payload.case_id), user)
    if payload.mode == "drafting" and not get_settings().ENABLE_KNOWLEDGE_DRAFTING:
        raise HTTPException(404, "Draft review disabled")
    data = review(db, user, payload)
    # Provider calls can take seconds. Recheck access before releasing the response.
    if (payload.topic or payload.approved_external_query) and data["sources"]:
        db.expire_all()
        allowed = {(ref.id, ref.revision) for ref in visible(db, user)}
        if any("ref" in h and (h["ref"], h["revision"]) not in allowed for h in data["sources"]):
            raise HTTPException(409, "Reference access changed. Search again.")
        if payload.include_cases and any("source_id" in h for h in data["sources"]):
            from app.services.rag_service import _resolve_authorized_sources

            docs, notes = _resolve_authorized_sources(
                db, user=user, scope="case" if payload.case_id else "user", case_id=payload.case_id
            )
            permitted = {("Case file", doc.document_id) for doc, _ in docs}
            permitted.update(("Case note", note.note_id) for note, _ in notes)
            if any("source_id" in h and (h["category"], h["source_id"]) not in permitted for h in data["sources"]):
                raise HTTPException(409, "Case access changed. Search again.")
    from app.agents.orchestrator import private_review

    data["guide"] = private_review(payload.mode, data)
    if payload.save_history:
        save_research_history(
            db,
            owner_id=user.user_id,
            case_id=payload.case_id,
            mode=payload.mode,
            query_text=payload.query,
            sufficiency_status=(data.get("sufficiency") or {}).get("status", "insufficient"),
            sources_count=len(data.get("sources") or []),
            external_used=bool(data.get("external_used")),
            summary={
                "conclusion": data.get("conclusion", ""),
                "domain": (data.get("question") or {}).get("domain", ""),
                "retrieval_mode": data.get("retrieval_mode", ""),
            },
        )
        db.commit()
    log(
        db,
        user,
        "SEARCH",
        payload.case_id,
        f"mode={payload.mode}, results={len(data['sources'])}, sufficiency={(data.get('sufficiency') or {}).get('status')}",
    )
    return data


@router.post("")
def save(
    db: DB,
    user: Actor,
    metadata: str = Form(...),
    note: str = Form(""),
    file: UploadFile | None = None,
    rid: int | None = Form(None),
    version: int | None = Form(None),
):
    try:
        m = Metadata.model_validate_json(metadata).model_dump(mode="json")
    except ValidationError:
        raise HTTPException(422, "Check title, fields and effective date")
    if m["category"] not in TYPES + ["Auto"]:
        raise HTTPException(422, "Unknown category")
    r = get_ref(db, user, rid, True) if rid else None
    if r and (r.archived or version != r.revision):
        raise HTTPException(409, "Refresh the active edition")
    if file:
        raw, name = file.file.read(10 * 1024 * 1024 + 1), file.filename
    elif note.strip():
        raw, name = note.encode(), "note.txt"
    elif r:
        old = edition(db, r)
        raw, name = decrypt_bytes(old.original), unpack(old.description)["filename"]
    else:
        raise HTTPException(422, "Upload a file or enter note text")
    digest = sha256(str(user.user_id).encode() + b":" + raw).hexdigest()
    num = r.revision + 1 if r else 1
    item = index(rid, num, raw, name, m)
    try:
        if r:
            delete_grants_and_approvals(db, rid)
            r.revision = num
            r.digest = digest
        else:
            r = Reference(owner=user.user_id, revision=1, digest=digest)
            db.add(r)
        db.flush()
        item.ref = r.id
        db.add(item)
        db.flush()
        data = describe(db, r, user)
        log(db, user, "INDEX", r.id, f"version={num}")
        return data
    except (IntegrityError, StaleDataError):
        db.rollback()
        raise HTTPException(
            409, "Duplicate content or changed edition. Refresh your library."
        )


@router.get("/{rid}")
def read(
    rid: int, db: DB, user: Actor, version: int | None = None, download: bool = False
):
    r = get_ref(db, user, rid)
    if r.owner != user.user_id and (download or version not in (None, r.revision)):
        raise HTTPException(403, "Current text only")
    e = edition(db, r, version)
    info = unpack(e.description)
    # Track recently viewed bookmark record safely
    bm = db.scalar(select(Bookmark).filter_by(owner_id=user.user_id, ref_id=r.id))
    if bm:
        bm.last_viewed_at = _utcnow()
    else:
        db.add(Bookmark(owner_id=user.user_id, ref_id=r.id, is_favorite=False, last_viewed_at=_utcnow()))
    db.flush()
    if download:
        result = Response(
            decrypt_bytes(e.original),
            media_type="application/octet-stream",
            headers={
                "Cache-Control": "no-store",
                "Content-Disposition": "attachment; filename*=UTF-8''"
                + quote(info["filename"], safe=""),
            },
        )
    else:
        result = dict(**info, pages=unpack(e.pages), revision=e.number)
    log(db, user, "DOWNLOAD" if download else "READ", rid)
    return result


@router.post("/{rid}/bookmark")
def toggle_bookmark(rid: int, favorite: bool, db: DB, user: Actor):
    get_ref(db, user, rid, owner=False)
    bm = db.scalar(select(Bookmark).filter_by(owner_id=user.user_id, ref_id=rid))
    if bm:
        bm.is_favorite = favorite
        bm.last_viewed_at = _utcnow()
    else:
        db.add(Bookmark(owner_id=user.user_id, ref_id=rid, is_favorite=favorite, last_viewed_at=_utcnow()))
    db.commit()
    return {"ok": True, "ref_id": rid, "is_favorite": favorite}


@router.post("/{rid}/share/{reader}")
def share(
    rid: int,
    reader: int,
    firm: int,
    db: DB,
    user: Actor,
    version: int,
    expires_in_days: int | None = None,
):
    r = get_ref(db, user, rid, True)
    if (
        not get_settings().ENABLE_SHARED_LIBRARY
        or r.archived
        or version != r.revision
        or reader == r.owner
        or not all(active(db, uid, firm) for uid in (reader, r.owner))
    ):
        raise HTTPException(403, "Check edition and active chamber memberships")
    expires_at = None
    if expires_in_days is not None:
        if expires_in_days < 1 or expires_in_days > 365:
            raise HTTPException(422, "Expiration must be between 1 and 365 days.")
        expires_at = _utcnow() + timedelta(days=expires_in_days)
    db.merge(Grant(ref=rid, reader=reader, firm=firm, number=r.revision, expires_at=expires_at))
    log(db, user, "SHARE", rid, f"reader={reader}, firm={firm}, expires={expires_at.isoformat() if expires_at else 'none'}")
    return {"ok": True, "expires_at": expires_at.isoformat() if expires_at else None}


@router.delete("/{rid}/share/{reader}")
def revoke(rid: int, reader: int, db: DB, user: Actor):
    get_ref(db, user, rid, True)
    delete_grants_and_approvals(db, rid, reader_id=reader)
    log(db, user, "REVOKE", rid, f"reader={reader}")
    return {"ok": True}


@router.post("/{rid}/archive")
def archive(rid: int, archived: bool, db: DB, user: Actor):
    r = get_ref(db, user, rid, True)
    r.archived = archived
    delete_grants_and_approvals(db, rid)
    log(db, user, "ARCHIVE" if archived else "RESTORE", rid)
    return {"ok": True}


@router.delete("/{rid}")
def remove(rid: int, db: DB, user: Actor):
    r = get_ref(db, user, rid, True)
    delete_grants_and_approvals(db, rid)
    db.execute(delete(Edition).where(Edition.ref == rid))
    db.delete(r)
    log(db, user, "DELETE", rid)
    return {"ok": True}
