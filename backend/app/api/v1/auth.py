"""Authentication, profile, password reset and own-session endpoints (contract 6.1)."""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import AuthContext, client_ip, get_auth, request_actor
from app.core.exceptions import RateLimitedError
from app.core.ratelimit import SlidingWindowLimiter
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshRequest,
    TokenResponse,
    UpdateMeRequest,
    UserMe,
    UserSessionOut,
    UserUpdate,
)
from app.schemas.common import MessageResponse
from app.services import auth_service, serializers, user_service

router = APIRouter(prefix="/auth", tags=["Autenticación"])
login_limiter = SlidingWindowLimiter(limit=get_settings().login_rate_limit_per_minute, window_seconds=60.0)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    ip_key = client_ip(request) or "unknown"
    allowed, retry_after = login_limiter.hit(ip_key)
    if not allowed:
        raise RateLimitedError(headers={"Retry-After": str(retry_after)})
    user, access, refresh, expires_in = auth_service.login(
        db, payload.username, payload.password, request_actor(request)
    )
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        token_type="bearer",
        expires_in=expires_in,
        user=serializers.user_me(user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    user, access, refresh, expires_in = auth_service.refresh(db, payload.refresh_token, request_actor(request))
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        token_type="bearer",
        expires_in=expires_in,
        user=serializers.user_me(user),
    )


@router.post("/logout", status_code=204)
def logout(
    _payload: LogoutRequest | None = Body(default=None),
    ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> Response:
    auth_service.logout(db, ctx.session_id, ctx.actor)
    return Response(status_code=204)


@router.get("/me", response_model=UserMe)
def get_me(ctx: AuthContext = Depends(get_auth)) -> UserMe:
    return serializers.user_me(ctx.user)


@router.put("/me", response_model=UserMe)
def update_me(
    payload: UpdateMeRequest,
    ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> UserMe:
    updated = user_service.update_user(
        db, ctx.user.id, UserUpdate(email=payload.email, full_name=payload.full_name), ctx.actor
    )
    return serializers.user_me(updated)


@router.post("/me/password", status_code=204)
def change_password(
    payload: ChangePasswordRequest,
    ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> Response:
    auth_service.change_password(
        db, ctx.user, payload.current_password, payload.new_password, ctx.actor, keep_session_id=ctx.session_id
    )
    return Response(status_code=204)


@router.post("/password-reset/request", status_code=202, response_model=MessageResponse)
def request_password_reset(
    payload: PasswordResetRequest, request: Request, db: Session = Depends(get_db)
) -> MessageResponse:
    auth_service.request_password_reset(db, payload.email, request_actor(request))
    return MessageResponse(
        message="Si el correo electrónico está registrado, se enviaron las instrucciones de recuperación."
    )


@router.post("/password-reset/confirm", status_code=204)
def confirm_password_reset(
    payload: PasswordResetConfirm, request: Request, db: Session = Depends(get_db)
) -> Response:
    auth_service.confirm_password_reset(db, payload.token, payload.new_password, request_actor(request))
    return Response(status_code=204)


@router.get("/sessions", response_model=list[UserSessionOut])
def list_my_sessions(
    ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> list[UserSessionOut]:
    rows = auth_service.active_sessions(db, user_id=ctx.user.id)
    return [
        UserSessionOut(
            id=s.id,
            ip_address=s.ip_address,
            user_agent=s.user_agent,
            created_at=s.created_at,
            last_seen_at=s.last_seen_at,
            expires_at=s.expires_at,
            current=(s.id == ctx.session_id),
        )
        for s in rows
    ]


@router.delete("/sessions/{session_id}", status_code=204)
def revoke_my_session(
    session_id: int,
    ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> Response:
    auth_service.revoke_session(db, session_id, ctx.actor, owner_id=ctx.user.id)
    return Response(status_code=204)
