"""User, role and permission administration."""

from __future__ import annotations

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.security import hash_password, utcnow
from app.models import Permission, Role, User, UserSession, user_roles
from app.repositories.base import like_pattern, paginate
from app.schemas.auth import RoleCreate, RoleUpdate, UserCreate, UserUpdate
from app.services import audit
from app.services.audit import Actor


def get_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Usuario no encontrado")
    return user


def list_users(db: Session, search: str | None, is_active: bool | None, role: str | None,
               page: int, page_size: int) -> tuple[list[User], int]:
    stmt = select(User)
    if search:
        p = like_pattern(search.strip())
        stmt = stmt.where(or_(User.username.ilike(p), User.email.ilike(p), User.full_name.ilike(p)))
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    if role:
        stmt = stmt.where(User.id.in_(select(user_roles.c.user_id).join(Role, Role.id == user_roles.c.role_id)
                                      .where(Role.name == role)))
    return paginate(db, stmt.order_by(User.username), page, page_size)


def _roles_by_ids(db: Session, role_ids: list[int]) -> list[Role]:
    roles = list(db.execute(select(Role).where(Role.id.in_(role_ids))).scalars()) if role_ids else []
    if len(roles) != len(set(role_ids)):
        raise ValidationAppError("Uno o más roles no existen")
    return roles


def _ensure_unique(db: Session, username: str | None, email: str, exclude_id: int | None = None) -> None:
    conds = [func.lower(User.email) == email.lower()]
    if username:
        conds.append(func.lower(User.username) == username.lower())
    stmt = select(User).where(or_(*conds))
    if exclude_id:
        stmt = stmt.where(User.id != exclude_id)
    if db.execute(stmt).first():
        raise ConflictError("Ya existe un usuario con ese nombre de usuario o correo")


def create_user(db: Session, data: UserCreate, actor: Actor) -> User:
    _ensure_unique(db, data.username, data.email)
    user = User(username=data.username, email=data.email.lower(), full_name=data.full_name,
                password_hash=hash_password(data.password), is_active=data.is_active,
                roles=_roles_by_ids(db, data.role_ids))
    db.add(user)
    db.flush()
    audit.record(db, module="users", action="create", actor=actor, entity_type="user", entity_id=user.id,
                 details={"username": user.username, "roles": user.role_names, "is_active": user.is_active})
    return user


def update_user(db: Session, user_id: int, data: UserUpdate, actor: Actor) -> User:
    user = get_user(db, user_id)
    _ensure_unique(db, None, data.email, exclude_id=user.id)
    before = {"email": user.email, "full_name": user.full_name}
    user.email, user.full_name = data.email.lower(), data.full_name
    db.flush()
    audit.record(db, module="users", action="update", actor=actor, entity_type="user", entity_id=user.id,
                 details={"before": before, "after": {"email": user.email, "full_name": user.full_name}})
    return user


def set_status(db: Session, user_id: int, is_active: bool, actor: Actor) -> User:
    user = get_user(db, user_id)
    if user.id == actor.user_id and not is_active:
        raise ValidationAppError("No puede desactivar su propia cuenta")
    user.is_active = is_active
    if not is_active:
        db.execute(update(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
                   .values(revoked_at=utcnow()))
    db.flush()
    audit.record(db, module="users", action="status_change", actor=actor, entity_type="user", entity_id=user.id,
                 details={"is_active": is_active})
    return user


def set_roles(db: Session, user_id: int, role_ids: list[int], actor: Actor) -> User:
    user = get_user(db, user_id)
    before = user.role_names
    roles = _roles_by_ids(db, role_ids)
    if user.id == actor.user_id and "admin" in before and "admin" not in {r.name for r in roles}:
        raise ValidationAppError("No puede quitarse a sí mismo el rol de Administrador")
    user.roles = roles
    db.flush()
    audit.record(db, module="users", action="role_change", actor=actor, entity_type="user", entity_id=user.id,
                 details={"before": before, "after": user.role_names})
    return user


def admin_reset_password(db: Session, user_id: int, new_password: str, actor: Actor) -> None:
    user = get_user(db, user_id)
    user.password_hash = hash_password(new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    db.execute(update(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
               .values(revoked_at=utcnow()))
    audit.record(db, module="users", action="password_reset", actor=actor, entity_type="user", entity_id=user.id)


def user_options(db: Session) -> list[User]:
    return list(db.execute(select(User).where(User.is_active.is_(True)).order_by(User.full_name)).scalars())


# --- Roles ------------------------------------------------------------------------------------
def list_roles(db: Session) -> list[Role]:
    return list(db.execute(select(Role).order_by(Role.id)).scalars())


def get_role(db: Session, role_id: int) -> Role:
    role = db.get(Role, role_id)
    if role is None:
        raise NotFoundError("Rol no encontrado")
    return role


def _permissions_by_ids(db: Session, ids: list[int]) -> list[Permission]:
    perms = list(db.execute(select(Permission).where(Permission.id.in_(ids))).scalars()) if ids else []
    if len(perms) != len(set(ids)):
        raise ValidationAppError("Uno o más permisos no existen")
    return perms


def create_role(db: Session, data: RoleCreate, actor: Actor) -> Role:
    if db.execute(select(Role).where(Role.name == data.name)).first():
        raise ConflictError("Ya existe un rol con ese nombre")
    role = Role(name=data.name, display_name=data.display_name, description=data.description, is_system=False,
                permissions=_permissions_by_ids(db, data.permission_ids))
    db.add(role)
    db.flush()
    audit.record(db, module="roles", action="create", actor=actor, entity_type="role", entity_id=role.id,
                 details={"name": role.name, "permissions": [p.code for p in role.permissions]})
    return role


def update_role(db: Session, role_id: int, data: RoleUpdate, actor: Actor) -> Role:
    role = get_role(db, role_id)
    role.display_name, role.description = data.display_name, data.description
    db.flush()
    audit.record(db, module="roles", action="update", actor=actor, entity_type="role", entity_id=role.id,
                 details={"display_name": role.display_name})
    return role


def delete_role(db: Session, role_id: int, actor: Actor) -> None:
    role = get_role(db, role_id)
    if role.is_system:
        raise ConflictError("Los roles del sistema no se pueden eliminar")
    used = db.execute(select(func.count()).select_from(user_roles).where(user_roles.c.role_id == role.id)).scalar_one()
    if used:
        raise ConflictError("El rol tiene usuarios asignados")
    audit.record(db, module="roles", action="delete", actor=actor, entity_type="role", entity_id=role.id,
                 details={"name": role.name})
    db.delete(role)
    db.flush()


def set_role_permissions(db: Session, role_id: int, permission_ids: list[int], actor: Actor) -> Role:
    role = get_role(db, role_id)
    before = [p.code for p in role.permissions]
    perms = _permissions_by_ids(db, permission_ids)
    if role.name == "admin" and {p.code for p in perms} != {p.code for p in db.execute(select(Permission)).scalars()}:
        raise ValidationAppError("El rol Administrador debe conservar todos los permisos")
    role.permissions = perms
    db.flush()
    audit.record(db, module="roles", action="permission_change", actor=actor, entity_type="role", entity_id=role.id,
                 details={"before": before, "after": [p.code for p in role.permissions]})
    return role


def list_permissions(db: Session) -> list[Permission]:
    return list(db.execute(select(Permission).order_by(Permission.module, Permission.code)).scalars())
