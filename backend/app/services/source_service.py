"""Event source administration, ingest keys and connectivity checks."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.core.security import generate_token, sha256_hex, utcnow
from app.models import SecurityEvent, Source
from app.repositories.base import like_pattern, paginate
from app.schemas.events import SourceCreate, SourceOut, SourceUpdate, SourceWithKey
from app.services import audit
from app.services.audit import Actor
from app.services.ingestion_service import get_source

_SECRET_HINTS = ("password", "secret", "token", "apikey", "api_key", "private")
STALE_AFTER = timedelta(hours=24)


def _sanitize_config(config: dict) -> dict:
    """Reject secrets inside the non-secret config document."""
    for key in config:
        if any(h in key.lower() for h in _SECRET_HINTS):
            from app.core.exceptions import ValidationAppError
            raise ValidationAppError("La configuración no debe contener secretos; use variables de entorno",
                                     details=[{"field": f"config.{key}", "message": "Campo sensible no permitido"}])
    return config


def _new_key() -> tuple[str, str, str]:
    key = "sx_" + generate_token(32)
    return key, sha256_hex(key), key[:10]


def source_out(db: Session, source: Source) -> SourceOut:
    return sources_out(db, [source])[0]


def sources_out(db: Session, sources: list[Source]) -> list[SourceOut]:
    ids = [s.id for s in sources]
    totals: dict[int, tuple[int, int]] = {}
    if ids:
        since = utcnow() - timedelta(hours=24)
        rows = db.execute(select(SecurityEvent.source_id, func.count(SecurityEvent.id),
                                 func.count(SecurityEvent.id).filter(SecurityEvent.received_at >= since))
                          .where(SecurityEvent.source_id.in_(ids)).group_by(SecurityEvent.source_id))
        totals = {sid: (int(t), int(r)) for sid, t, r in rows}
    return [SourceOut(id=s.id, name=s.name, source_type=s.source_type, integration_type=s.integration_type,
                      vendor=s.vendor, description=s.description, config=s.config or {},
                      ingest_key_prefix=s.ingest_key_prefix, connection_status=s.connection_status,
                      operational_status=s.operational_status, last_sync_at=s.last_sync_at,
                      events_count=totals.get(s.id, (0, 0))[0], events_last_24h=totals.get(s.id, (0, 0))[1],
                      created_at=s.created_at, updated_at=s.updated_at) for s in sources]


def list_sources(db: Session, source_type: str | None, operational_status: str | None, search: str | None,
                 page: int, page_size: int) -> tuple[list[Source], int]:
    conds = []
    if source_type:
        conds.append(Source.source_type == source_type)
    if operational_status:
        conds.append(Source.operational_status == operational_status)
    if search:
        p = like_pattern(search.strip())
        conds.append(or_(Source.name.ilike(p), Source.vendor.ilike(p), Source.description.ilike(p)))
    stmt = select(Source).where(and_(*conds)) if conds else select(Source)
    return paginate(db, stmt.order_by(Source.name), page, page_size)


def create_source(db: Session, data: SourceCreate, actor: Actor) -> SourceWithKey:
    if db.execute(select(Source).where(func.lower(Source.name) == data.name.lower())).first():
        raise ConflictError("Ya existe una fuente con ese nombre")
    key, key_hash, prefix = _new_key()
    source = Source(name=data.name, source_type=data.source_type.value, integration_type=data.integration_type.value,
                    vendor=data.vendor, description=data.description, config=_sanitize_config(data.config),
                    operational_status=data.operational_status.value, connection_status="unknown",
                    ingest_key_hash=key_hash, ingest_key_prefix=prefix)
    db.add(source)
    db.flush()
    db.refresh(source)
    audit.record(db, module="sources", action="create", actor=actor, entity_type="source", entity_id=source.id,
                 details={"name": source.name, "source_type": source.source_type})
    return SourceWithKey(**source_out(db, source).model_dump(), ingest_key=key)


def update_source(db: Session, source_id: int, data: SourceUpdate, actor: Actor) -> Source:
    source = get_source(db, source_id)
    clash = db.execute(select(Source).where(func.lower(Source.name) == data.name.lower(), Source.id != source.id)).first()
    if clash:
        raise ConflictError("Ya existe una fuente con ese nombre")
    before = {"name": source.name, "operational_status": source.operational_status, "config": source.config}
    source.name = data.name
    source.source_type = data.source_type.value
    source.integration_type = data.integration_type.value
    source.vendor = data.vendor
    source.description = data.description
    source.config = _sanitize_config(data.config)
    source.operational_status = data.operational_status.value
    db.flush()
    db.refresh(source)
    audit.record(db, module="sources", action="update", actor=actor, entity_type="source", entity_id=source.id,
                 details={"before": before, "after": {"name": source.name,
                                                      "operational_status": source.operational_status,
                                                      "config": source.config}})
    return source


def delete_source(db: Session, source_id: int, actor: Actor) -> None:
    source = get_source(db, source_id)
    if db.execute(select(SecurityEvent.id).where(SecurityEvent.source_id == source.id).limit(1)).first():
        raise ConflictError("La fuente tiene eventos registrados; desactívela en lugar de eliminarla")
    audit.record(db, module="sources", action="delete", actor=actor, entity_type="source", entity_id=source.id,
                 details={"name": source.name})
    db.delete(source)
    db.flush()


def rotate_key(db: Session, source_id: int, actor: Actor) -> SourceWithKey:
    source = get_source(db, source_id)
    key, key_hash, prefix = _new_key()
    source.ingest_key_hash, source.ingest_key_prefix = key_hash, prefix
    db.flush()
    audit.record(db, module="sources", action="rotate_key", actor=actor, entity_type="source", entity_id=source.id)
    return SourceWithKey(**source_out(db, source).model_dump(), ingest_key=key)


def test_source(db: Session, source_id: int, actor: Actor) -> tuple[str, str]:
    """Evaluate operability: status, key presence and recency of received events."""
    source = get_source(db, source_id)
    now = utcnow()
    if source.operational_status != "active":
        status, message = "disconnected", f"La fuente está en estado '{source.operational_status}'"
    elif not source.ingest_key_hash:
        status, message = "error", "La fuente no tiene clave de ingesta configurada"
    elif source.last_sync_at is None:
        status, message = "unknown", "La fuente aún no ha enviado eventos"
    elif now - source.last_sync_at > STALE_AFTER:
        hours = int((now - source.last_sync_at).total_seconds() // 3600)
        status, message = "disconnected", f"Sin eventos recibidos en las últimas {hours} horas"
    else:
        minutes = int((now - source.last_sync_at).total_seconds() // 60)
        status, message = "connected", f"Último evento recibido hace {minutes} minuto(s)"
    source.connection_status = status
    db.flush()
    audit.record(db, module="sources", action="test", actor=actor, entity_type="source", entity_id=source.id,
                 details={"status": status})
    return status, message
