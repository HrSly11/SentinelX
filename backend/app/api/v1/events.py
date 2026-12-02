"""Event ingestion, simulation, querying, statistics and full event trace (contract 6.4)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Body, Depends, Header, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, client_ip, client_user_agent, require_permission
from app.core.exceptions import NotFoundError
from app.models import Alert, EventCorrelation, SecurityEvent, Source, correlation_events
from app.repositories.base import paginate
from app.repositories.events import build_event_query, count_by, period_conditions
from app.schemas.common import Page
from app.schemas.events import (
    EventCorrelationRef,
    EventFilters,
    EventsCreate,
    EventStats,
    IngestError,
    IngestResult,
    KeyCount,
    SecurityEventDetail,
    SecurityEventOut,
    SimulateRequest,
    SimulateResult,
    TraceStep,
)
from app.services import ingestion_service, serializers, simulator
from app.services.audit import Actor

router = APIRouter(tags=["Ingesta y Eventos"])


def _to_ingest_result(outcome: ingestion_service.IngestOutcome) -> IngestResult:
    return IngestResult(
        accepted=outcome.accepted,
        duplicates=outcome.duplicates,
        rejected=outcome.rejected,
        event_ids=outcome.event_ids,
        errors=[IngestError(**err) for err in outcome.errors],
    )


@router.post("/ingest/{source_id}", response_model=IngestResult)
def ingest_with_source_key(
    source_id: int,
    request: Request,
    payload: Any = Body(...),
    x_ingest_key: str | None = Header(default=None, alias="X-Ingest-Key"),
    db: Session = Depends(get_db),
) -> IngestResult:
    source = ingestion_service.find_source_by_key(db, source_id, x_ingest_key)
    items = ingestion_service.extract_batch(payload)
    actor = Actor(
        username=f"source:{source.name}",
        ip_address=client_ip(request),
        user_agent=client_user_agent(request),
    )
    outcome = ingestion_service.ingest(db, source, items, channel="webhook", actor=actor)
    return _to_ingest_result(outcome)


@router.post("/events", response_model=IngestResult)
def create_events_authenticated(
    payload: EventsCreate,
    ctx: AuthContext = Depends(require_permission("events:write")),
    db: Session = Depends(get_db),
) -> IngestResult:
    source = ingestion_service.get_source(db, payload.source_id)
    outcome = ingestion_service.ingest(db, source, payload.events, channel="api", actor=ctx.actor)
    return _to_ingest_result(outcome)


# Static paths /events/simulate and /events/stats MUST precede /events/{event_id}
@router.post("/events/simulate", response_model=SimulateResult)
def simulate_events_demo(
    payload: SimulateRequest,
    ctx: AuthContext = Depends(require_permission("events:write")),
    db: Session = Depends(get_db),
) -> SimulateResult:
    return simulator.simulate(db, payload.scenario, payload.minutes_ago, ctx.actor)


@router.get("/events/stats", response_model=EventStats)
def get_event_stats(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    _ctx: AuthContext = Depends(require_permission("events:read")),
    db: Session = Depends(get_db),
) -> EventStats:
    conds = period_conditions(date_from, date_to)
    by_src = count_by(db, Source.source_type, conds, join_source=True)
    by_sev = count_by(db, SecurityEvent.severity, conds)
    by_evt = count_by(db, SecurityEvent.event_type, conds)
    return EventStats(
        by_source_type=[KeyCount(key=k, count=c) for k, c in by_src],
        by_severity=[KeyCount(key=k, count=c) for k, c in by_sev],
        by_event_type=[KeyCount(key=k, count=c) for k, c in by_evt],
    )


@router.get("/events", response_model=Page[SecurityEventOut])
def list_events(
    source_id: int | None = None,
    source_type: str | None = None,
    event_type: str | None = None,
    severity: str | None = None,
    src_ip: str | None = None,
    username: str | None = None,
    hostname: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    is_duplicate: bool | None = None,
    correlated: bool | None = None,
    search: str | None = None,
    sort: Literal["occurred_at", "-occurred_at", "severity", "-severity"] = "-occurred_at",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permission("events:read")),
    db: Session = Depends(get_db),
) -> Page[SecurityEventOut]:
    filters = EventFilters(
        source_id=source_id,
        source_type=source_type,
        event_type=event_type,
        severity=severity,
        src_ip=src_ip,
        username=username,
        hostname=hostname,
        date_from=date_from,
        date_to=date_to,
        is_duplicate=is_duplicate,
        correlated=correlated,
        search=search,
        sort=sort,
    )
    stmt = build_event_query(filters)
    rows, total = paginate(db, stmt, page, page_size)
    return Page.build(serializers.events_out(db, rows), total, page, page_size)


@router.get("/events/{event_id}", response_model=SecurityEventDetail)
def get_event_detail(
    event_id: int,
    _ctx: AuthContext = Depends(require_permission("events:read")),
    db: Session = Depends(get_db),
) -> SecurityEventDetail:
    ev = db.get(SecurityEvent, event_id)
    if ev is None:
        raise NotFoundError("Evento de seguridad no encontrado")

    linked_corrs = list(
        db.execute(
            select(EventCorrelation)
            .join(correlation_events, correlation_events.c.correlation_id == EventCorrelation.id)
            .where(correlation_events.c.event_id == ev.id)
            .order_by(EventCorrelation.created_at.asc())
        ).scalars()
    )
    corr_refs = [
        EventCorrelationRef(
            id=c.id,
            severity=c.severity,
            risk_score=c.risk_score,
            group_key_type=c.group_key_type,
            group_key_value=c.group_key_value,
            created_at=c.created_at,
        )
        for c in linked_corrs
    ]

    linked_alerts: list[Alert] = []
    if linked_corrs:
        linked_alerts = list(
            db.execute(
                select(Alert)
                .where(Alert.correlation_id.in_([c.id for c in linked_corrs]))
                .order_by(Alert.created_at.asc())
            ).scalars()
        )

    trace: list[TraceStep] = [
        TraceStep(
            stage="received",
            at=ev.received_at,
            detail=f"Evento recibido desde «{ev.source.name}» mediante canal {ev.ingest_channel}.",
        ),
        TraceStep(
            stage="normalized",
            at=ev.received_at,
            detail=f"Normalizado a esquema unificado: tipo={ev.event_type}, categoría={ev.category}, severidad={ev.severity}.",
        ),
    ]
    if ev.is_duplicate:
        trace.append(
            TraceStep(
                stage="deduplicated",
                at=ev.received_at,
                detail=f"Detectado como duplicado del evento #{ev.duplicate_of_id} (excluido del motor de correlación).",
            )
        )
    ioc_note = " Coincidencia positiva con catálogo IoC." if ev.ioc_match else ""
    trace.append(
        TraceStep(
            stage="stored",
            at=ev.created_at,
            detail=f"Persistido en PostgreSQL con huella SHA-256 {ev.fingerprint[:12]}...{ioc_note}",
        )
    )
    if linked_corrs:
        first_c = linked_corrs[0]
        trace.append(
            TraceStep(
                stage="correlated",
                at=first_c.created_at,
                detail=f"Correlacionado en {len(linked_corrs)} agrupación(es); principal #{first_c.id} (riesgo {first_c.risk_score}/100).",
            )
        )
    if linked_alerts:
        first_a = linked_alerts[0]
        trace.append(
            TraceStep(
                stage="alerted",
                at=first_a.created_at,
                detail=f"Alerta #{first_a.id} generada con severidad {first_a.severity}.",
            )
        )

    base = serializers.event_out(ev, correlated=bool(linked_corrs))
    return SecurityEventDetail(
        **base.model_dump(),
        raw=ev.raw or {},
        normalized=ev.normalized or {},
        fingerprint=ev.fingerprint,
        ingest_channel=ev.ingest_channel,
        correlations=corr_refs,
        trace=trace,
    )
