"""Check live memberships, expiry timestamps & revocations before reading any edition or index."""

from datetime import datetime, timezone
import json
from sqlalchemy import delete, select, update
from fastapi import HTTPException
from app.db.models import Firm, FirmMember, User
from app.db.models.knowledge import CaseApproval, Grant, Reference, Edition
from app.core.config import get_settings
from app.core.encryption import decrypt_text
from app.core.permissions import LAWYER_ROLES


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def grant_is_active(grant: Grant, now: datetime | None = None) -> bool:
    """Return True if a chamber sharing Grant has not expired."""
    exp = getattr(grant, "expires_at", None)
    if exp is None:
        return True
    ref_now = now or _utcnow()
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)
    return exp > ref_now


def revoke_case_approvals_for_ref(
    db,
    ref_id: int,
    *,
    reader_id: int | None = None,
) -> None:
    """Invalidate per-case PLKI approvals whenever a reference changes, archives, deletes, or loses access."""
    stmt = (
        update(CaseApproval)
        .where(CaseApproval.ref_id == ref_id, CaseApproval.status == "approved")
        .values(status="revoked", revoked_at=_utcnow())
    )
    if reader_id is not None:
        stmt = stmt.where(CaseApproval.approved_by == reader_id)
    db.execute(stmt)


def delete_grants_and_approvals(db, ref_id: int, *, reader_id: int | None = None) -> None:
    """Revoke both chamber grants and case-level approvals atomically."""
    if reader_id is not None:
        db.execute(delete(Grant).where(Grant.ref == ref_id, Grant.reader == reader_id))
    else:
        db.execute(delete(Grant).where(Grant.ref == ref_id))
    revoke_case_approvals_for_ref(db, ref_id, reader_id=reader_id)


def unpack(text):
    return json.loads(decrypt_text(text))


def active(db, uid, fid):
    firm = db.get(Firm, fid)
    user = db.get(User, uid)
    if not (
        firm
        and firm.status == "active"
        and user
        and user.status == "active"
        and user.role in LAWYER_ROLES
    ):
        return False
    return (
        firm.owner_user_id == uid
        or db.scalar(
            select(FirmMember.team_id).filter_by(
                firm_id=fid, user_id=uid, status="active"
            )
        )
        is not None
    )


def visible(db, user, archived=False):
    yield from db.scalars(
        select(Reference).filter_by(owner=user.user_id, archived=archived)
    )
    if archived or not get_settings().ENABLE_SHARED_LIBRARY:
        return
    now = _utcnow()
    for ref, grant in db.execute(
        select(Reference, Grant)
        .join(Grant, Grant.ref == Reference.id)
        .where(
            Grant.reader == user.user_id,
            Grant.number == Reference.revision,
            Reference.archived.is_(False),
        )
    ):
        if grant_is_active(grant, now) and active(db, ref.owner, grant.firm) and active(db, user.user_id, grant.firm):
            yield ref


def get_ref(db, user, rid, owner=False):
    r = db.get(Reference, rid)
    if r and r.owner == user.user_id:
        return r
    if not owner and any(a.id == rid for a in visible(db, user)):
        return r
    raise HTTPException(404, "Reference unavailable")


def edition(db, r, version=None):
    e = db.scalar(select(Edition).filter_by(ref=r.id, number=version or r.revision))
    if not e:
        raise HTTPException(404, "Version unavailable")
    return e


def describe(db, r, user):
    info = unpack(
        db.scalar(select(Edition.description).filter_by(ref=r.id, number=r.revision))
    )
    mine = r.owner == user.user_id
    grants = list(db.scalars(select(Grant).filter_by(ref=r.id))) if mine else []
    now = _utcnow()
    active_grants = [g for g in grants if grant_is_active(g, now)]
    return dict(
        **info,
        id=r.id,
        mine=mine,
        revision=r.revision,
        status="Archived" if r.archived else "Indexed",
        readers=[g.reader for g in active_grants] if mine else [],
        share_details=[
            {
                "reader": g.reader,
                "firm": g.firm,
                "expires_at": g.expires_at.isoformat() if g.expires_at else None,
            }
            for g in active_grants
        ]
        if mine
        else [],
    )
