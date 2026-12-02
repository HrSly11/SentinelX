"""Alerts and security incidents endpoints (contract 6.7)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, require_permission
from app.schemas.cases import (
    AlertDetail,
    AlertOut,
    AlertToIncident,
    AlertUpdate,
    CommentRequest,
    HistoryEntry,
    IncidentActionRequest,
    IncidentCreate,
    IncidentDetail,
    IncidentOut,
    IncidentUpdate,
)
from app.schemas.common import Page
from app.services import case_service, serializers

router = APIRouter(tags=["Alertas e Incidentes"])


# --- Alerts ----------------------------------------------------------------------------------
@router.get("/alerts", response_model=Page[AlertOut])
def list_alerts(
    status: str | None = None,
    severity: str | None = None,
    assigned_to_id: int | None = None,
    search: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permission("alerts:read")),
    db: Session = Depends(get_db),
) -> Page[AlertOut]:
    rows, total = case_service.list_alerts(
        db,
        status=status,
        severity=severity,
        assigned_to_id=assigned_to_id,
        search=search,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return Page.build([serializers.alert_out(a) for a in rows], total, page, page_size)


@router.get("/alerts/{alert_id}", response_model=AlertDetail)
def get_alert_detail(
    alert_id: int,
    _ctx: AuthContext = Depends(require_permission("alerts:read")),
    db: Session = Depends(get_db),
) -> AlertDetail:
    return case_service.get_alert_detail(db, alert_id)


@router.patch("/alerts/{alert_id}", response_model=AlertOut)
def update_alert(
    alert_id: int,
    payload: AlertUpdate,
    ctx: AuthContext = Depends(require_permission("alerts:write")),
    db: Session = Depends(get_db),
) -> AlertOut:
    alert = case_service.update_alert(db, alert_id, payload, ctx.actor)
    return serializers.alert_out(alert)


@router.post("/alerts/{alert_id}/comments", response_model=HistoryEntry, status_code=201)
def add_alert_comment(
    alert_id: int,
    payload: CommentRequest,
    ctx: AuthContext = Depends(require_permission("alerts:write")),
    db: Session = Depends(get_db),
) -> HistoryEntry:
    entry = case_service.add_alert_comment(db, alert_id, payload.comment, ctx.actor)
    return serializers.history_out(entry)


@router.post("/alerts/{alert_id}/incident", response_model=IncidentOut, status_code=201)
def escalate_alert(
    alert_id: int,
    payload: AlertToIncident | None = Body(default=None),
    ctx: AuthContext = Depends(require_permission("incidents:write")),
    db: Session = Depends(get_db),
) -> IncidentOut:
    inc = case_service.escalate_alert_to_incident(db, alert_id, payload or AlertToIncident(), ctx.actor)
    return serializers.incident_out(inc)


# --- Incidents -------------------------------------------------------------------------------
@router.get("/incidents", response_model=Page[IncidentOut])
def list_incidents(
    status: str | None = None,
    severity: str | None = None,
    assigned_to_id: int | None = None,
    search: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permission("incidents:read")),
    db: Session = Depends(get_db),
) -> Page[IncidentOut]:
    rows, total = case_service.list_incidents(
        db,
        status=status,
        severity=severity,
        assigned_to_id=assigned_to_id,
        search=search,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return Page.build([serializers.incident_out(i) for i in rows], total, page, page_size)


@router.post("/incidents", response_model=IncidentOut, status_code=201)
def create_incident(
    payload: IncidentCreate,
    ctx: AuthContext = Depends(require_permission("incidents:write")),
    db: Session = Depends(get_db),
) -> IncidentOut:
    inc = case_service.create_incident(db, payload, ctx.actor)
    return serializers.incident_out(inc)


@router.get("/incidents/{incident_id}", response_model=IncidentDetail)
def get_incident_detail(
    incident_id: int,
    _ctx: AuthContext = Depends(require_permission("incidents:read")),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    return case_service.get_incident_detail(db, incident_id)


@router.patch("/incidents/{incident_id}", response_model=IncidentOut)
def update_incident(
    incident_id: int,
    payload: IncidentUpdate,
    ctx: AuthContext = Depends(require_permission("incidents:write")),
    db: Session = Depends(get_db),
) -> IncidentOut:
    inc = case_service.update_incident(db, incident_id, payload, ctx.actor)
    return serializers.incident_out(inc)


@router.post("/incidents/{incident_id}/actions", response_model=HistoryEntry, status_code=201)
def add_incident_action(
    incident_id: int,
    payload: IncidentActionRequest,
    ctx: AuthContext = Depends(require_permission("incidents:write")),
    db: Session = Depends(get_db),
) -> HistoryEntry:
    entry = case_service.add_incident_action(db, incident_id, payload, ctx.actor)
    return serializers.history_out(entry)
