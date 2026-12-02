"""Authentication: login with lockout, refresh rotation, logout, password reset and sessions."""

from __future__ import annotations

import logging
import smtplib
from datetime import timedelta
from email.message import EmailMessage

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, UnauthorizedError, ValidationAppError
from app.core.security import (create_token, decode_token, dummy_verify, generate_token, hash_password, new_jti,
                               sha256_hex, utcnow, verify_password)
from app.models import PasswordResetToken, User, UserSession
from app.services import audit, config_service
from app.services.audit import Actor

logger = logging.getLogger("sentinelx.auth")


def _issue_tokens(db: Session, user: User, session: UserSession) -> tuple[str, str, int]:
    """Create an access/refresh pair bound to ``session`` (rotates the session jti)."""
    settings = get_settings()
    session.jti = new_jti()
    refresh, refresh_exp, _ = create_token(user.id, session.id, "refresh", jti=session.jti)
    session.expires_at = refresh_exp
    access, _, _ = create_token(user.id, session.id, "access")
    db.flush()
    return access, refresh, settings.jwt_access_minutes * 60


def login(db: Session, username: str, password: str, actor: Actor) -> tuple[User, str, str, int]:
    """Authenticate credentials. Records success/failure/denied in the audit log."""
    user = db.execute(select(User).where(func.lower(User.username) == username.strip().lower())).scalar_one_or_none()
    now = utcnow()
    who = Actor(user_id=user.id if user else None, username=user.username if user else username[:64],
                ip_address=actor.ip_address, user_agent=actor.user_agent)
    if user is None:
        dummy_verify()
        audit.record_isolated(module="auth", action="login", actor=who, result="failure",
                              details={"reason": "unknown_user"})
        raise UnauthorizedError("Credenciales inválidas")
    if user.locked_until and user.locked_until > now:
        audit.record_isolated(module="auth", action="login", actor=who, result="denied",
                              details={"reason": "account_locked", "locked_until": user.locked_until.isoformat()})
        raise UnauthorizedError("La cuenta está bloqueada temporalmente por intentos fallidos")
    if not verify_password(password, user.password_hash):
        max_failed = int(config_service.get_value(db, "security.max_failed_logins"))
        lock_minutes = int(config_service.get_value(db, "security.lockout_minutes"))
        user.failed_login_attempts += 1
        details: dict[str, object] = {"reason": "bad_password", "failed_attempts": user.failed_login_attempts}
        if user.failed_login_attempts >= max_failed:
            user.locked_until = now + timedelta(minutes=lock_minutes)
            user.failed_login_attempts = 0
            details["locked_until"] = user.locked_until.isoformat()
        db.commit()
        audit.record_isolated(module="auth", action="login", actor=who, result="failure", details=details)
        raise UnauthorizedError("Credenciales inválidas")
    if not user.is_active:
        audit.record_isolated(module="auth", action="login", actor=who, result="denied",
                              details={"reason": "inactive_user"})
        raise UnauthorizedError("El usuario está desactivado")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    session = UserSession(user_id=user.id, jti=new_jti(), ip_address=actor.ip_address, user_agent=actor.user_agent,
                          expires_at=now + timedelta(days=get_settings().jwt_refresh_days), last_seen_at=now)
    db.add(session)
    db.flush()
    access, refresh, expires_in = _issue_tokens(db, user, session)
    audit.record(db, module="auth", action="login", actor=who, entity_type="session", entity_id=session.id)
    return user, access, refresh, expires_in


def refresh(db: Session, refresh_token: str, actor: Actor) -> tuple[User, str, str, int]:
    """Rotate a refresh token. Reuse of an old token revokes the session."""
    claims = decode_token(refresh_token, "refresh")
    if claims is None:
        raise UnauthorizedError("Token de actualización inválido o expirado")
    session = db.get(UserSession, claims.session_id)
    now = utcnow()
    if session is None or session.revoked_at is not None or session.expires_at <= now:
        raise UnauthorizedError("La sesión expiró o fue revocada")
    if session.jti != claims.jti:
        session.revoked_at = now
        db.commit()
        audit.record_isolated(module="auth", action="token_refresh", result="denied",
                              actor=Actor(user_id=session.user_id, username=session.user.username,
                                          ip_address=actor.ip_address, user_agent=actor.user_agent),
                              details={"reason": "refresh_token_reuse", "session_id": session.id})
        raise UnauthorizedError("Token de actualización reutilizado; la sesión fue revocada")
    user = session.user
    if not user.is_active:
        raise UnauthorizedError("El usuario está desactivado")
    session.last_seen_at = now
    access, new_refresh, expires_in = _issue_tokens(db, user, session)
    return user, access, new_refresh, expires_in


def logout(db: Session, session_id: int, actor: Actor) -> None:
    """Revoke the current session."""
    session = db.get(UserSession, session_id)
    if session and session.revoked_at is None:
        session.revoked_at = utcnow()
    audit.record(db, module="auth", action="logout", actor=actor, entity_type="session", entity_id=session_id)


def change_password(db: Session, user: User, current: str, new: str, actor: Actor, keep_session_id: int) -> None:
    """Change own password and revoke all other sessions."""
    if not verify_password(current, user.password_hash):
        audit.record_isolated(module="auth", action="password_change", actor=actor, result="failure",
                              details={"reason": "bad_current_password"})
        raise ValidationAppError("La contraseña actual no es correcta")
    user.password_hash = hash_password(new)
    db.execute(update(UserSession).where(UserSession.user_id == user.id, UserSession.id != keep_session_id,
                                         UserSession.revoked_at.is_(None)).values(revoked_at=utcnow()))
    audit.record(db, module="auth", action="password_change", actor=actor, entity_type="user", entity_id=user.id)


def request_password_reset(db: Session, email: str, actor: Actor) -> None:
    """Create a single-use reset token and deliver it (SMTP or technical log)."""
    user = db.execute(select(User).where(func.lower(User.email) == email.strip().lower())).scalar_one_or_none()
    audit.record(db, module="auth", action="password_reset_request", actor=actor,
                 result="success" if user else "failure",
                 details={"email": email, "user_found": bool(user)})
    if user is None or not user.is_active:
        return
    settings = get_settings()
    token = generate_token(32)
    db.add(PasswordResetToken(user_id=user.id, token_hash=sha256_hex(token),
                              expires_at=utcnow() + timedelta(minutes=settings.password_reset_minutes)))
    db.flush()
    link = f"{settings.frontend_url.rstrip('/')}/reset-password?token={token}"
    if settings.smtp_host:
        try:
            _send_reset_email(user.email, link)
            return
        except (OSError, smtplib.SMTPException):
            logger.exception("password_reset_email_failed", extra={"user_id": user.id})
    # No SMTP configured: development delivery through the technical log (documented behaviour).
    logger.warning("password_reset_link_dev_delivery", extra={"user_id": user.id, "reset_link": link})


def _send_reset_email(to: str, link: str) -> None:
    settings = get_settings()
    msg = EmailMessage()
    msg["Subject"] = "SentinelX - Recuperación de contraseña"
    msg["From"] = settings.smtp_from
    msg["To"] = to
    msg.set_content(f"Para restablecer su contraseña ingrese al siguiente enlace (válido por "
                    f"{settings.password_reset_minutes} minutos):\n\n{link}\n\nSi no solicitó el cambio, ignore "
                    f"este mensaje.")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(msg)


def confirm_password_reset(db: Session, token: str, new_password: str, actor: Actor) -> None:
    """Consume a reset token, set the password and revoke all sessions."""
    row = db.execute(select(PasswordResetToken).where(PasswordResetToken.token_hash == sha256_hex(token))
                     ).scalar_one_or_none()
    now = utcnow()
    if row is None or row.used_at is not None or row.expires_at <= now:
        audit.record_isolated(module="auth", action="password_reset_confirm", actor=actor, result="failure",
                              details={"reason": "invalid_or_expired_token"})
        raise ValidationAppError("El enlace de recuperación es inválido o expiró")
    user = db.get(User, row.user_id)
    if user is None:
        raise NotFoundError("Usuario no encontrado")
    row.used_at = now
    user.password_hash = hash_password(new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    db.execute(update(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
               .values(revoked_at=now))
    audit.record(db, module="auth", action="password_reset_confirm",
                 actor=Actor(user_id=user.id, username=user.username, ip_address=actor.ip_address,
                             user_agent=actor.user_agent), entity_type="user", entity_id=user.id)


def active_sessions(db: Session, user_id: int | None = None) -> list[UserSession]:
    """Non-revoked, non-expired sessions (optionally for one user)."""
    stmt = select(UserSession).where(UserSession.revoked_at.is_(None), UserSession.expires_at > utcnow())
    if user_id is not None:
        stmt = stmt.where(UserSession.user_id == user_id)
    return list(db.execute(stmt.order_by(UserSession.last_seen_at.desc().nulls_last())).scalars())


def revoke_session(db: Session, session_id: int, actor: Actor, owner_id: int | None = None) -> None:
    """Revoke a session; when ``owner_id`` is given it must own the session."""
    session = db.get(UserSession, session_id)
    if session is None or (owner_id is not None and session.user_id != owner_id):
        raise NotFoundError("Sesión no encontrada")
    if session.revoked_at is None:
        session.revoked_at = utcnow()
    audit.record(db, module="sessions", action="revoke", actor=actor, entity_type="session", entity_id=session_id,
                 details={"user_id": session.user_id})
