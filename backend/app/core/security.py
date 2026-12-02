"""Password hashing, password policy, JWT and opaque token helpers."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.core.config import get_settings

PASSWORD_MIN_LENGTH = 10
_BCRYPT_MAX_BYTES = 72


def utcnow() -> datetime:
    """Timezone-aware current UTC time."""
    return datetime.now(timezone.utc)


def hash_password(password: str) -> str:
    """Hash a password with bcrypt (12 rounds)."""
    data = password.encode("utf-8")[:_BCRYPT_MAX_BYTES]
    return bcrypt.hashpw(data, bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, password_hash: str | None) -> bool:
    """Constant-time bcrypt verification; False on malformed hashes."""
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8")[:_BCRYPT_MAX_BYTES], password_hash.encode("ascii"))
    except ValueError:
        return False


_DUMMY_HASH = bcrypt.hashpw(b"timing-equalizer", bcrypt.gensalt(rounds=12)).decode("ascii")


def dummy_verify() -> None:
    """Spend bcrypt time for unknown users to reduce user-enumeration timing leaks."""
    verify_password("invalid-password", _DUMMY_HASH)


def password_policy_errors(password: str) -> list[str]:
    """Return the list of unmet password-policy rules (empty when valid)."""
    errors: list[str] = []
    if len(password) < PASSWORD_MIN_LENGTH:
        errors.append(f"Debe tener al menos {PASSWORD_MIN_LENGTH} caracteres")
    if not re.search(r"[A-Z]", password):
        errors.append("Debe incluir al menos una letra mayúscula")
    if not re.search(r"[a-z]", password):
        errors.append("Debe incluir al menos una letra minúscula")
    if not re.search(r"\d", password):
        errors.append("Debe incluir al menos un dígito")
    if not re.search(r"[^A-Za-z0-9]", password):
        errors.append("Debe incluir al menos un símbolo")
    return errors


def sha256_hex(value: str) -> str:
    """SHA-256 hex digest of a UTF-8 string."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    """Timing-safe string comparison."""
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def generate_token(nbytes: int = 32) -> str:
    """URL-safe random token."""
    return secrets.token_urlsafe(nbytes)


def new_jti() -> str:
    """Unique JWT identifier."""
    return uuid.uuid4().hex


@dataclass(frozen=True)
class TokenClaims:
    """Decoded and validated JWT claims."""

    user_id: int
    session_id: int
    jti: str
    token_type: str
    expires_at: datetime


def create_token(user_id: int, session_id: int, token_type: str, jti: str | None = None,
                 lifetime: timedelta | None = None) -> tuple[str, datetime, str]:
    """Create a signed JWT. Returns ``(token, expires_at, jti)``."""
    settings = get_settings()
    now = utcnow()
    if lifetime is None:
        lifetime = (timedelta(minutes=settings.jwt_access_minutes) if token_type == "access"
                    else timedelta(days=settings.jwt_refresh_days))
    expires_at = now + lifetime
    jti = jti or new_jti()
    payload: dict[str, Any] = {
        "sub": str(user_id), "sid": session_id, "jti": jti, "type": token_type,
        "iat": int(now.timestamp()), "exp": int(expires_at.timestamp()), "iss": "sentinelx",
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, expires_at, jti


def decode_token(token: str, expected_type: str) -> TokenClaims | None:
    """Validate signature, expiry, issuer and type. Returns None when invalid."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm],
                             issuer="sentinelx", options={"require": ["exp", "sub", "jti", "type", "sid"]})
    except jwt.PyJWTError:
        return None
    if payload.get("type") != expected_type:
        return None
    try:
        return TokenClaims(
            user_id=int(payload["sub"]), session_id=int(payload["sid"]), jti=str(payload["jti"]),
            token_type=expected_type,
            expires_at=datetime.fromtimestamp(int(payload["exp"]), tz=timezone.utc),
        )
    except (TypeError, ValueError):
        return None
