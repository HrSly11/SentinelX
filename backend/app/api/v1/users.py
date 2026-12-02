"""Users, roles, permissions and global active-session endpoints (contract 6.2 & 6.11)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, get_auth, require_permission
from app.schemas.auth import (
    AdminResetPassword,
    AdminSessionOut,
    PermissionOut,
    RoleCreate,
    RoleOut,
    RolePermissionsUpdate,
    RoleUpdate,
    UserCreate,
    UserOption,
    UserOut,
    UserRolesUpdate,
    UserStatusUpdate,
    UserUpdate,
)
from app.schemas.common import Page
from app.services import auth_service, serializers, user_service

router = APIRouter(tags=["Usuarios y RBAC"])


# Static path /users/options MUST precede /users/{user_id}
@router.get("/users/options", response_model=list[UserOption])
def get_user_options(
    _ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> list[UserOption]:
    return [UserOption.model_validate(u) for u in user_service.user_options(db)]


@router.get("/users", response_model=Page[UserOut])
def list_users(
    search: str | None = None,
    is_active: bool | None = None,
    role: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permission("users:read")),
    db: Session = Depends(get_db),
) -> Page[UserOut]:
    rows, total = user_service.list_users(db, search=search, is_active=is_active, role=role,
                                          page=page, page_size=page_size)
    return Page.build([serializers.user_out(u) for u in rows], total, page, page_size)


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreate,
    ctx: AuthContext = Depends(require_permission("users:write")),
    db: Session = Depends(get_db),
) -> UserOut:
    user = user_service.create_user(db, payload, ctx.actor)
    return serializers.user_out(user)


@router.get("/users/{user_id}", response_model=UserOut)
def get_user(
    user_id: int,
    _ctx: AuthContext = Depends(require_permission("users:read")),
    db: Session = Depends(get_db),
) -> UserOut:
    return serializers.user_out(user_service.get_user(db, user_id))


@router.put("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    ctx: AuthContext = Depends(require_permission("users:write")),
    db: Session = Depends(get_db),
) -> UserOut:
    return serializers.user_out(user_service.update_user(db, user_id, payload, ctx.actor))


@router.patch("/users/{user_id}/status", response_model=UserOut)
def update_user_status(
    user_id: int,
    payload: UserStatusUpdate,
    ctx: AuthContext = Depends(require_permission("users:write")),
    db: Session = Depends(get_db),
) -> UserOut:
    return serializers.user_out(user_service.set_status(db, user_id, payload.is_active, ctx.actor))


@router.put("/users/{user_id}/roles", response_model=UserOut)
def update_user_roles(
    user_id: int,
    payload: UserRolesUpdate,
    ctx: AuthContext = Depends(require_permission("users:write")),
    db: Session = Depends(get_db),
) -> UserOut:
    return serializers.user_out(user_service.set_roles(db, user_id, payload.role_ids, ctx.actor))


@router.post("/users/{user_id}/reset-password", status_code=204)
def admin_reset_password(
    user_id: int,
    payload: AdminResetPassword,
    ctx: AuthContext = Depends(require_permission("users:write")),
    db: Session = Depends(get_db),
) -> Response:
    user_service.admin_reset_password(db, user_id, payload.new_password, ctx.actor)
    return Response(status_code=204)


# --- Roles & permissions ---------------------------------------------------------------------
@router.get("/roles", response_model=list[RoleOut])
def list_roles(
    _ctx: AuthContext = Depends(require_permission("roles:read")),
    db: Session = Depends(get_db),
) -> list[RoleOut]:
    return [serializers.role_out(db, r) for r in user_service.list_roles(db)]


@router.post("/roles", response_model=RoleOut, status_code=201)
def create_role(
    payload: RoleCreate,
    ctx: AuthContext = Depends(require_permission("roles:write")),
    db: Session = Depends(get_db),
) -> RoleOut:
    role = user_service.create_role(db, payload, ctx.actor)
    return serializers.role_out(db, role)


@router.put("/roles/{role_id}", response_model=RoleOut)
def update_role(
    role_id: int,
    payload: RoleUpdate,
    ctx: AuthContext = Depends(require_permission("roles:write")),
    db: Session = Depends(get_db),
) -> RoleOut:
    role = user_service.update_role(db, role_id, payload, ctx.actor)
    return serializers.role_out(db, role)


@router.delete("/roles/{role_id}", status_code=204)
def delete_role(
    role_id: int,
    ctx: AuthContext = Depends(require_permission("roles:write")),
    db: Session = Depends(get_db),
) -> Response:
    user_service.delete_role(db, role_id, ctx.actor)
    return Response(status_code=204)


@router.put("/roles/{role_id}/permissions", response_model=RoleOut)
def set_role_permissions(
    role_id: int,
    payload: RolePermissionsUpdate,
    ctx: AuthContext = Depends(require_permission("roles:write")),
    db: Session = Depends(get_db),
) -> RoleOut:
    role = user_service.set_role_permissions(db, role_id, payload.permission_ids, ctx.actor)
    return serializers.role_out(db, role)


@router.get("/permissions", response_model=list[PermissionOut])
def list_permissions(
    _ctx: AuthContext = Depends(require_permission("roles:read")),
    db: Session = Depends(get_db),
) -> list[PermissionOut]:
    return [PermissionOut.model_validate(p) for p in user_service.list_permissions(db)]


# --- Admin sessions --------------------------------------------------------------------------
@router.get("/admin/sessions", response_model=list[AdminSessionOut])
def list_all_active_sessions(
    ctx: AuthContext = Depends(require_permission("sessions:manage")),
    db: Session = Depends(get_db),
) -> list[AdminSessionOut]:
    rows = auth_service.active_sessions(db)
    return [
        AdminSessionOut(
            id=s.id,
            user_id=s.user_id,
            username=s.user.username,
            full_name=s.user.full_name,
            ip_address=s.ip_address,
            user_agent=s.user_agent,
            created_at=s.created_at,
            last_seen_at=s.last_seen_at,
            expires_at=s.expires_at,
            current=(s.id == ctx.session_id),
        )
        for s in rows
    ]


@router.delete("/admin/sessions/{session_id}", status_code=204)
def revoke_any_session(
    session_id: int,
    ctx: AuthContext = Depends(require_permission("sessions:manage")),
    db: Session = Depends(get_db),
) -> Response:
    auth_service.revoke_session(db, session_id, ctx.actor)
    return Response(status_code=204)
