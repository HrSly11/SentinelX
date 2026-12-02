"""Alert and incident case-management services with full history and audit trail."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import and_, or_, select, text
from sqlalchemy.orm import Session

from app.core.enums import CLOSED_CASE_STATUSES
from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.security import utcnow
from app.models import Alert, AlertHistory, EventCorrelation, Incident, IncidentHistory
from app.repositories.base import like_pattern, paginate
from app.schemas.cases import (
    AlertDetail,
    AlertToIncident,
    AlertUpdate,
    IncidentActionRequest,
    IncidentCreate,
    IncidentDetail,
    IncidentUpdate,
)
from app.services import audit, serializers, user_service
from app.services.audit import Actor

INCIDENT_CODE_LOCK_KEY = 5_820_117_002


# --- Alerts ----------------------------------------------------------------------------------
def get_alert(db: Session, alert_id: int) -> Alert:
    """Fetch an alert by ID or raise 404."""
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise NotFoundError("Alerta no encontrada")
    return alert


def list_alerts(
    db: Session,
    status: str | None,
    severity: str | None,
    assigned_to_id: int | None,
    search: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
    page: int,
    page_size: int,
) -> tuple[list[Alert], int]:
    """Paginated list of alerts matching optional filters."""
    conds = []
    if status:
        conds.append(Alert.status == status)
    if severity:
        conds.append(Alert.severity == severity)
    if assigned_to_id is not None:
        conds.append(Alert.assigned_to_id == assigned_to_id)
    if date_from:
        conds.append(Alert.created_at >= date_from)
    if date_to:
        conds.append(Alert.created_at <= date_to)
    if search:
        pattern = like_pattern(search.strip())
        conds.append(or_(Alert.title.ilike(pattern), Alert.description.ilike(pattern)))
    stmt = select(Alert)
    if conds:
        stmt = stmt.where(and_(*conds))
    return paginate(db, stmt.order_by(Alert.created_at.desc(), Alert.id.desc()), page, page_size)


def get_alert_detail(db: Session, alert_id: int) -> AlertDetail:
    """Load an alert along with its correlation, events, latest AI analysis and history."""
    alert = get_alert(db, alert_id)
    corr_out = None
    events_out = []
    ai_out = None
    if alert.correlation_id is not None:
        corr = db.get(EventCorrelation, alert.correlation_id)
        if corr is not None:
            corr_out = serializers.correlations_out(db, [corr])[0]
            events_out = serializers.events_out(db, corr.events)
            ai_out = serializers.ai_out(serializers.latest_ai(db, corr.id))
    history = list(
        db.execute(
            select(AlertHistory)
            .where(AlertHistory.alert_id == alert.id)
            .order_by(AlertHistory.created_at.asc(), AlertHistory.id.asc())
        ).scalars()
    )
    return AlertDetail(
        **serializers.alert_out(alert).model_dump(),
        correlation=corr_out,
        events=events_out,
        ai_analysis=ai_out,
        history=[serializers.history_out(h) for h in history],
    )


def update_alert(db: Session, alert_id: int, payload: AlertUpdate, actor: Actor) -> Alert:
    """Update alert status, severity, assignee and/or record a comment."""
    alert = get_alert(db, alert_id)
    fields_set = payload.model_fields_set
    changes: dict[str, object] = {}
    status_changed = False

    if "assigned_to_id" in fields_set:
        if payload.assigned_to_id is not None:
            user_service.get_user(db, payload.assigned_to_id)
        if payload.assigned_to_id != alert.assigned_to_id:
            old_val = str(alert.assigned_to_id) if alert.assigned_to_id is not None else None
            new_val = str(payload.assigned_to_id) if payload.assigned_to_id is not None else None
            alert.assigned_to_id = payload.assigned_to_id
            db.add(
                AlertHistory(
                    alert_id=alert.id,
                    user_id=actor.user_id,
                    action="assigned",
                    field="assigned_to_id",
                    old_value=old_val,
                    new_value=new_val,
                    comment=payload.comment,
                )
            )
            changes["assigned_to_id"] = payload.assigned_to_id

    if payload.severity is not None and payload.severity.value != alert.severity:
        old_sev = alert.severity
        alert.severity = payload.severity.value
        db.add(
            AlertHistory(
                alert_id=alert.id,
                user_id=actor.user_id,
                action="severity_changed",
                field="severity",
                old_value=old_sev,
                new_value=alert.severity,
                comment=payload.comment,
            )
        )
        changes["severity"] = {"from": old_sev, "to": alert.severity}

    if payload.status is not None and payload.status.value != alert.status:
        old_st = alert.status
        alert.status = payload.status.value
        alert.resolved_at = utcnow() if alert.status in CLOSED_CASE_STATUSES else None
        status_changed = True
        db.add(
            AlertHistory(
                alert_id=alert.id,
                user_id=actor.user_id,
                action="status_changed",
                field="status",
                old_value=old_st,
                new_value=alert.status,
                comment=payload.comment,
            )
        )
        changes["status"] = {"from": old_st, "to": alert.status}

    if payload.comment and not changes:
        db.add(
            AlertHistory(
                alert_id=alert.id,
                user_id=actor.user_id,
                action="comment",
                comment=payload.comment,
            )
        )
        changes["comment"] = True

    db.flush()
    db.refresh(alert)
    audit.record(
        db,
        module="alerts",
        action="status_change" if status_changed else "update",
        actor=actor,
        entity_type="alert",
        entity_id=alert.id,
        details=changes,
    )
    return alert


def add_alert_comment(db: Session, alert_id: int, comment: str, actor: Actor) -> AlertHistory:
    """Append an analyst comment to an alert."""
    alert = get_alert(db, alert_id)
    entry = AlertHistory(alert_id=alert.id, user_id=actor.user_id, action="comment", comment=comment.strip())
    db.add(entry)
    db.flush()
    db.refresh(entry)
    audit.record(
        db,
        module="alerts",
        action="update",
        actor=actor,
        entity_type="alert",
        entity_id=alert.id,
        details={"action": "comment", "history_id": entry.id},
    )
    return entry


def _next_incident_code(db: Session) -> str:
    """Generate a sequential collision-free ``INC-YYYY-NNNN`` code under an advisory lock."""
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": INCIDENT_CODE_LOCK_KEY})
    year = utcnow().year
    prefix = f"INC-{year}-"
    existing_codes = list(
        db.execute(select(Incident.code).where(Incident.code.like(f"{prefix}%"))).scalars()
    )
    max_seq = 0
    for code in existing_codes:
        suffix = code[len(prefix):]
        if suffix.isdigit():
            max_seq = max(max_seq, int(suffix))
    return f"{prefix}{max_seq + 1:04d}"


def escalate_alert_to_incident(
    db: Session, alert_id: int, payload: AlertToIncident, actor: Actor
) -> Incident:
    """Create a formal security incident linked to ``alert_id``."""
    alert = get_alert(db, alert_id)
    if alert.incidents:
        raise ConflictError("La alerta ya fue escalada a un incidente")
    assigned_id = payload.assigned_to_id if "assigned_to_id" in payload.model_fields_set else alert.assigned_to_id
    if assigned_id is not None:
        user_service.get_user(db, assigned_id)

    code = _next_incident_code(db)
    title = (payload.title or alert.title).strip()
    description = payload.description if payload.description is not None else alert.description
    severity = payload.severity.value if payload.severity is not None else alert.severity

    incident = Incident(
        code=code,
        title=title,
        description=description,
        severity=severity,
        status="new",
        assigned_to_id=assigned_id,
        created_by_id=actor.user_id,
        alerts=[alert],
    )
    db.add(incident)
    db.flush()

    db.add(
        IncidentHistory(
            incident_id=incident.id,
            user_id=actor.user_id,
            action="created",
            new_value=incident.code,
            comment=f"Incidente escalado desde la alerta #{alert.id}",
        )
    )
    db.add(
        AlertHistory(
            alert_id=alert.id,
            user_id=actor.user_id,
            action="incident_created",
            field="incident_id",
            new_value=incident.code,
            comment=f"Escalada al incidente {incident.code}",
        )
    )
    db.flush()
    db.refresh(incident)

    audit.record(
        db,
        module="incidents",
        action="create",
        actor=actor,
        entity_type="incident",
        entity_id=incident.id,
        details={"code": incident.code, "from_alert_id": alert.id, "severity": incident.severity},
    )
    return incident


# --- Incidents -------------------------------------------------------------------------------
def get_incident(db: Session, incident_id: int) -> Incident:
    """Fetch an incident by ID or raise 404."""
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise NotFoundError("Incidente no encontrado")
    return incident


def list_incidents(
    db: Session,
    status: str | None,
    severity: str | None,
    assigned_to_id: int | None,
    search: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
    page: int,
    page_size: int,
) -> tuple[list[Incident], int]:
    """Paginated list of incidents matching optional filters."""
    conds = []
    if status:
        conds.append(Incident.status == status)
    if severity:
        conds.append(Incident.severity == severity)
    if assigned_to_id is not None:
        conds.append(Incident.assigned_to_id == assigned_to_id)
    if date_from:
        conds.append(Incident.opened_at >= date_from)
    if date_to:
        conds.append(Incident.opened_at <= date_to)
    if search:
        pattern = like_pattern(search.strip())
        conds.append(
            or_(Incident.code.ilike(pattern), Incident.title.ilike(pattern), Incident.description.ilike(pattern))
        )
    stmt = select(Incident)
    if conds:
        stmt = stmt.where(and_(*conds))
    return paginate(db, stmt.order_by(Incident.opened_at.desc(), Incident.id.desc()), page, page_size)


def create_incident(db: Session, payload: IncidentCreate, actor: Actor) -> Incident:
    """Create a standalone or multi-alert security incident."""
    if payload.assigned_to_id is not None:
        user_service.get_user(db, payload.assigned_to_id)

    linked_alerts: list[Alert] = []
    if payload.alert_ids:
        unique_ids = sorted(set(payload.alert_ids))
        linked_alerts = list(db.execute(select(Alert).where(Alert.id.in_(unique_ids))).scalars())
        if len(linked_alerts) != len(unique_ids):
            raise ValidationAppError("Una o más alertas especificadas no existen")

    code = _next_incident_code(db)
    incident = Incident(
        code=code,
        title=payload.title.strip(),
        description=payload.description,
        severity=payload.severity.value,
        status="new",
        assigned_to_id=payload.assigned_to_id,
        created_by_id=actor.user_id,
        alerts=linked_alerts,
    )
    db.add(incident)
    db.flush()

    db.add(
        IncidentHistory(
            incident_id=incident.id,
            user_id=actor.user_id,
            action="created",
            new_value=incident.code,
            comment="Incidente registrado manualmente",
        )
    )
    for alert in linked_alerts:
        db.add(
            AlertHistory(
                alert_id=alert.id,
                user_id=actor.user_id,
                action="incident_created",
                field="incident_id",
                new_value=incident.code,
                comment=f"Vinculada al incidente {incident.code}",
            )
        )
    db.flush()
    db.refresh(incident)

    audit.record(
        db,
        module="incidents",
        action="create",
        actor=actor,
        entity_type="incident",
        entity_id=incident.id,
        details={"code": incident.code, "severity": incident.severity, "alert_ids": [a.id for a in linked_alerts]},
    )
    return incident


def get_incident_detail(db: Session, incident_id: int) -> IncidentDetail:
    """Load an incident with its linked alerts and complete timeline history."""
    incident = get_incident(db, incident_id)
    history = list(
        db.execute(
            select(IncidentHistory)
            .where(IncidentHistory.incident_id == incident.id)
            .order_by(IncidentHistory.created_at.asc(), IncidentHistory.id.asc())
        ).scalars()
    )
    return IncidentDetail(
        **serializers.incident_out(incident).model_dump(),
        alerts=[serializers.alert_out(a) for a in incident.alerts],
        history=[serializers.history_out(h) for h in history],
    )


def update_incident(db: Session, incident_id: int, payload: IncidentUpdate, actor: Actor) -> Incident:
    """Update incident status, severity, assignee, resolution and/or comment."""
    incident = get_incident(db, incident_id)
    fields_set = payload.model_fields_set

    target_status = payload.status.value if payload.status is not None else incident.status
    effective_resolution = (
        payload.resolution if "resolution" in fields_set else incident.resolution
    )
    if target_status == "resolved" and not (effective_resolution or "").strip():
        raise ValidationAppError(
            "Debe registrar la resolución antes de marcar el incidente como resuelto",
            details=[{"field": "resolution", "message": "La resolución es obligatoria al resolver el incidente",
                      "type": "value_error"}],
        )

    changes: dict[str, object] = {}
    status_changed = False

    if "assigned_to_id" in fields_set:
        if payload.assigned_to_id is not None:
            user_service.get_user(db, payload.assigned_to_id)
        if payload.assigned_to_id != incident.assigned_to_id:
            old_val = str(incident.assigned_to_id) if incident.assigned_to_id is not None else None
            new_val = str(payload.assigned_to_id) if payload.assigned_to_id is not None else None
            incident.assigned_to_id = payload.assigned_to_id
            db.add(
                IncidentHistory(
                    incident_id=incident.id,
                    user_id=actor.user_id,
                    action="assigned",
                    field="assigned_to_id",
                    old_value=old_val,
                    new_value=new_val,
                    comment=payload.comment,
                )
            )
            changes["assigned_to_id"] = payload.assigned_to_id

    if payload.severity is not None and payload.severity.value != incident.severity:
        old_sev = incident.severity
        incident.severity = payload.severity.value
        db.add(
            IncidentHistory(
                incident_id=incident.id,
                user_id=actor.user_id,
                action="severity_changed",
                field="severity",
                old_value=old_sev,
                new_value=incident.severity,
                comment=payload.comment,
            )
        )
        changes["severity"] = {"from": old_sev, "to": incident.severity}

    if "resolution" in fields_set and payload.resolution != incident.resolution:
        old_res = incident.resolution
        incident.resolution = payload.resolution.strip() if payload.resolution else None
        db.add(
            IncidentHistory(
                incident_id=incident.id,
                user_id=actor.user_id,
                action="resolution_updated",
                field="resolution",
                old_value=old_res,
                new_value=incident.resolution,
            )
        )
        changes["resolution"] = True

    if payload.status is not None and payload.status.value != incident.status:
        old_st = incident.status
        incident.status = payload.status.value
        incident.resolved_at = utcnow() if incident.status in CLOSED_CASE_STATUSES else None
        status_changed = True
        db.add(
            IncidentHistory(
                incident_id=incident.id,
                user_id=actor.user_id,
                action="status_changed",
                field="status",
                old_value=old_st,
                new_value=incident.status,
                comment=payload.comment,
            )
        )
        changes["status"] = {"from": old_st, "to": incident.status}

    if payload.comment and not changes:
        db.add(
            IncidentHistory(
                incident_id=incident.id,
                user_id=actor.user_id,
                action="comment",
                comment=payload.comment,
            )
        )
        changes["comment"] = True

    db.flush()
    db.refresh(incident)
    audit.record(
        db,
        module="incidents",
        action="status_change" if status_changed else "update",
        actor=actor,
        entity_type="incident",
        entity_id=incident.id,
        details=changes,
    )
    return incident


def add_incident_action(
    db: Session, incident_id: int, payload: IncidentActionRequest, actor: Actor
) -> IncidentHistory:
    """Record a structured SOC response action on an incident."""
    incident = get_incident(db, incident_id)
    entry = IncidentHistory(
        incident_id=incident.id,
        user_id=actor.user_id,
        action="response_action",
        action_type=payload.action_type.value,
        comment=payload.description.strip(),
    )
    db.add(entry)
    db.flush()
    db.refresh(entry)
    audit.record(
        db,
        module="incidents",
        action="update",
        actor=actor,
        entity_type="incident",
        entity_id=incident.id,
        details={"action": "response_action", "action_type": payload.action_type.value, "history_id": entry.id},
    )
    return entry
