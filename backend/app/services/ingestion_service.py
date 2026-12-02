"""Event ingestion pipeline: normalize -> fingerprint -> deduplicate -> IoC match -> store."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.security import sha256_hex, utcnow
from app.models import Ioc, SecurityEvent, Source
from app.services import audit
from app.services.audit import Actor
from app.services.normalization import NormalizationError, NormalizedEvent, normalize

MAX_BATCH = 500
DEDUP_WINDOW = timedelta(hours=24)


@dataclass
class IngestOutcome:
    """Counters returned by the ingestion endpoints."""

    accepted: int = 0
    duplicates: int = 0
    rejected: int = 0
    event_ids: list[int] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)


def fingerprint(source_id: int, ev: NormalizedEvent) -> str:
    """Stable hash identifying the same occurrence reported twice."""
    parts = [str(source_id), ev.event_type, ev.occurred_at.replace(microsecond=0).isoformat(), ev.src_ip or "",
             ev.dst_ip or "", ev.username or "", ev.hostname or "", ev.external_id or ""]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def find_source_by_key(db: Session, source_id: int, ingest_key: str | None) -> Source:
    """Authenticate a source by its ingest key (constant-size hash lookup)."""
    from app.core.exceptions import UnauthorizedError
    source = db.get(Source, source_id)
    if source is None or not ingest_key or source.ingest_key_hash != sha256_hex(ingest_key):
        raise UnauthorizedError("Clave de ingesta inválida")
    return source


def extract_batch(payload: Any) -> list[Any]:
    """Accept a single raw object or ``{"events": [...]}``."""
    if isinstance(payload, dict) and isinstance(payload.get("events"), list):
        items = payload["events"]
    elif isinstance(payload, dict):
        items = [payload]
    elif isinstance(payload, list):
        items = payload
    else:
        raise ValidationAppError("El cuerpo debe ser un evento o {\"events\": [...]}")
    if not items:
        raise ValidationAppError("No se recibieron eventos")
    if len(items) > MAX_BATCH:
        raise ValidationAppError(f"Máximo {MAX_BATCH} eventos por solicitud")
    return items


class _IocIndex:
    """In-memory view of active IoCs for one batch."""

    def __init__(self, db: Session) -> None:
        rows = db.execute(select(Ioc.ioc_type, Ioc.value).where(Ioc.is_active.is_(True))).all()
        self.ips = {v.strip() for t, v in rows if t == "ip"}
        self.users = {v.strip().lower() for t, v in rows if t == "username"}
        self.needles = [v.strip().lower() for t, v in rows if t in ("domain", "hash") and v.strip()]

    def match(self, ev: NormalizedEvent, raw: dict[str, Any]) -> bool:
        if ev.src_ip in self.ips or ev.dst_ip in self.ips:
            return True
        if ev.username and ev.username in self.users:
            return True
        if self.needles:
            blob = (ev.message + " " + json.dumps(raw, default=str)).lower()
            return any(n in blob for n in self.needles)
        return False


def ingest(db: Session, source: Source, items: list[Any], channel: str, actor: Actor) -> IngestOutcome:
    """Normalize and persist a batch of raw events for ``source``."""
    if source.operational_status == "inactive":
        raise ConflictError("La fuente está inactiva y no acepta eventos")
    now = utcnow()
    outcome = IngestOutcome()
    iocs = _IocIndex(db)
    batch_fps: dict[str, int] = {}
    for index, raw in enumerate(items):
        try:
            ev = normalize(source.source_type, raw, now)
        except NormalizationError as exc:
            outcome.rejected += 1
            outcome.errors.append({"index": index, "message": str(exc)})
            continue
        fp = fingerprint(source.id, ev)
        original_id = batch_fps.get(fp) or db.execute(
            select(SecurityEvent.id).where(SecurityEvent.fingerprint == fp, SecurityEvent.is_duplicate.is_(False),
                                           SecurityEvent.received_at >= now - DEDUP_WINDOW)
            .order_by(SecurityEvent.id).limit(1)).scalar()
        safe_raw = json.loads(json.dumps(raw, default=str))
        event = SecurityEvent(
            source_id=source.id, external_id=ev.external_id, event_type=ev.event_type, category=ev.category,
            severity=ev.severity, occurred_at=ev.occurred_at, received_at=now, src_ip=ev.src_ip, dst_ip=ev.dst_ip,
            src_port=ev.src_port, dst_port=ev.dst_port, username=ev.username, hostname=ev.hostname,
            country=ev.country, action=ev.action, outcome=ev.outcome, message=ev.message, raw=safe_raw,
            normalized=ev.as_dict(), fingerprint=fp, is_duplicate=original_id is not None,
            duplicate_of_id=original_id, ioc_match=iocs.match(ev, safe_raw), ingest_channel=channel,
        )
        db.add(event)
        db.flush()
        outcome.event_ids.append(event.id)
        if original_id is not None:
            outcome.duplicates += 1
        else:
            outcome.accepted += 1
            batch_fps[fp] = event.id
    if outcome.accepted or outcome.duplicates:
        source.last_sync_at = now
        source.connection_status = "connected"
    audit.record(db, module="events", action="ingest", actor=actor, entity_type="source", entity_id=source.id,
                 result="success" if not outcome.rejected else ("failure" if not outcome.event_ids else "success"),
                 details={"channel": channel, "accepted": outcome.accepted, "duplicates": outcome.duplicates,
                          "rejected": outcome.rejected})
    return outcome


def get_source(db: Session, source_id: int) -> Source:
    source = db.get(Source, source_id)
    if source is None:
        raise NotFoundError("Fuente no encontrada")
    return source
