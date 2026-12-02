"""Append-only audit trail with a SHA-256 hash chain.

Every record stores ``prev_hash`` and ``hash = sha256(prev_hash + canonical_content)``. A
transaction-scoped PostgreSQL advisory lock serializes writers so the chain stays linear; a
database trigger rejects UPDATE/DELETE on ``audit_logs``.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.security import utcnow
from app.models import AuditLog

logger = logging.getLogger("sentinelx.audit")

GENESIS_HASH = "0" * 64
AUDIT_LOCK_KEY = 5_820_117_001


@dataclass(frozen=True)
class Actor:
    """Who performed an action and from where."""

    user_id: int | None = None
    username: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None


SYSTEM_ACTOR = Actor(username="system")


def normalize_details(details: dict[str, Any] | None) -> dict[str, Any] | None:
    """Make details JSON-native so the stored value and the hashed value are identical."""
    if details is None:
        return None
    return json.loads(json.dumps(details, default=str, ensure_ascii=False))


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def canonical_content(*, user_id: int | None, username: str | None, ip_address: str | None,
                      user_agent: str | None, module: str, action: str, entity_type: str | None,
                      entity_id: str | None, result: str, details: dict[str, Any] | None,
                      created_at: datetime) -> str:
    """Deterministic JSON serialization of the hashed fields."""
    return json.dumps(
        {
            "user_id": user_id, "username": username, "ip_address": ip_address, "user_agent": user_agent,
            "module": module, "action": action, "entity_type": entity_type, "entity_id": entity_id,
            "result": result, "details": details, "created_at": _iso(created_at),
        },
        sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str,
    )


def compute_hash(prev_hash: str, content: str) -> str:
    """``sha256(prev_hash + content)`` as hex."""
    return hashlib.sha256((prev_hash + content).encode("utf-8")).hexdigest()


def record(db: Session, *, module: str, action: str, actor: Actor = SYSTEM_ACTOR, result: str = "success",
           entity_type: str | None = None, entity_id: Any = None,
           details: dict[str, Any] | None = None) -> AuditLog:
    """Append an audit record inside the caller's transaction."""
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": AUDIT_LOCK_KEY})
    prev_hash = db.execute(select(AuditLog.hash).order_by(AuditLog.id.desc()).limit(1)).scalar() or GENESIS_HASH
    created_at = utcnow()
    clean_details = normalize_details(details)
    entity = None if entity_id is None else str(entity_id)
    ua = actor.user_agent[:512] if actor.user_agent else None
    content = canonical_content(
        user_id=actor.user_id, username=actor.username, ip_address=actor.ip_address, user_agent=ua,
        module=module, action=action, entity_type=entity_type, entity_id=entity, result=result,
        details=clean_details, created_at=created_at,
    )
    log = AuditLog(
        user_id=actor.user_id, username=actor.username, ip_address=actor.ip_address, user_agent=ua,
        module=module, action=action, entity_type=entity_type, entity_id=entity, result=result,
        details=clean_details, prev_hash=prev_hash, hash=compute_hash(prev_hash, content), created_at=created_at,
    )
    db.add(log)
    db.flush()
    return log


def record_isolated(**kwargs: Any) -> None:
    """Record in an independent transaction (survives a rollback of the request)."""
    db = SessionLocal()
    try:
        record(db, **kwargs)
        db.commit()
    except Exception:  # pragma: no cover - audit must never break the request path
        db.rollback()
        logger.exception("audit_isolated_write_failed", extra={"audit_action": kwargs.get("action")})
    finally:
        db.close()


def verify_chain(db: Session, batch_size: int = 2000) -> tuple[bool, int, int | None]:
    """Recompute the chain. Returns ``(valid, checked, first_invalid_id)``."""
    prev_hash = GENESIS_HASH
    checked = 0
    last_id = 0
    while True:
        rows = db.execute(
            select(AuditLog.id, AuditLog.user_id, AuditLog.username, AuditLog.ip_address, AuditLog.user_agent,
                   AuditLog.module, AuditLog.action, AuditLog.entity_type, AuditLog.entity_id, AuditLog.result,
                   AuditLog.details, AuditLog.created_at, AuditLog.prev_hash, AuditLog.hash)
            .where(AuditLog.id > last_id).order_by(AuditLog.id).limit(batch_size)
        ).all()
        if not rows:
            break
        for log in rows:
            content = canonical_content(
                user_id=log.user_id, username=log.username, ip_address=log.ip_address,
                user_agent=log.user_agent, module=log.module, action=log.action, entity_type=log.entity_type,
                entity_id=log.entity_id, result=log.result, details=log.details, created_at=log.created_at,
            )
            if log.prev_hash != prev_hash or compute_hash(log.prev_hash, content) != log.hash:
                return False, checked, log.id
            prev_hash = log.hash
            checked += 1
            last_id = log.id
    return True, checked, None
