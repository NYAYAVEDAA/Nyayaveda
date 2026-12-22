"""Role-based access control (RBAC) enums and hardened FastAPI dependencies."""

from enum import StrEnum
import hmac

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.session_policy import require_session
from app.core.security import decode_token
from app.db.models import User
from app.db.session import get_db


class Role(StrEnum):
    """Roles defined in Module 1 (Section 3.4 & Table 4.1)."""

    PUBLIC_USER = "public_user"
    ADVOCATE = "advocate"
    SENIOR = "senior"
    JUNIOR = "junior"
    ADMIN = "admin"


SELF_REGISTERABLE_ROLES = {
    Role.PUBLIC_USER.value,
    Role.ADVOCATE.value,
    Role.SENIOR.value,
    Role.JUNIOR.value,
}

LAWYER_ROLES = {
    Role.ADVOCATE.value,
    Role.SENIOR.value,
    Role.JUNIOR.value,
}

bearer_scheme = HTTPBearer(auto_error=False)
_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate Bearer header OR HttpOnly access cookie (+ CSRF header for cookie auth), token_version & active user."""
    settings = get_settings()
    using_cookie = False
    raw_token: str | None = None

    if credentials and credentials.credentials:
        raw_token = credentials.credentials
    elif settings.COOKIE_AUTH_ENABLED:
        cookie_tok = request.cookies.get("nyaya_access_token")
        if cookie_tok:
            raw_token = cookie_tok
            using_cookie = True

    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
        )

    if using_cookie and settings.CSRF_ENFORCE_FOR_COOKIES and request.method.upper() in _UNSAFE_METHODS:
        csrf_cookie = request.cookies.get("nyaya_csrf_token") or ""
        csrf_header = request.headers.get("X-CSRF-Token") or ""
        if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
            record_audit(
                db,
                user_id=None,
                action="CSRF_VALIDATION_FAILED",
                resource_id=request.url.path,
                details=f"method={request.method}",
                request=request,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF validation failed.",
            )

    try:
        payload = decode_token(raw_token)
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        )

    if payload.get("type") != "access" or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type.",
        )

    try:
        user_id = int(payload["sub"])
        token_ver = int(payload.get("ver", 0))
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject.",
        )

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
        )

    if user.token_version != token_ver:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked. Please sign in again.",
        )

    if user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account is {user.status}. Please contact support or an administrator.",
        )

    request.state.device_id = require_session(db, user_id, sid=payload.get("sid")).session_id
    return user


def require_roles(*allowed_roles: Role | str):
    """Dependency factory restricting access to specific user roles."""
    allowed = {r.value if isinstance(r, Role) else r for r in allowed_roles}

    def _role_guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user

    return _role_guard
