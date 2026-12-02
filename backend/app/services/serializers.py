"""Mapping helpers from ORM entities to API schemas (keeps routers thin)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (AiAnalysis, Alert, AlertHistory, EventCorrelation, Incident, IncidentHistory, Role,
                        SecurityEvent, Source, User, user_roles)
from app.repositories.events import correlated_ids
from app.schemas.auth import RoleOut, UserMe, UserOut
from app.schemas.cases import AlertOut, HistoryEntry, IncidentOut
from app.schemas.common import UserRef
from app.schemas.correlations import AiAnalysisOut, CorrelationOut
from app.schemas.events import SecurityEventOut


def user_ref(user: User | None) -> UserRef | None:
    """Compact user reference or None."""
    return UserRef(id=user.id, username=user.username, full_name=user.full_name) if user else None


def user_me(user: User) -> UserMe:
    """Authenticated user profile with effective permissions."""
    return UserMe(id=user.id, username=user.username, email=user.email, full_name=user.full_name,
                  is_active=user.is_active, roles=user.role_names, permissions=user.permission_codes,
                  last_login_at=user.last_login_at, created_at=user.created_at)


def user_out(user: User) -> UserOut:
    """User for administration screens."""
    return UserOut.model_validate(user)


def role_out(db: Session, role: Role) -> RoleOut:
    """Role with permissions and number of assigned users."""
    count = db.execute(select(func.count()).select_from(user_roles).where(user_roles.c.role_id == role.id)).scalar_one()
    return RoleOut(id=role.id, name=role.name, display_name=role.display_name, description=role.description,
                   is_system=role.is_system, permissions=role.permissions, user_count=int(count))


def events_out(db: Session, events: list[SecurityEvent]) -> list[SecurityEventOut]:
    """Serialize events computing the ``correlated`` flag in one query."""
    linked = correlated_ids(db, [e.id for e in events])
    return [event_out(e, e.id in linked) for e in events]


def event_out(e: SecurityEvent, correlated: bool) -> SecurityEventOut:
    """Serialize one event."""
    src: Source = e.source
    return SecurityEventOut(
        id=e.id, source_id=e.source_id, source_name=src.name, source_type=src.source_type, external_id=e.external_id,
        event_type=e.event_type, category=e.category, severity=e.severity, occurred_at=e.occurred_at,
        received_at=e.received_at, src_ip=e.src_ip, dst_ip=e.dst_ip, src_port=e.src_port, dst_port=e.dst_port,
        username=e.username, hostname=e.hostname, country=e.country, action=e.action, outcome=e.outcome,
        message=e.message, is_duplicate=e.is_duplicate, duplicate_of_id=e.duplicate_of_id, ioc_match=e.ioc_match,
        correlated=correlated,
    )


def correlations_out(db: Session, items: list[EventCorrelation]) -> list[CorrelationOut]:
    """Serialize correlations resolving alert ids and AI presence in bulk."""
    ids = [c.id for c in items]
    alert_map: dict[int, int] = {}
    ai_ids: set[int] = set()
    if ids:
        for cid, aid in db.execute(select(Alert.correlation_id, func.min(Alert.id))
                                   .where(Alert.correlation_id.in_(ids)).group_by(Alert.correlation_id)):
            alert_map[cid] = aid
        ai_ids = set(db.execute(select(AiAnalysis.correlation_id).where(AiAnalysis.correlation_id.in_(ids))).scalars())
    return [correlation_out(c, alert_map.get(c.id), c.id in ai_ids) for c in items]


def correlation_out(c: EventCorrelation, alert_id: int | None, has_ai: bool) -> CorrelationOut:
    """Serialize one correlation."""
    return CorrelationOut(
        id=c.id, rule_id=c.rule_id, rule_name=c.rule.name if c.rule else None, group_key_type=c.group_key_type,
        group_key_value=c.group_key_value, window_start=c.window_start, window_end=c.window_end,
        source_types=list(c.source_types or []), event_count=c.event_count, risk_score=c.risk_score,
        severity=c.severity, status=c.status, summary=c.summary, created_at=c.created_at, updated_at=c.updated_at,
        alert_id=alert_id, has_ai_analysis=has_ai,
    )


def ai_out(a: AiAnalysis | None) -> AiAnalysisOut | None:
    """Serialize an AI analysis."""
    if a is None:
        return None
    return AiAnalysisOut(
        id=a.id, correlation_id=a.correlation_id, provider=a.provider, model=a.model,  # type: ignore[arg-type]
        prompt_version=a.prompt_version, status=a.status, observed_facts=a.observed_facts,  # type: ignore[arg-type]
        inferences=a.inferences, attack_patterns=a.attack_patterns,  # type: ignore[arg-type]
        risk_classification=a.risk_classification, recommendations=a.recommendations,  # type: ignore[arg-type]
        narrative=a.narrative, duration_ms=a.duration_ms, error=a.error, created_at=a.created_at,
    )


def latest_ai(db: Session, correlation_id: int) -> AiAnalysis | None:
    """Most recent AI analysis of a correlation."""
    return db.execute(select(AiAnalysis).where(AiAnalysis.correlation_id == correlation_id)
                      .order_by(AiAnalysis.id.desc()).limit(1)).scalar_one_or_none()


def alert_out(a: Alert) -> AlertOut:
    """Serialize an alert."""
    return AlertOut(id=a.id, title=a.title, description=a.description, severity=a.severity, status=a.status,
                    risk_score=a.risk_score, correlation_id=a.correlation_id, assigned_to=user_ref(a.assigned_to),
                    created_at=a.created_at, updated_at=a.updated_at, resolved_at=a.resolved_at,
                    incident_ids=[i.id for i in a.incidents])


def incident_out(i: Incident) -> IncidentOut:
    """Serialize an incident."""
    return IncidentOut(id=i.id, code=i.code, title=i.title, description=i.description, severity=i.severity,
                       status=i.status, assigned_to=user_ref(i.assigned_to), created_by=user_ref(i.created_by),
                       opened_at=i.opened_at, resolved_at=i.resolved_at, resolution=i.resolution,
                       updated_at=i.updated_at, alert_count=len(i.alerts))


def history_out(h: AlertHistory | IncidentHistory) -> HistoryEntry:
    """Serialize an alert/incident history entry."""
    return HistoryEntry(id=h.id, user=user_ref(h.user), action=h.action,
                        action_type=getattr(h, "action_type", None), field=h.field, old_value=h.old_value,
                        new_value=h.new_value, comment=h.comment, created_at=h.created_at)
