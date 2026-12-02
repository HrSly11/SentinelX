"""Multi-source correlation engine, suppression, graph builder and correlation queries."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.enums import CorrelationStatus, max_severity, severity_at_least
from app.core.exceptions import NotFoundError
from app.core.security import utcnow
from app.models import Alert, AlertHistory, CorrelationRule, CorrelationRun, EventCorrelation, SecurityEvent
from app.repositories.base import like_pattern, paginate
from app.schemas.correlations import CorrelationDetail, CorrelationGraph, GraphEdge, GraphNode
from app.schemas.platform import N8nGroup
from app.services import audit, config_service, notification_service, serializers
from app.services.ai import analyzer
from app.services.audit import SYSTEM_ACTOR, Actor
from app.services.correlation import evaluator
from app.services.correlation.evaluator import KEY_LABELS, SOURCE_LABELS, EventView, Match, RuleView


@dataclass
class CorrelationOutcome:
    """Per-correlation outcome returned for orchestration (n8n)."""

    correlation: EventCorrelation
    created: bool
    alert: Alert | None
    narrative: str
    notify_slack: bool
    slack_text: str


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_event_view(ev: SecurityEvent) -> EventView:
    return EventView(
        id=ev.id,
        source_type=ev.source.source_type if ev.source else "other",
        event_type=ev.event_type,
        severity=ev.severity,
        occurred_at=ev.occurred_at,
        src_ip=str(ev.src_ip) if ev.src_ip else None,
        username=ev.username,
        hostname=ev.hostname,
        ioc_match=ev.ioc_match,
    )


def _to_rule_view(rule: CorrelationRule) -> RuleView:
    return RuleView(
        id=rule.id,
        name=rule.name,
        group_by=rule.group_by,
        window_minutes=rule.window_minutes,
        min_source_types=rule.min_source_types,
        required_source_types=tuple(rule.required_source_types or ()),
        conditions=tuple(rule.conditions or ()),
        min_events=rule.min_events,
        base_severity=rule.base_severity,
        base_score=rule.base_score,
        suppression_minutes=rule.suppression_minutes,
    )


def _merged_summary(rule_name: str, group_key_type: str, group_key_value: str, events: list[SecurityEvent]) -> str:
    source_types = sorted({e.source.source_type for e in events if e.source})
    sources_txt = ", ".join(SOURCE_LABELS.get(s, s) for s in source_types)
    w_start = min(e.occurred_at for e in events)
    w_end = max(e.occurred_at for e in events)
    return (
        f"{rule_name}: {len(events)} eventos de {len(source_types)} fuentes ({sources_txt}) "
        f"asociados a {KEY_LABELS.get(group_key_type, 'la entidad')} {group_key_value} entre "
        f"{w_start:%Y-%m-%d %H:%M} y {w_end:%H:%M} UTC."
    )


def build_correlation_graph(corr: EventCorrelation) -> CorrelationGraph:
    """Build the node/edge correlation topology (sources -> events -> central entity)."""
    nodes: list[GraphNode] = []
    edges: list[GraphEdge] = []

    entity_id = f"entity:{corr.group_key_type}:{corr.group_key_value}"
    nodes.append(
        GraphNode(
            id=entity_id,
            type="entity",
            label=f"{corr.group_key_type}: {corr.group_key_value}",
            severity=corr.severity,
        )
    )

    seen_sources: set[str] = set()
    for ev in corr.events:
        st = ev.source.source_type if ev.source else "other"
        source_node_id = f"source:{st}"
        if st not in seen_sources:
            seen_sources.add(st)
            nodes.append(
                GraphNode(
                    id=source_node_id,
                    type="source",
                    label=SOURCE_LABELS.get(st, st),
                    source_type=st,
                )
            )
        ev_node_id = f"event:{ev.id}"
        nodes.append(
            GraphNode(
                id=ev_node_id,
                type="event",
                label=f"#{ev.id} {ev.event_type}",
                severity=ev.severity,
                source_type=st,
            )
        )
        edges.append(
            GraphEdge(
                id=f"edge:{source_node_id}:{ev_node_id}",
                source=source_node_id,
                target=ev_node_id,
                label=ev.occurred_at.strftime("%H:%M:%S"),
            )
        )
        edges.append(
            GraphEdge(
                id=f"edge:{ev_node_id}:{entity_id}",
                source=ev_node_id,
                target=entity_id,
                label=ev.event_type,
            )
        )
    return CorrelationGraph(nodes=nodes, edges=edges)


def _find_suppressed(db: Session, match: Match) -> EventCorrelation | None:
    """Find a recent correlation for the same rule and entity within ``suppression_minutes``."""
    if match.rule.suppression_minutes <= 0:
        return None
    cutoff = match.window_start - timedelta(minutes=match.rule.suppression_minutes)
    return db.execute(
        select(EventCorrelation)
        .where(
            EventCorrelation.rule_id == match.rule.id,
            EventCorrelation.group_key_type == match.group_key_type,
            EventCorrelation.group_key_value == match.group_key_value,
            EventCorrelation.window_end >= cutoff,
        )
        .order_by(EventCorrelation.window_end.desc(), EventCorrelation.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def run_correlation_detailed(
    db: Session,
    trigger: str,
    window_minutes: int | None = None,
    n8n_groups: list[N8nGroup] | None = None,
    window_bounds: tuple[datetime, datetime] | None = None,
    actor: Actor = SYSTEM_ACTOR,
) -> tuple[CorrelationRun, list[CorrelationOutcome]]:
    """Execute the multi-source correlation engine and return ``(run, outcomes)``."""
    started_at = utcnow()
    rules = list(
        db.execute(select(CorrelationRule).where(CorrelationRule.is_enabled.is_(True)).order_by(CorrelationRule.id))
        .scalars()
    )
    rule_views = [_to_rule_view(r) for r in rules]

    if window_bounds is not None:
        window_start, window_end = _ensure_utc(window_bounds[0]), _ensure_utc(window_bounds[1])
    else:
        cfg_window = int(config_service.get_value(db, "correlation.window_minutes") or 15)
        if window_minutes is not None:
            effective_minutes = window_minutes
        else:
            effective_minutes = max([cfg_window] + [r.window_minutes for r in rules])
        window_end = started_at
        window_start = window_end - timedelta(minutes=effective_minutes)

    run = CorrelationRun(
        trigger=trigger,
        started_at=started_at,
        window_start=window_start,
        window_end=window_end,
        status="running",
    )
    db.add(run)
    db.flush()
    run_id = run.id

    outcomes: list[CorrelationOutcome] = []
    deferred_audits: list[dict[str, Any]] = []
    try:
        allow_ips = set(config_service.get_value(db, "correlation.allowlist_ips") or [])
        allow_users = {u.lower() for u in (config_service.get_value(db, "correlation.allowlist_users") or [])}
        min_alert_severity = str(config_service.get_value(db, "correlation.min_alert_severity") or "medium")

        events_by_id: dict[int, SecurityEvent] = {}
        groups_override: dict[tuple[str, str], list[EventView]] | None = None

        if n8n_groups is not None:
            groups_override = {}
            explicit_ids = {eid for g in n8n_groups for eid in g.event_ids}
            window_events: list[SecurityEvent] = list(
                db.execute(
                    select(SecurityEvent)
                    .where(
                        SecurityEvent.is_duplicate.is_(False),
                        or_(
                            and_(SecurityEvent.occurred_at >= window_start, SecurityEvent.occurred_at <= window_end),
                            SecurityEvent.id.in_(explicit_ids) if explicit_ids else False,
                        ),
                    )
                    .order_by(SecurityEvent.occurred_at.asc(), SecurityEvent.id.asc())
                ).scalars()
            )
            events_by_id = {e.id: e for e in window_events}

            scanned_ids: set[int] = set()
            for grp in n8n_groups:
                ktype = grp.group_key_type
                kval = grp.group_key_value.strip()
                if ktype == "src_ip" and kval in allow_ips:
                    continue
                if ktype == "username" and kval.lower() in allow_users:
                    continue
                if grp.event_ids:
                    candidates = [events_by_id[eid] for eid in grp.event_ids if eid in events_by_id]
                else:
                    target_val = kval.lower() if ktype in ("username", "hostname") else kval
                    candidates = [
                        e for e in window_events
                        if (
                            (_to_event_view(e).key(ktype) or "").lower() == target_val
                            if ktype in ("username", "hostname")
                            else _to_event_view(e).key(ktype) == target_val
                        )
                    ]
                views = sorted([_to_event_view(e) for e in candidates], key=lambda v: (v.occurred_at, v.id))
                if views:
                    key_norm = kval.lower() if ktype in ("username", "hostname") else kval
                    groups_override[(ktype, key_norm)] = views
                    scanned_ids.update(v.id for v in views)

            run.events_scanned = len(scanned_ids)
            run.groups_evaluated = len(groups_override)
            all_views = [_to_event_view(events_by_id[eid]) for eid in sorted(scanned_ids)]
        else:
            orm_events = list(
                db.execute(
                    select(SecurityEvent)
                    .where(
                        SecurityEvent.is_duplicate.is_(False),
                        SecurityEvent.occurred_at >= window_start,
                        SecurityEvent.occurred_at <= window_end,
                    )
                    .order_by(SecurityEvent.occurred_at.asc(), SecurityEvent.id.asc())
                ).scalars()
            )
            events_by_id = {e.id: e for e in orm_events}
            all_views = [_to_event_view(e) for e in orm_events]
            run.events_scanned = len(all_views)
            needed_keys = {rv.group_by for rv in rule_views}
            run.groups_evaluated = sum(
                len(evaluator.group_events(all_views, gb, allow_ips, allow_users)) for gb in needed_keys
            )

        matches = evaluator.evaluate(
            rule_views,
            all_views,
            allow_ips=allow_ips,
            allow_users=allow_users,
            groups_override=groups_override,
        )

        for match in matches:
            suppressed = _find_suppressed(db, match)
            if suppressed is not None:
                existing_ids = {e.id for e in suppressed.events}
                added = [events_by_id[eid] for eid in match.event_ids if eid in events_by_id and eid not in existing_ids]
                merged_events = sorted(list(suppressed.events) + added, key=lambda e: (e.occurred_at, e.id))
                merged_views = [_to_event_view(e) for e in merged_events]
                new_score, new_severity = evaluator.compute_risk(match.rule, merged_views)

                suppressed.events = merged_events
                suppressed.event_count = len(merged_events)
                suppressed.source_types = sorted({e.source.source_type for e in merged_events if e.source})
                suppressed.window_start = min(e.occurred_at for e in merged_events)
                suppressed.window_end = max(e.occurred_at for e in merged_events)
                suppressed.risk_score = new_score
                suppressed.severity = new_severity
                suppressed.summary = _merged_summary(
                    match.rule.name, suppressed.group_key_type, suppressed.group_key_value, merged_events
                )
                suppressed.run_id = run.id
                db.flush()

                existing_alert = db.execute(
                    select(Alert).where(Alert.correlation_id == suppressed.id).order_by(Alert.id.asc()).limit(1)
                ).scalar_one_or_none()
                if existing_alert is not None:
                    existing_alert.risk_score = max(existing_alert.risk_score, new_score)
                    existing_alert.severity = max_severity(existing_alert.severity, new_severity)
                    db.flush()

                run.correlations_updated += 1
                outcomes.append(
                    CorrelationOutcome(
                        correlation=suppressed,
                        created=False,
                        alert=existing_alert,
                        narrative=suppressed.narrative or suppressed.summary,
                        notify_slack=False,
                        slack_text=(
                            notification_service.format_slack_alert_text(existing_alert, suppressed)
                            if existing_alert
                            else suppressed.summary
                        ),
                    )
                )
                continue

            corr_events = [events_by_id[e.id] for e in match.events if e.id in events_by_id]
            corr = EventCorrelation(
                run_id=run.id,
                rule_id=match.rule.id,
                group_key_type=match.group_key_type,
                group_key_value=match.group_key_value,
                window_start=match.window_start,
                window_end=match.window_end,
                source_types=match.source_types,
                event_count=len(corr_events),
                risk_score=match.risk_score,
                severity=match.severity,
                status="new",
                summary=match.summary(),
                events=corr_events,
            )
            db.add(corr)
            db.flush()
            run.correlations_created += 1

            ai_res = analyzer.analyze_correlation(db, corr, actor=actor, record_audit=False)
            deferred_audits.append(analyzer.build_ai_audit_kwargs(ai_res, actor=actor))
            narrative = ai_res.narrative or corr.summary

            alert: Alert | None = None
            should_slack = False
            slack_text = narrative
            if severity_at_least(corr.severity, min_alert_severity):
                title = f"{match.rule.name} — {corr.group_key_type}: {corr.group_key_value}"[:255]
                alert = Alert(
                    correlation_id=corr.id,
                    title=title,
                    description=narrative,
                    severity=corr.severity,
                    status="new",
                    risk_score=corr.risk_score,
                )
                db.add(alert)
                db.flush()
                db.add(
                    AlertHistory(
                        alert_id=alert.id,
                        user_id=actor.user_id,
                        action="created",
                        comment="Alerta generada automáticamente por correlación multi-fuente",
                    )
                )
                db.flush()
                run.alerts_created += 1
                should_slack, slack_text = notification_service.notify_new_alert(
                    db,
                    alert,
                    corr,
                    actor=actor,
                    skip_live_slack=(trigger == "n8n"),
                    record_audit=False,
                    deferred_audits=deferred_audits,
                )

            outcomes.append(
                CorrelationOutcome(
                    correlation=corr,
                    created=True,
                    alert=alert,
                    narrative=narrative,
                    notify_slack=should_slack,
                    slack_text=slack_text,
                )
            )

        run.finished_at = utcnow()
        run.status = "success"
        db.flush()

        for audit_kwargs in deferred_audits:
            audit.record(db, **audit_kwargs)
        audit.record(
            db,
            module="correlation",
            action="correlation_run",
            actor=actor,
            entity_type="correlation_run",
            entity_id=run.id,
            details={
                "trigger": trigger,
                "events_scanned": run.events_scanned,
                "groups_evaluated": run.groups_evaluated,
                "correlations_created": run.correlations_created,
                "correlations_updated": run.correlations_updated,
                "alerts_created": run.alerts_created,
            },
        )
        return run, outcomes
    except Exception as exc:
        error_msg = str(exc)[:1000]
        finished_at = utcnow()
        db.rollback()
        from app.core.database import SessionLocal

        persisted_run_id: int | None = run_id
        iso_db = SessionLocal()
        try:
            failed_run = CorrelationRun(
                trigger=trigger,
                started_at=started_at,
                finished_at=finished_at,
                window_start=window_start,
                window_end=window_end,
                status="failed",
                error=error_msg,
            )
            iso_db.add(failed_run)
            iso_db.flush()
            persisted_run_id = failed_run.id
            iso_db.commit()
        except Exception:
            iso_db.rollback()
        finally:
            iso_db.close()

        audit.record_isolated(
            module="correlation",
            action="correlation_run",
            actor=actor,
            result="failure",
            entity_type="correlation_run",
            entity_id=persisted_run_id,
            details={"trigger": trigger, "error": error_msg},
        )
        raise


def run_correlation(
    db: Session,
    trigger: str,
    window_minutes: int | None = None,
    n8n_groups: list[N8nGroup] | None = None,
    window_bounds: tuple[datetime, datetime] | None = None,
    actor: Actor = SYSTEM_ACTOR,
) -> CorrelationRun:
    """Execute the correlation engine and return the persisted ``CorrelationRun``."""
    run, _ = run_correlation_detailed(
        db,
        trigger=trigger,
        window_minutes=window_minutes,
        n8n_groups=n8n_groups,
        window_bounds=window_bounds,
        actor=actor,
    )
    return run


def list_correlations(
    db: Session,
    severity: str | None,
    status: str | None,
    rule_id: int | None,
    group_key_type: str | None,
    search: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
    page: int,
    page_size: int,
) -> tuple[list[EventCorrelation], int]:
    """Paginated query for ``EventCorrelation`` records."""
    conds = []
    if severity:
        conds.append(EventCorrelation.severity == severity)
    if status:
        conds.append(EventCorrelation.status == status)
    if rule_id is not None:
        conds.append(EventCorrelation.rule_id == rule_id)
    if group_key_type:
        conds.append(EventCorrelation.group_key_type == group_key_type)
    if date_from:
        conds.append(EventCorrelation.created_at >= date_from)
    if date_to:
        conds.append(EventCorrelation.created_at <= date_to)
    if search:
        pattern = like_pattern(search.strip())
        conds.append(
            or_(
                EventCorrelation.group_key_value.ilike(pattern),
                EventCorrelation.summary.ilike(pattern),
                EventCorrelation.narrative.ilike(pattern),
            )
        )
    stmt = select(EventCorrelation)
    if conds:
        stmt = stmt.where(and_(*conds))
    return paginate(db, stmt.order_by(EventCorrelation.created_at.desc(), EventCorrelation.id.desc()), page, page_size)


def get_correlation(db: Session, correlation_id: int) -> EventCorrelation:
    """Fetch an ``EventCorrelation`` by ID or raise 404."""
    corr = db.get(EventCorrelation, correlation_id)
    if corr is None:
        raise NotFoundError("Correlación no encontrada")
    return corr


def get_correlation_detail(db: Session, correlation_id: int) -> CorrelationDetail:
    """Build the full ``CorrelationDetail`` response including events, AI analysis and graph."""
    corr = get_correlation(db, correlation_id)
    base_out = serializers.correlations_out(db, [corr])[0]
    ai_entity = serializers.latest_ai(db, corr.id)
    return CorrelationDetail(
        **base_out.model_dump(),
        narrative=corr.narrative,
        events=serializers.events_out(db, corr.events),
        ai_analysis=serializers.ai_out(ai_entity),
        graph=build_correlation_graph(corr),
    )


def update_correlation_status(
    db: Session, correlation_id: int, status: CorrelationStatus, actor: Actor
) -> EventCorrelation:
    """Update the review status of a correlation."""
    corr = get_correlation(db, correlation_id)
    old_status = corr.status
    corr.status = status.value
    db.flush()
    db.refresh(corr)
    audit.record(
        db,
        module="correlations",
        action="status_change",
        actor=actor,
        entity_type="correlation",
        entity_id=corr.id,
        details={"old_status": old_status, "new_status": corr.status},
    )
    return corr


def list_runs(db: Session, page: int, page_size: int) -> tuple[list[CorrelationRun], int]:
    """Paginated correlation engine execution history."""
    stmt = select(CorrelationRun).order_by(CorrelationRun.started_at.desc(), CorrelationRun.id.desc())
    return paginate(db, stmt, page, page_size)
