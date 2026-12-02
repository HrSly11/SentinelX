"""Indicators of Compromise (IoC) catalogue management."""

from __future__ import annotations

import ipaddress

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models import Ioc
from app.repositories.base import like_pattern, paginate
from app.schemas.platform import IocIn
from app.services import audit
from app.services.audit import Actor


def _normalize_ioc_value(ioc_type: str, raw_value: str) -> str:
    value = raw_value.strip()
    if not value:
        raise ValidationAppError("El valor del indicador no puede estar vacío")
    if ioc_type == "ip":
        try:
            return str(ipaddress.ip_address(value))
        except ValueError as exc:
            raise ValidationAppError("Dirección IP inválida para el indicador") from exc
    return value.lower()


def get_ioc(db: Session, ioc_id: int) -> Ioc:
    """Fetch an IoC by ID or raise 404."""
    ioc = db.get(Ioc, ioc_id)
    if ioc is None:
        raise NotFoundError("Indicador de compromiso no encontrado")
    return ioc


def list_iocs(
    db: Session,
    ioc_type: str | None,
    is_active: bool | None,
    search: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Ioc], int]:
    """Paginated query for IoCs."""
    conds = []
    if ioc_type:
        conds.append(Ioc.ioc_type == ioc_type)
    if is_active is not None:
        conds.append(Ioc.is_active.is_(is_active))
    if search:
        pattern = like_pattern(search.strip())
        conds.append(or_(Ioc.value.ilike(pattern), Ioc.description.ilike(pattern), Ioc.source.ilike(pattern)))
    stmt = select(Ioc)
    if conds:
        stmt = stmt.where(and_(*conds))
    return paginate(db, stmt.order_by(Ioc.created_at.desc(), Ioc.id.desc()), page, page_size)


def create_ioc(db: Session, payload: IocIn, actor: Actor) -> Ioc:
    """Create a new IoC rejecting duplicate ``(ioc_type, value)`` pairs."""
    norm_val = _normalize_ioc_value(payload.ioc_type.value, payload.value)
    clash = db.execute(
        select(Ioc.id).where(Ioc.ioc_type == payload.ioc_type.value, func.lower(Ioc.value) == norm_val.lower())
    ).first()
    if clash:
        raise ConflictError("Ya existe un indicador registrado con ese tipo y valor")

    ioc = Ioc(
        ioc_type=payload.ioc_type.value,
        value=norm_val,
        description=payload.description,
        severity=payload.severity.value,
        source=payload.source,
        is_active=payload.is_active,
        created_by_id=actor.user_id,
    )
    db.add(ioc)
    db.flush()
    db.refresh(ioc)
    audit.record(
        db,
        module="iocs",
        action="create",
        actor=actor,
        entity_type="ioc",
        entity_id=ioc.id,
        details={"ioc_type": ioc.ioc_type, "value": ioc.value, "severity": ioc.severity},
    )
    return ioc


def update_ioc(db: Session, ioc_id: int, payload: IocIn, actor: Actor) -> Ioc:
    """Update an existing IoC."""
    ioc = get_ioc(db, ioc_id)
    norm_val = _normalize_ioc_value(payload.ioc_type.value, payload.value)
    clash = db.execute(
        select(Ioc.id).where(
            Ioc.ioc_type == payload.ioc_type.value,
            func.lower(Ioc.value) == norm_val.lower(),
            Ioc.id != ioc.id,
        )
    ).first()
    if clash:
        raise ConflictError("Ya existe otro indicador registrado con ese tipo y valor")

    before = {"ioc_type": ioc.ioc_type, "value": ioc.value, "is_active": ioc.is_active}
    ioc.ioc_type = payload.ioc_type.value
    ioc.value = norm_val
    ioc.description = payload.description
    ioc.severity = payload.severity.value
    ioc.source = payload.source
    ioc.is_active = payload.is_active
    db.flush()
    db.refresh(ioc)

    audit.record(
        db,
        module="iocs",
        action="update",
        actor=actor,
        entity_type="ioc",
        entity_id=ioc.id,
        details={"before": before, "after": {"ioc_type": ioc.ioc_type, "value": ioc.value, "is_active": ioc.is_active}},
    )
    return ioc


def delete_ioc(db: Session, ioc_id: int, actor: Actor) -> None:
    """Delete an IoC."""
    ioc = get_ioc(db, ioc_id)
    audit.record(
        db,
        module="iocs",
        action="delete",
        actor=actor,
        entity_type="ioc",
        entity_id=ioc.id,
        details={"ioc_type": ioc.ioc_type, "value": ioc.value},
    )
    db.delete(ioc)
    db.flush()
