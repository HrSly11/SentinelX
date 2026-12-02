"""FastAPI dependencies: authentication context, RBAC guards and service-key auth."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.permissions import permission_module
from app.core.security import constant_time_equals, decode_token, utcnow
from app.models import User, UserSession
from app.services import audit
from app.services.audit import Actor

bearer_scheme = HTTPBearer(auto_error=False, description="JWT de acceso")
_LAST_SEEN_THROTTLE = timedelta(seconds=60)


def client_ip(request: Request) -> str | None:
    """Client IP as seen by the ASGI server (proxy headers handled by uvicorn)."""
    return request.client.host if request.client else None


def client_user_agent(request: Request) -> str | None:
    """Truncated User-Agent header."""
    ua = request.headers.get("user-agent")
    return ua[:512] if ua else None


def request_actor(request: Request) -> Actor:
    """Anonymous actor carrying only network information."""
    return Actor(ip_address=client_ip(request), user_agent=client_user_agent(request))


@dataclass
class AuthContext:
    """Authenticated principal for the current request."""

    user: User
    session_id: int
    ip_address: str | None
    user_agent: str | None
    permissions: frozenset[str] = field(default_factory=frozenset)

    @property
    def actor(self) -> Actor:
        return Actor(user_id=self.user.id, username=self.user.username, ip_address=self.ip_address,
                     user_agent=self.user_agent)

    def has(self, permission: str) -> bool:
        return permission in self.permissions


def get_auth(request: Request, db: Session = Depends(get_db),
             credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> AuthContext:
    """Validate the bearer token and its backing session."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Se requiere autenticación", headers={"WWW-Authenticate": "Bearer"})
    claims = decode_token(credentials.credentials, "access")
    if claims is None:
        raise UnauthorizedError("Token inválido o expirado", headers={"WWW-Authenticate": "Bearer"})
    session = db.get(UserSession, claims.session_id)
    now = utcnow()
    if (session is None or session.user_id != claims.user_id or session.revoked_at is not None
            or session.expires_at <= now):
        raise UnauthorizedError("La sesión expiró o fue revocada", headers={"WWW-Authenticate": "Bearer"})
    user = session.user
    if not user.is_active:
        raise UnauthorizedError("Usuario inactivo", headers={"WWW-Authenticate": "Bearer"})
    if session.last_seen_at is None or now - session.last_seen_at > _LAST_SEEN_THROTTLE:
        session.last_seen_at = now
    return AuthContext(user=user, session_id=session.id, ip_address=client_ip(request),
                       user_agent=client_user_agent(request), permissions=frozenset(user.permission_codes))


def require_permission(*permissions: str) -> Callable[..., AuthContext]:
    """Dependency factory enforcing that the user holds all given permissions."""

    def _guard(request: Request, ctx: AuthContext = Depends(get_auth)) -> AuthContext:
        missing = [p for p in permissions if not ctx.has(p)]
        if missing:
            audit.record_isolated(
                module=permission_module(missing[0]), action="access_denied", actor=ctx.actor, result="denied",
                details={"path": request.url.path, "method": request.method, "required": missing},
            )
            raise ForbiddenError("No tiene permisos para realizar esta acción", details={"required": missing})
        return ctx

    _guard.__name__ = f"require_{'_'.join(p.replace(':', '_') for p in permissions)}"
    return _guard


def require_service_key(x_service_key: str | None = Header(default=None, alias="X-Service-Key")) -> None:
    """Authenticate automation clients (n8n) with the shared service key."""
    expected = get_settings().service_api_key
    if not expected or not x_service_key or not constant_time_equals(x_service_key, expected):
        raise UnauthorizedError("Clave de servicio inválida")
