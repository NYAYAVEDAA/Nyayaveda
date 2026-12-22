"""Business logic for Module 1 & Phase 10: Registration, Login, Refresh Rotation, Sessions, Suspicious Alerts & RBAC."""

from datetime import datetime, timedelta, timezone
import secrets

import jwt
from fastapi import HTTPException, Request, status
from sqlalchemy import select, update
from app.core.session_policy import require_session
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.permissions import LAWYER_ROLES, SELF_REGISTERABLE_ROLES
from app.core.rate_limit import check_rate_limit
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_otp,
    hash_password,
    verify_otp,
    verify_password,
)
from app.db.models import FirmInvitation, FirmMember, PasswordResetOTP, User, UserSession
from app.schemas.auth import (
    AdminUserUpdateRequest,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserRegisterRequest,
)
from app.services.notification_service import send_workflow_notification
from app.services.otp_delivery import deliver_password_reset_otp


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _extract_client_ip(request: Request | None) -> str:
    if request is None:
        return "local"
    xfwd = request.headers.get("x-forwarded-for")
    if xfwd:
        return xfwd.split(",")[0].strip()[:120]
    return request.client.host if request.client else "local"


def _create_user_session(
    db: Session,
    *,
    user: User,
    refresh_token: str,
    request: Request | None,
) -> int:
    """Persist a UserSession for refresh rotation/revocation and detect new unseen client IPs."""
    settings = get_settings()
    decoded = decode_token(refresh_token)
    jti = str(decoded.get("jti") or "")
    ip_addr = _extract_client_ip(request)
    ua = (request.headers.get("user-agent") or "")[:500] if request else ""

    prior_sessions = db.scalars(select(UserSession).where(UserSession.user_id == user.user_id)).all()
    known_ips = {s.ip_address for s in prior_sessions if s.ip_address}
    is_suspicious = bool(prior_sessions) and ip_addr not in known_ips

    row = UserSession(
        user_id=user.user_id,
        refresh_token_jti=jti,
        previous_jti=None,
        ip_address=ip_addr,
        user_agent=ua,
        is_active=True,
        is_suspicious=is_suspicious,
        expires_at=_utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(row)
    db.commit()

    if is_suspicious:
        record_audit(
            db,
            user_id=user.user_id,
            action="SUSPICIOUS_LOGIN_DETECTED",
            resource_id=user.user_id,
            details="Sign-in from previously unseen IP address",
            request=request,
        )
        send_workflow_notification(
            db,
            user_id=user.user_id,
            case_id=None,
            event_type="approval_alerts",
            title="New Device / Location Sign-In Detected",
            message="A new sign-in occurred from an unfamiliar network address. Review Active Sessions if unexpected.",
            dedup_key=f"susp_login:{user.user_id}:{row.session_id}",
        )
    return row.session_id


def register_user(db: Session, payload: UserRegisterRequest, request: Request | None = None) -> tuple[User, str, str]:
    """Create a new user account and return (user, access_token, refresh_token)."""
    settings = get_settings()
    if settings.ENVIRONMENT != "test":
        client_host = request.client.host if (request and request.client) else "local"
        check_rate_limit(
            f"register:{client_host}",
            max_requests=settings.REGISTER_RATE_LIMIT_PER_HOUR,
            window_seconds=3600,
            detail="Too many registration attempts. Please try again later.",
        )
    if payload.role not in SELF_REGISTERABLE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Self-registration is not allowed for the requested role.",
        )

    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        name=payload.name.strip(),
        email=normalized_email,
        phone=payload.phone.strip() if payload.phone else None,
        password_hash=hash_password(payload.password),
        role=payload.role,
        status="active",
        token_version=1,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Auto-accept any pending law-firm invitations when the invited email registers as a lawyer
    if user.role in LAWYER_ROLES:
        pending_invites = db.scalars(
            select(FirmInvitation).where(
                FirmInvitation.email == normalized_email,
                FirmInvitation.status == "pending",
            )
        ).all()
        if pending_invites:
            for inv in pending_invites:
                already = db.scalar(
                    select(FirmMember).where(
                        FirmMember.firm_id == inv.firm_id,
                        FirmMember.user_id == user.user_id,
                    )
                )
                if already is None:
                    db.add(
                        FirmMember(
                            firm_id=inv.firm_id,
                            user_id=user.user_id,
                            role_in_firm=inv.role_in_firm,
                            permissions_json=inv.permissions_json,
                            status="active",
                        )
                    )
                else:
                    already.status = "active"
                    already.role_in_firm = inv.role_in_firm
                    already.permissions_json = inv.permissions_json
                inv.status = "accepted"
                inv.accepted_at = _utcnow()
            db.commit()
            for inv in pending_invites:
                record_audit(
                    db,
                    user_id=user.user_id,
                    action="FIRM_INVITATION_ACCEPTED",
                    resource_id=f"firm:{inv.firm_id}/invite:{inv.invitation_id}",
                    details=f"role_in_firm={inv.role_in_firm}",
                    request=request,
                )

    record_audit(
        db,
        user_id=user.user_id,
        action="USER_REGISTERED",
        resource_id=user.user_id,
        details=f"Registered with role={user.role}",
        request=request,
    )

    refresh_token = create_refresh_token(user.user_id, user.role, user.token_version)
    sid = _create_user_session(db, user=user, refresh_token=refresh_token, request=request)
    access_token = create_access_token(user.user_id, user.role, user.token_version, session_id=sid)
    return user, access_token, refresh_token


def authenticate_user(db: Session, payload: UserLoginRequest, request: Request | None = None) -> tuple[User, str, str]:
    """Verify credentials with rate limiting and issue JWT access + refresh tokens + tracked session."""
    settings = get_settings()
    normalized_email = payload.email.strip().lower()
    client_host = request.client.host if (request and request.client) else "local"
    check_rate_limit(
        f"login:{client_host}:{normalized_email}",
        max_requests=settings.LOGIN_RATE_LIMIT_PER_MINUTE,
        window_seconds=60,
        detail="Too many login attempts. Please wait a minute and try again.",
    )

    user = db.scalar(select(User).where(User.email == normalized_email))

    if user is None or not verify_password(payload.password, user.password_hash):
        record_audit(
            db,
            user_id=user.user_id if user else None,
            action="LOGIN_FAILED",
            resource_id=normalized_email,
            details="Invalid credentials",
            request=request,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if user.status != "active":
        record_audit(
            db,
            user_id=user.user_id,
            action="LOGIN_BLOCKED",
            resource_id=user.user_id,
            details=f"Account status={user.status}",
            request=request,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account is {user.status}.",
        )

    record_audit(
        db,
        user_id=user.user_id,
        action="LOGIN_SUCCESS",
        resource_id=user.user_id,
        details=f"Logged in with role={user.role}",
        request=request,
    )

    refresh_token = create_refresh_token(user.user_id, user.role, user.token_version)
    sid = _create_user_session(db, user=user, refresh_token=refresh_token, request=request)
    access_token = create_access_token(user.user_id, user.role, user.token_version, session_id=sid)
    return user, access_token, refresh_token


def refresh_session_tokens(
    db: Session, refresh_token: str, request: Request | None = None
) -> tuple[str, str]:
    """Validate & ROTATE refresh token; detect replay of previously rotated JTIs and revoke all sessions."""
    try:
        payload = decode_token(refresh_token)
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    if payload.get("type") != "refresh" or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    try:
        user_id = int(payload["sub"])
        token_ver = int(payload.get("ver", 0))
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token subject.",
        )

    jti = str(payload.get("jti") or "")
    user = db.get(User, user_id)
    if user is None or user.status != "active" or user.token_version != token_ver:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is unavailable, revoked, or inactive.",
        )

    # Check replay of an already-rotated refresh JTI
    replayed = db.scalar(select(UserSession).where(UserSession.previous_jti == jti))
    if replayed is not None:
        user.token_version += 1
        for s in db.scalars(select(UserSession).where(UserSession.user_id == user.user_id, UserSession.is_active.is_(True))).all():
            s.is_active = False
            s.revoked_at = _utcnow()
        db.commit()
        record_audit(
            db,
            user_id=user.user_id,
            action="REFRESH_TOKEN_REPLAY_DETECTED",
            resource_id=user.user_id,
            details="All user sessions revoked due to refresh token reuse",
            request=request,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected. All sessions revoked for security.",
        )

    session_row = require_session(db, user.user_id, refresh_jti=jti)
    sid = session_row.session_id
    new_refresh = create_refresh_token(user.user_id, user.role, user.token_version)
    new_jti = decode_token(new_refresh)["jti"]
    # Only the winner of an atomic rotation can issue another credential.
    result = db.execute(update(UserSession).where(
        UserSession.session_id == sid, UserSession.user_id == user.user_id,
        UserSession.refresh_token_jti == jti, UserSession.is_active.is_(True),
    ).values(previous_jti=jti, refresh_token_jti=new_jti, last_seen_at=_utcnow()))
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(401, "Session changed. Please sign in again.")
    db.commit()
    new_access = create_access_token(user.user_id, user.role, token_ver, session_id=sid)

    record_audit(
        db,
        user_id=user.user_id,
        action="TOKEN_REFRESHED",
        resource_id=user.user_id,
        details="Issued new access & rotated refresh token",
        request=request,
    )
    return new_access, new_refresh


def refresh_access_token(db: Session, refresh_token: str, request: Request | None = None) -> str:
    """Backward-compatible wrapper returning only the new access token."""
    new_access, _new_refresh = refresh_session_tokens(db, refresh_token, request)
    return new_access


def _revoke_all_user_sessions(db: Session, user: User) -> None:
    user.token_version += 1
    now = _utcnow()
    for s in db.scalars(select(UserSession).where(UserSession.user_id == user.user_id, UserSession.is_active.is_(True))).all():
        s.is_active = False
        s.revoked_at = now
    db.commit()


def logout_user(db: Session, user: User, request: Request | None = None) -> None:
    """Revoke active JWT sessions for the user by rotating token_version and deactivating session rows."""
    _revoke_all_user_sessions(db, user)
    record_audit(
        db,
        user_id=user.user_id,
        action="USER_LOGOUT",
        resource_id=user.user_id,
        details="Session tokens revoked on logout",
        request=request,
    )


def list_user_sessions(db: Session, user: User) -> list[UserSession]:
    return list(
        db.scalars(
            select(UserSession)
            .where(UserSession.user_id == user.user_id)
            .order_by(UserSession.session_id.desc())
        ).all()
    )


def revoke_single_session(db: Session, user: User, session_id: int, request: Request | None = None) -> UserSession:
    s = db.get(UserSession, session_id)
    if s is None or s.user_id != user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    s.is_active = False
    s.revoked_at = _utcnow()
    db.commit()
    db.refresh(s)
    record_audit(
        db,
        user_id=user.user_id,
        action="SESSION_REVOKED",
        resource_id=f"user:{user.user_id}/session:{session_id}",
        details="Single device session revoked",
        request=request,
    )
    return s


def update_user_profile(
    db: Session, user: User, payload: UserProfileUpdateRequest, request: Request | None = None
) -> User:
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.phone is not None:
        user.phone = payload.phone.strip() or None
    db.commit()
    db.refresh(user)

    record_audit(
        db,
        user_id=user.user_id,
        action="PROFILE_UPDATED",
        resource_id=user.user_id,
        details="User updated own profile",
        request=request,
    )
    return user


def change_user_password(
    db: Session, user: User, payload: ChangePasswordRequest, request: Request | None = None
) -> None:
    if not verify_password(payload.current_password, user.password_hash):
        record_audit(
            db,
            user_id=user.user_id,
            action="PASSWORD_CHANGE_FAILED",
            resource_id=user.user_id,
            details="Incorrect current password",
            request=request,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    user.password_hash = hash_password(payload.new_password)
    _revoke_all_user_sessions(db, user)

    record_audit(
        db,
        user_id=user.user_id,
        action="PASSWORD_CHANGED",
        resource_id=user.user_id,
        details="User changed password and rotated session tokens",
        request=request,
    )


def deactivate_user(db: Session, user: User, request: Request | None = None) -> User:
    user.status = "inactive"
    _revoke_all_user_sessions(db, user)
    db.refresh(user)

    record_audit(
        db,
        user_id=user.user_id,
        action="USER_DEACTIVATED",
        resource_id=user.user_id,
        details="User deactivated own account",
        request=request,
    )
    return user


def admin_update_user(
    db: Session,
    *,
    admin_user: User,
    target_user_id: int,
    payload: AdminUserUpdateRequest,
    request: Request | None = None,
) -> User:
    target = db.get(User, target_user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    old_version = target.token_version
    changes: list[str] = []
    if payload.role is not None and payload.role != target.role:
        changes.append(f"role:{target.role}->{payload.role}")
        target.role = payload.role
        target.token_version += 1  # Force re-auth when role changes
    if payload.status is not None and payload.status != target.status:
        changes.append(f"status:{target.status}->{payload.status}")
        target.status = payload.status
        if payload.status != "active":
            target.token_version += 1

    if target.token_version != old_version:
        db.execute(update(UserSession).where(
            UserSession.user_id == target.user_id, UserSession.is_active.is_(True)
        ).values(is_active=False, revoked_at=_utcnow()))
    db.commit()
    db.refresh(target)

    record_audit(
        db,
        user_id=admin_user.user_id,
        action="ADMIN_USER_UPDATED",
        resource_id=target.user_id,
        details=", ".join(changes) if changes else "No changes",
        request=request,
    )
    return target


def request_password_reset(
    db: Session,
    payload: ForgotPasswordRequest,
    request: Request | None = None,
) -> str:
    """Issue a single-use HMAC-hashed 6-digit password reset OTP to the registered email."""
    settings = get_settings()
    normalized_email = payload.email.strip().lower()
    client_host = _extract_client_ip(request)
    check_rate_limit(
        f"pw_reset_req:{client_host}:{normalized_email}",
        max_requests=settings.OTP_REQUEST_RATE_LIMIT_PER_HOUR,
        window_seconds=3600,
        detail="Too many password reset OTP requests. Please try again later.",
    )

    user = db.scalar(select(User).where(User.email == normalized_email))
    generic_msg = (
        "If an active account exists for this registered email, a 6-digit password reset OTP has been sent."
    )
    if user is None or user.status != "active":
        return generic_msg

    now = _utcnow()
    # Invalidate previous unused OTPs for this user
    prior_otps = db.scalars(
        select(PasswordResetOTP).where(
            PasswordResetOTP.user_id == user.user_id,
            PasswordResetOTP.used_at.is_(None),
            PasswordResetOTP.invalidated_at.is_(None),
        )
    ).all()
    for p in prior_otps:
        p.invalidated_at = now

    otp_plain = f"{secrets.randbelow(900000) + 100000}"
    expires_min = int(settings.OTP_EXPIRE_MINUTES)
    row = PasswordResetOTP(
        user_id=user.user_id,
        email=user.email,
        otp_hash=hash_otp(otp_plain),
        expires_at=now + timedelta(minutes=expires_min),
        attempts=0,
    )
    db.add(row)
    db.flush()

    deliver_password_reset_otp(
        user_email=user.email,
        user_name=user.name,
        otp_plain=otp_plain,
        expires_minutes=expires_min,
    )
    db.commit()

    record_audit(
        db,
        user_id=user.user_id,
        action="PASSWORD_RESET_OTP_REQUESTED",
        resource_id=f"user:{user.user_id}",
        details="Password reset OTP dispatched to registered email",
        request=request,
    )
    return generic_msg


def confirm_password_reset(
    db: Session,
    payload: ResetPasswordRequest,
    request: Request | None = None,
) -> None:
    """Verify email OTP, update password, and revoke all prior user sessions."""
    settings = get_settings()
    normalized_email = payload.email.strip().lower()
    client_host = _extract_client_ip(request)
    check_rate_limit(
        f"pw_reset_verify:{client_host}:{normalized_email}",
        max_requests=settings.LOGIN_RATE_LIMIT_PER_MINUTE,
        window_seconds=60,
        detail="Too many password reset verification attempts. Please wait a minute.",
    )

    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or user.status != "active":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset code.")

    rec = db.scalar(
        select(PasswordResetOTP)
        .where(
            PasswordResetOTP.user_id == user.user_id,
            PasswordResetOTP.used_at.is_(None),
            PasswordResetOTP.invalidated_at.is_(None),
        )
        .order_by(PasswordResetOTP.reset_id.desc())
    )
    if rec is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No active password reset OTP found. Request a new code.")

    now = _utcnow()
    locked_until = _as_utc(rec.locked_until)
    if locked_until and locked_until > now:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many incorrect OTP attempts. Please wait or request a new reset code.",
        )

    expires_at = _as_utc(rec.expires_at)
    if expires_at is None or expires_at <= now:
        rec.invalidated_at = now
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password reset OTP has expired. Request a new code.")

    if not verify_otp(payload.otp, rec.otp_hash):
        rec.attempts += 1
        if rec.attempts >= int(settings.OTP_MAX_ATTEMPTS):
            rec.locked_until = now + timedelta(minutes=int(settings.OTP_LOCKOUT_MINUTES))
        db.commit()
        record_audit(
            db,
            user_id=user.user_id,
            action="PASSWORD_RESET_OTP_FAILED",
            resource_id=f"user:{user.user_id}",
            details=f"attempts={rec.attempts}",
            request=request,
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid password reset OTP.")

    # Single-use OTP consumption + password update + session revocation across all devices
    rec.used_at = now
    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    for sess in db.scalars(
        select(UserSession).where(UserSession.user_id == user.user_id, UserSession.is_active.is_(True))
    ).all():
        sess.is_active = False
        sess.revoked_at = now
    db.commit()

    record_audit(
        db,
        user_id=user.user_id,
        action="PASSWORD_RESET_COMPLETED",
        resource_id=f"user:{user.user_id}",
        details="Password reset verified via email OTP and all prior sessions revoked",
        request=request,
    )
