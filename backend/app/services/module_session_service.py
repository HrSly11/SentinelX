"""Module navigation session tracking and audit log querying."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import and_, distinct, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import utcnow
from app.models import AuditLog, User, UserModuleSession
from app.repositories.base import like_pattern, paginate
from app.schemas.platform import AuditFilters, ModuleSessionOut
from app.services import audit
from app.services.audit import Actor


def enter_module(db: Session, module: str, actor: Actor) -> UserModuleSession:
    """Open a module navigation session and record ``module_enter`` in the audit log."""
    assert actor.user_id is not None
    now = utcnow()
    ms = UserModuleSession(
        user_id=actor.user_id,
        module=module,
        entered_at=now,
        ip_address=actor.ip_address,
        created_at=now,
    )
    db.add(ms)
    db.flush()
    audit.record(
        db,
        module=module,
        action="module_enter",
        actor=actor,
        entity_type="module_session",
        entity_id=ms.id,
    )
    return ms


def exit_module(db: Session, session_id: int, actor: Actor) -> UserModuleSession:
    """Close a module navigation session owned by the caller and record ``module_exit``."""
    ms = db.get(UserModuleSession, session_id)
    if ms is None:
        raise NotFoundError("Sesión de módulo no encontrada")
    if ms.user_id != actor.user_id:
        raise ForbiddenError("No puede cerrar la sesión de módulo de otro usuario")

    if ms.exited_at is None:
        now = utcnow()
        ms.exited_at = now
        ms.duration_seconds = max(0, int((now - ms.entered_at).total_seconds()))
        db.flush()
        audit.record(
            db,
            module=ms.module,
            action="module_exit",
            actor=actor,
            entity_type="module_session",
            entity_id=ms.id,
            details={"duration_seconds": ms.duration_seconds},
        )
    return ms


def list_module_sessions(
    db: Session,
    user_id: int | None,
    module: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
    page: int,
    page_size: int,
) -> tuple[list[ModuleSessionOut], int]:
    """Paginated list of module sessions joined with usernames."""
    conds = []
    if user_id is not None:
        conds.append(UserModuleSession.user_id == user_id)
    if module:
        conds.append(UserModuleSession.module == module)
    if date_from:
        conds.append(UserModuleSession.entered_at >= date_from)
    if date_to:
        conds.append(UserModuleSession.entered_at <= date_to)

    base_stmt = select(UserModuleSession).join(User, User.id == UserModuleSession.user_id)
    if conds:
        base_stmt = base_stmt.where(and_(*conds))
    rows, total = paginate(
        db,
        base_stmt.order_by(UserModuleSession.entered_at.desc(), UserModuleSession.id.desc()),
        page,
        page_size,
    )
    user_ids = {r.user_id for r in rows}
    usernames: dict[int, str] = {}
    if user_ids:
        usernames = {
            uid: uname
            for uid, uname in db.execute(select(User.id, User.username).where(User.id.in_(user_ids))).all()
        }
    items = [
        ModuleSessionOut(
            id=r.id,
            user_id=r.user_id,
            username=usernames.get(r.user_id, f"user-{r.user_id}"),
            module=r.module,
            entered_at=r.entered_at,
            exited_at=r.exited_at,
            duration_seconds=r.duration_seconds,
            ip_address=r.ip_address,
        )
        for r in rows
    ]
    return items, total


def _build_audit_logs_stmt(
    user_id: int | None,
    username: str | None,
    module: str | None,
    action: str | None,
    result: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
):
    conds = []
    if user_id is not None:
        conds.append(AuditLog.user_id == user_id)
    if username:
        conds.append(AuditLog.username.ilike(like_pattern(username.strip())))
    if module:
        conds.append(AuditLog.module == module)
    if action:
        conds.append(AuditLog.action == action)
    if result:
        conds.append(AuditLog.result == result)
    if date_from:
        conds.append(AuditLog.created_at >= date_from)
    if date_to:
        conds.append(AuditLog.created_at <= date_to)

    stmt = select(AuditLog)
    if conds:
        stmt = stmt.where(and_(*conds))
    return stmt.order_by(AuditLog.id.desc())


def list_audit_logs(
    db: Session,
    user_id: int | None,
    username: str | None,
    module: str | None,
    action: str | None,
    result: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
    page: int,
    page_size: int,
) -> tuple[list[AuditLog], int]:
    """Paginated query for immutable audit log entries."""
    stmt = _build_audit_logs_stmt(
        user_id=user_id,
        username=username,
        module=module,
        action=action,
        result=result,
        date_from=date_from,
        date_to=date_to,
    )
    return paginate(db, stmt, page, page_size)


def export_audit_logs(
    db: Session,
    *,
    user_id: int | None = None,
    username: str | None = None,
    module: str | None = None,
    action: str | None = None,
    result: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = 1000,
) -> list[AuditLog]:
    """Return up to ``limit`` filtered audit log rows ordered newest first for CSV export."""
    stmt = _build_audit_logs_stmt(
        user_id=user_id,
        username=username,
        module=module,
        action=action,
        result=result,
        date_from=date_from,
        date_to=date_to,
    ).limit(limit)
    return list(db.execute(stmt).scalars())


def get_audit_filters(db: Session) -> AuditFilters:
    """Distinct modules and actions recorded in the audit log."""
    modules = [
        str(m) for m in db.execute(select(distinct(AuditLog.module)).order_by(AuditLog.module)).scalars() if m
    ]
    actions = [
        str(a) for a in db.execute(select(distinct(AuditLog.action)).order_by(AuditLog.action)).scalars() if a
    ]
    return AuditFilters(modules=modules, actions=actions)
