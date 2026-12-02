"""Security event queries (filters reused by the API, dashboard and reports)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Select, and_, case, cast, exists, func, or_, select
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Session

from app.models import SecurityEvent, Source, correlation_events
from app.repositories.base import like_pattern
from app.schemas.events import EventFilters

SEVERITY_RANK = case(
    {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}, value=SecurityEvent.severity, else_=0
)


def correlated_expr() -> Any:
    """SQL expression: the event belongs to at least one correlation."""
    return exists().where(correlation_events.c.event_id == SecurityEvent.id)


def period_conditions(date_from: datetime | None, date_to: datetime | None,
                      source_type: str | None = None, severity: str | None = None) -> list[Any]:
    """Common WHERE conditions for period based aggregations."""
    conds: list[Any] = []
    if date_from:
        conds.append(SecurityEvent.occurred_at >= date_from)
    if date_to:
        conds.append(SecurityEvent.occurred_at <= date_to)
    if source_type:
        conds.append(SecurityEvent.source_id.in_(select(Source.id).where(Source.source_type == source_type)))
    if severity:
        conds.append(SecurityEvent.severity == severity)
    return conds


def build_event_query(f: EventFilters) -> Select[Any]:
    """SELECT security events applying every contract filter."""
    stmt = select(SecurityEvent)
    conds = period_conditions(f.date_from, f.date_to, f.source_type, f.severity)
    if f.source_id:
        conds.append(SecurityEvent.source_id == f.source_id)
    if f.event_type:
        conds.append(SecurityEvent.event_type == f.event_type)
    if f.src_ip:
        ip = f.src_ip.strip()
        if _looks_like_ip(ip):
            conds.append(SecurityEvent.src_ip == cast(ip, INET))
        else:
            conds.append(func.host(SecurityEvent.src_ip).like(like_pattern(ip)))
    if f.username:
        conds.append(SecurityEvent.username.ilike(like_pattern(f.username.strip().lower())))
    if f.hostname:
        conds.append(SecurityEvent.hostname.ilike(like_pattern(f.hostname.strip())))
    if f.is_duplicate is not None:
        conds.append(SecurityEvent.is_duplicate.is_(f.is_duplicate))
    if f.correlated is not None:
        conds.append(correlated_expr() if f.correlated else ~correlated_expr())
    if f.search:
        pattern = like_pattern(f.search.strip())
        conds.append(or_(SecurityEvent.message.ilike(pattern), SecurityEvent.username.ilike(pattern),
                         SecurityEvent.hostname.ilike(pattern), SecurityEvent.event_type.ilike(pattern),
                         func.host(SecurityEvent.src_ip).like(pattern)))
    if conds:
        stmt = stmt.where(and_(*conds))
    order = {
        "occurred_at": [SecurityEvent.occurred_at.asc(), SecurityEvent.id.asc()],
        "-occurred_at": [SecurityEvent.occurred_at.desc(), SecurityEvent.id.desc()],
        "severity": [SEVERITY_RANK.asc(), SecurityEvent.occurred_at.desc()],
        "-severity": [SEVERITY_RANK.desc(), SecurityEvent.occurred_at.desc()],
    }[f.sort]
    return stmt.order_by(*order)


def _looks_like_ip(value: str) -> bool:
    import ipaddress
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def correlated_ids(db: Session, event_ids: list[int]) -> set[int]:
    """Subset of ``event_ids`` that belong to a correlation."""
    if not event_ids:
        return set()
    rows = db.execute(select(correlation_events.c.event_id).where(correlation_events.c.event_id.in_(event_ids)))
    return {r[0] for r in rows}


def count_by(db: Session, column: Any, conds: list[Any], join_source: bool = False) -> list[tuple[str, int]]:
    """``GROUP BY column`` counts for events under ``conds``."""
    stmt = select(column, func.count(SecurityEvent.id))
    if join_source:
        stmt = stmt.join(Source, Source.id == SecurityEvent.source_id)
    else:
        stmt = stmt.select_from(SecurityEvent)
    if conds:
        stmt = stmt.where(and_(*conds))
    stmt = stmt.group_by(column).order_by(func.count(SecurityEvent.id).desc())
    return [(str(k), int(c)) for k, c in db.execute(stmt).all()]
