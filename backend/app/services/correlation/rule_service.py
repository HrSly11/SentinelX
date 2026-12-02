"""CRUD and toggle operations for configurable multi-source correlation rules."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models import CorrelationRule
from app.schemas.correlations import CorrelationRuleIn, CorrelationRuleOut, RuleCondition
from app.services import audit
from app.services.audit import Actor


def rule_out(rule: CorrelationRule) -> CorrelationRuleOut:
    """Serialize a ``CorrelationRule`` ORM entity to ``CorrelationRuleOut``."""
    return CorrelationRuleOut(
        id=rule.id,
        name=rule.name,
        description=rule.description,
        is_enabled=rule.is_enabled,
        group_by=rule.group_by,
        window_minutes=rule.window_minutes,
        min_source_types=rule.min_source_types,
        required_source_types=list(rule.required_source_types or []),
        conditions=[RuleCondition.model_validate(c) for c in (rule.conditions or [])],
        min_events=rule.min_events,
        base_severity=rule.base_severity,
        base_score=rule.base_score,
        suppression_minutes=rule.suppression_minutes,
        created_at=rule.created_at,
        updated_at=rule.updated_at,
    )


def list_rules(db: Session) -> list[CorrelationRule]:
    """Return all correlation rules ordered by ID."""
    return list(db.execute(select(CorrelationRule).order_by(CorrelationRule.id.asc())).scalars())


def get_rule(db: Session, rule_id: int) -> CorrelationRule:
    """Fetch a correlation rule by ID or raise 404."""
    rule = db.get(CorrelationRule, rule_id)
    if rule is None:
        raise NotFoundError("Regla de correlación no encontrada")
    return rule


def _serialize_conditions(payload: CorrelationRuleIn) -> list[dict[str, object]]:
    return [
        {
            "source_type": c.source_type.value,
            "event_types": list(c.event_types),
            "min_count": c.min_count,
        }
        for c in payload.conditions
    ]


def create_rule(db: Session, payload: CorrelationRuleIn, actor: Actor) -> CorrelationRule:
    """Create a correlation rule ensuring unique name."""
    exists = db.execute(
        select(CorrelationRule.id).where(func.lower(CorrelationRule.name) == payload.name.strip().lower())
    ).first()
    if exists:
        raise ConflictError("Ya existe una regla de correlación con ese nombre")

    rule = CorrelationRule(
        name=payload.name.strip(),
        description=payload.description,
        is_enabled=payload.is_enabled,
        group_by=payload.group_by.value,
        window_minutes=payload.window_minutes,
        min_source_types=payload.min_source_types,
        required_source_types=[s.value for s in payload.required_source_types],
        conditions=_serialize_conditions(payload),
        min_events=payload.min_events,
        base_severity=payload.base_severity.value,
        base_score=payload.base_score,
        suppression_minutes=payload.suppression_minutes,
        created_by=actor.user_id,
    )
    db.add(rule)
    db.flush()
    db.refresh(rule)
    audit.record(
        db,
        module="rules",
        action="create",
        actor=actor,
        entity_type="correlation_rule",
        entity_id=rule.id,
        details={"name": rule.name, "group_by": rule.group_by, "base_severity": rule.base_severity},
    )
    return rule


def update_rule(db: Session, rule_id: int, payload: CorrelationRuleIn, actor: Actor) -> CorrelationRule:
    """Update an existing correlation rule."""
    rule = get_rule(db, rule_id)
    clash = db.execute(
        select(CorrelationRule.id).where(
            func.lower(CorrelationRule.name) == payload.name.strip().lower(),
            CorrelationRule.id != rule.id,
        )
    ).first()
    if clash:
        raise ConflictError("Ya existe una regla de correlación con ese nombre")

    before = {"name": rule.name, "is_enabled": rule.is_enabled, "base_severity": rule.base_severity}
    rule.name = payload.name.strip()
    rule.description = payload.description
    rule.is_enabled = payload.is_enabled
    rule.group_by = payload.group_by.value
    rule.window_minutes = payload.window_minutes
    rule.min_source_types = payload.min_source_types
    rule.required_source_types = [s.value for s in payload.required_source_types]
    rule.conditions = _serialize_conditions(payload)
    rule.min_events = payload.min_events
    rule.base_severity = payload.base_severity.value
    rule.base_score = payload.base_score
    rule.suppression_minutes = payload.suppression_minutes
    db.flush()
    db.refresh(rule)

    audit.record(
        db,
        module="rules",
        action="update",
        actor=actor,
        entity_type="correlation_rule",
        entity_id=rule.id,
        details={"before": before, "after": {"name": rule.name, "is_enabled": rule.is_enabled,
                                             "base_severity": rule.base_severity}},
    )
    return rule


def delete_rule(db: Session, rule_id: int, actor: Actor) -> None:
    """Delete a correlation rule."""
    rule = get_rule(db, rule_id)
    audit.record(
        db,
        module="rules",
        action="delete",
        actor=actor,
        entity_type="correlation_rule",
        entity_id=rule.id,
        details={"name": rule.name},
    )
    db.delete(rule)
    db.flush()


def toggle_rule(db: Session, rule_id: int, actor: Actor) -> CorrelationRule:
    """Flip ``is_enabled`` on a correlation rule."""
    rule = get_rule(db, rule_id)
    rule.is_enabled = not rule.is_enabled
    db.flush()
    db.refresh(rule)
    audit.record(
        db,
        module="rules",
        action="status_change",
        actor=actor,
        entity_type="correlation_rule",
        entity_id=rule.id,
        details={"name": rule.name, "is_enabled": rule.is_enabled},
    )
    return rule
