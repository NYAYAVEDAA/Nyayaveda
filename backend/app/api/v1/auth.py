"""API routes for Module 1 & Phase 10: Cookie/JWT Auth, Refresh Rotation, CSRF & Session Management."""

import hmac
from datetime import datetime, timedelta, timezone
import secrets

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.permissions import get_current_user
from app.db.models import User
from app.db.session import get_db
from app.schemas.auth import (
    AccessTokenResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    RefreshTokenRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserRegisterRequest,
    UserResponse,
    UserSessionResponse,
)
from app.services.auth_service import (
    authenticate_user,
    change_user_password,
    confirm_password_reset,
    deactivate_user,
    list_user_sessions,
    logout_user,
    refresh_session_tokens,
    register_user,
    request_password_reset,
    revoke_single_session,
    update_user_profile,
)

router = APIRouter(prefix="/auth", tags=["Module 1 & Phase 10: Authentication, Cookies & Sessions"])


def _set_auth_cookies(response: Response, *, access_token: str, refresh_token: str | None = None) -> None:
    settings = get_settings()
    if not settings.COOKIE_AUTH_ENABLED:
        return
    secure_flag = settings.COOKIE_SECURE or (settings.ENVIRONMENT == "production")
    response.set_cookie(
        key="nyaya_access_token",
        value=access_token,
        httponly=True,
        secure=secure_flag,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    if refresh_token:
        response.set_cookie(
            key="nyaya_refresh_token",
            value=refresh_token,
            httponly=True,
            secure=secure_flag,
            samesite=settings.COOKIE_SAMESITE,
            max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
            path="/api/v1/auth",
        )
    response.set_cookie(
        key="nyaya_csrf_token",
        value=secrets.token_urlsafe(32),
        httponly=False,
        secure=secure_flag,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("nyaya_access_token", path="/")
    response.delete_cookie("nyaya_refresh_token", path="/api/v1/auth")
    response.delete_cookie("nyaya_csrf_token", path="/")


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    user, access_token, refresh_token = register_user(db, payload, request)
    _set_auth_cookies(response, access_token=access_token, refresh_token=refresh_token)
    if get_settings().COOKIE_AUTH_ENABLED and request.headers.get("X-Session-Mode") == "cookie":
        return TokenResponse(user=user)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=user)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: UserLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    user, access_token, refresh_token = authenticate_user(db, payload, request)
    _set_auth_cookies(response, access_token=access_token, refresh_token=refresh_token)
    if get_settings().COOKIE_AUTH_ENABLED and request.headers.get("X-Session-Mode") == "cookie":
        return TokenResponse(user=user)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=user)


@router.post("/refresh", response_model=AccessTokenResponse)
def refresh(
    request: Request,
    response: Response,
    payload: RefreshTokenRequest | None = Body(default=None),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    explicit_refresh = payload.refresh_token if payload else None
    cookie_refresh = request.cookies.get("nyaya_refresh_token") if settings.COOKIE_AUTH_ENABLED else None
    if not explicit_refresh and cookie_refresh and settings.CSRF_ENFORCE_FOR_COOKIES:
        csrf_cookie = request.cookies.get("nyaya_csrf_token") or ""
        csrf_header = request.headers.get("X-CSRF-Token") or ""
        if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
            record_audit(
                db,
                user_id=None,
                action="CSRF_VALIDATION_FAILED",
                resource_id=request.url.path,
                details="method=POST refresh_cookie",
                request=request,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF validation failed.",
            )
    raw_refresh = explicit_refresh or cookie_refresh
    if not raw_refresh:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token missing.")
    new_access, new_refresh = refresh_session_tokens(db, raw_refresh, request)
    _set_auth_cookies(response, access_token=new_access, refresh_token=new_refresh)
    if settings.COOKIE_AUTH_ENABLED and request.headers.get("X-Session-Mode") == "cookie":
        return AccessTokenResponse()
    return AccessTokenResponse(access_token=new_access, refresh_token=new_refresh)


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: UserProfileUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return update_user_profile(db, current_user, payload, request)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    response: Response,
    payload: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    change_user_password(db, current_user, payload, request)
    _clear_auth_cookies(response)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Send a 6-digit password reset OTP to any user's registered email address."""
    msg = request_password_reset(db, payload, request)
    return ForgotPasswordResponse(message=msg)


@router.post("/reset-password", response_model=ForgotPasswordResponse)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Verify the email OTP and set a new strong password for any registered user."""
    confirm_password_reset(db, payload, request)
    _clear_auth_cookies(response)
    return ForgotPasswordResponse(message="Password has been reset successfully. Please sign in with your new password.")


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    logout_user(db, current_user, request)
    _clear_auth_cookies(response)


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all_devices(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    logout_user(db, current_user, request)
    _clear_auth_cookies(response)


@router.get("/sessions", response_model=list[UserSessionResponse])
def get_sessions(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(minutes=get_settings().SESSION_IDLE_MINUTES)
    result = []
    for session in list_user_sessions(db, current_user):
        item = UserSessionResponse.model_validate(session)
        item.current = item.session_id == request.state.device_id
        item.expired = item.is_active and (
            item.last_seen_at.replace(tzinfo=timezone.utc) <= cutoff or
            item.expires_at.replace(tzinfo=timezone.utc) <= now
        )
        item.is_active = item.is_active and not item.expired
        result.append(item)
    return result


@router.post("/sessions/{session_id}/revoke", response_model=UserSessionResponse)
def revoke_session(
    session_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return revoke_single_session(db, current_user, session_id, request)


@router.post("/deactivate", response_model=UserResponse)
def deactivate_account(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    u = deactivate_user(db, current_user, request)
    _clear_auth_cookies(response)
    return u


@router.post("/lock", status_code=204)
def lock_current_device(
    request: Request, response: Response, current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """End the current device session without signing out other devices."""
    revoke_single_session(db, current_user, request.state.device_id, request)
    _clear_auth_cookies(response)
