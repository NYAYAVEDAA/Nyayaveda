"""Apply the same server-side device lifetime to access and refresh requests."""
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select, update

from app.core.config import get_settings
from app.db.models import UserSession


def require_session(db, user_id, *, sid=None, refresh_jti=None):
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(minutes=get_settings().SESSION_IDLE_MINUTES)
    if refresh_jti:
        identity = UserSession.refresh_token_jti == refresh_jti
    elif type(sid) is int and sid > 0:
        identity = UserSession.session_id == sid
    else:
        raise HTTPException(401, "Sign in again to establish a device session.")
    row = db.scalar(select(UserSession).where(
        identity, UserSession.user_id == user_id, UserSession.is_active.is_(True),
        UserSession.expires_at > now, UserSession.last_seen_at > cutoff,
    ))
    if row is None:
        raise HTTPException(401, "Session expired or revoked. Please sign in again.")
    # Limit writes during bursts of parallel requests. Never reactivate a session.
    if not refresh_jti and row.last_seen_at.replace(tzinfo=timezone.utc) < now - timedelta(seconds=30):
        db.execute(update(UserSession).where(
            UserSession.session_id == row.session_id,
            UserSession.is_active.is_(True), UserSession.last_seen_at < now,
        ).values(last_seen_at=now).execution_options(synchronize_session=False))
        db.commit()
    return row
