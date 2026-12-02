"""Operational & executive SOC dashboard aggregations (contract section 6.9)."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.enums import OPEN_CASE_STATUSES, SEVERITIES, SEVERITY_WEIGHTS, max_severity
from app.core.security import utcnow
from app.models import Alert, EventCorrelation, Incident, SecurityEvent, Source
from app.repositories.events import correlated_expr, period_conditions
from app.schemas.platform import (
    DashboardKpis,
    DashboardSummary,
    EventsBySource,
    Period,
    SeverityCount,
    StatusCount,
    SuspiciousUser,
    TimelineBucket,
    TopIp,
)
from app.services import health_service, serializers

ALL_CASE_STATUSES = ("new", "investigating", "confirmed", "dismissed", "resolved")


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _floor_bucket(dt: datetime, unit: str) -> datetime:
    dt = _utc(dt)
    if unit == "hour":
        return dt.replace(minute=0, second=0, microsecond=0)
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


def get_summary(
    db: Session,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    source_type: str | None = None,
    severity: str | None = None,
    status: str | None = None,
) -> DashboardSummary:
    """Compute the full ``DashboardSummary`` payload for the given period and filters."""
    now = utcnow()
    d_to = _utc(date_to) if date_to else now
    d_from = _utc(date_from) if date_from else (d_to - timedelta(hours=24))
    if d_from > d_to:
        d_from, d_to = d_to - timedelta(hours=24), d_to

    ev_conds = period_conditions(d_from, d_to, source_type, severity)

    # --- Event KPIs ---
    total_events = int(
        db.execute(select(func.count(SecurityEvent.id)).where(and_(*ev_conds))).scalar_one()
    )
    duplicate_events = int(
        db.execute(
            select(func.count(SecurityEvent.id)).where(SecurityEvent.is_duplicate.is_(True), *ev_conds)
        ).scalar_one()
    )
    correlated_events = int(
        db.execute(
            select(func.count(SecurityEvent.id)).where(correlated_expr(), *ev_conds)
        ).scalar_one()
    )

    # --- Correlation KPIs ---
    corr_conds = [EventCorrelation.created_at >= d_from, EventCorrelation.created_at <= d_to]
    if severity:
        corr_conds.append(EventCorrelation.severity == severity)
    if source_type:
        corr_conds.append(EventCorrelation.source_types.any(source_type))

    corr_count, avg_risk = db.execute(
        select(func.count(EventCorrelation.id), func.avg(EventCorrelation.risk_score)).where(and_(*corr_conds))
    ).one()

    # --- Alert KPIs ---
    alert_period_conds = [Alert.created_at >= d_from, Alert.created_at <= d_to]
    if severity:
        alert_period_conds.append(Alert.severity == severity)
    alert_filtered_conds = list(alert_period_conds)
    if status:
        alert_filtered_conds.append(Alert.status == status)

    alerts_total = int(
        db.execute(select(func.count(Alert.id)).where(and_(*alert_filtered_conds))).scalar_one()
    )
    open_alerts = int(
        db.execute(
            select(func.count(Alert.id)).where(Alert.status.in_(OPEN_CASE_STATUSES), *alert_filtered_conds)
        ).scalar_one()
    )

    # --- Incident KPIs ---
    inc_conds = [Incident.opened_at >= d_from, Incident.opened_at <= d_to]
    if severity:
        inc_conds.append(Incident.severity == severity)
    if status:
        inc_conds.append(Incident.status == status)

    pending_incidents = int(
        db.execute(
            select(func.count(Incident.id)).where(Incident.status.in_(OPEN_CASE_STATUSES), *inc_conds)
        ).scalar_one()
    )
    critical_incidents = int(
        db.execute(
            select(func.count(Incident.id)).where(
                Incident.severity == "critical", Incident.status.in_(OPEN_CASE_STATUSES), *inc_conds
            )
        ).scalar_one()
    )

    kpis = DashboardKpis(
        total_events=total_events,
        correlated_events=correlated_events,
        duplicate_events=duplicate_events,
        correlations=int(corr_count or 0),
        alerts=alerts_total,
        open_alerts=open_alerts,
        pending_incidents=pending_incidents,
        critical_incidents=critical_incidents,
        mean_risk_score=round(float(avg_risk or 0.0), 1),
    )

    # --- Events by source ---
    sources_stmt = select(Source)
    if source_type:
        sources_stmt = sources_stmt.where(Source.source_type == source_type)
    all_sources = list(db.execute(sources_stmt.order_by(Source.name)).scalars())
    counts_by_src_id = {
        int(sid): int(cnt)
        for sid, cnt in db.execute(
            select(SecurityEvent.source_id, func.count(SecurityEvent.id))
            .where(and_(*ev_conds))
            .group_by(SecurityEvent.source_id)
        ).all()
    }
    events_by_source = sorted(
        [
            EventsBySource(
                source_type=s.source_type,
                source_name=s.name,
                count=counts_by_src_id.get(s.id, 0),
            )
            for s in all_sources
        ],
        key=lambda item: (-item.count, item.source_name),
    )

    # --- Events timeline ---
    span = d_to - d_from
    unit = "hour" if span <= timedelta(hours=48) else "day"
    step = timedelta(hours=1) if unit == "hour" else timedelta(days=1)

    bucket_expr = func.date_trunc(unit, SecurityEvent.occurred_at).label("bucket")
    tl_rows = db.execute(
        select(bucket_expr, SecurityEvent.severity, func.count(SecurityEvent.id))
        .where(and_(*ev_conds))
        .group_by(bucket_expr, SecurityEvent.severity)
        .order_by(bucket_expr)
    ).all()

    bucket_map: dict[datetime, dict[str, int]] = defaultdict(
        lambda: {"info": 0, "low": 0, "medium": 0, "high": 0, "critical": 0}
    )
    for b_dt, sev, cnt in tl_rows:
        norm_b = _floor_bucket(b_dt, unit)
        if sev in SEVERITIES:
            bucket_map[norm_b][sev] += int(cnt)

    timeline: list[TimelineBucket] = []
    start_b = _floor_bucket(d_from, unit)
    end_b = _floor_bucket(d_to, unit)
    total_steps = int((end_b - start_b) / step) + 1
    if total_steps > 120:
        start_b = end_b - step * 119
    cursor = start_b
    while cursor <= end_b:
        vals = bucket_map.get(cursor, {"info": 0, "low": 0, "medium": 0, "high": 0, "critical": 0})
        timeline.append(
            TimelineBucket(
                bucket=cursor,
                total=sum(vals.values()),
                info=vals["info"],
                low=vals["low"],
                medium=vals["medium"],
                high=vals["high"],
                critical=vals["critical"],
            )
        )
        cursor += step

    # --- Risk distribution (events by severity) ---
    sev_counts = {
        str(sev): int(cnt)
        for sev, cnt in db.execute(
            select(SecurityEvent.severity, func.count(SecurityEvent.id))
            .where(and_(*ev_conds))
            .group_by(SecurityEvent.severity)
        ).all()
    }
    risk_distribution = [SeverityCount(severity=s, count=sev_counts.get(s, 0)) for s in SEVERITIES]

    # --- Alerts by status ---
    st_counts = {
        str(st): int(cnt)
        for st, cnt in db.execute(
            select(Alert.status, func.count(Alert.id))
            .where(and_(*alert_period_conds))
            .group_by(Alert.status)
        ).all()
    }
    alerts_by_status = [
        StatusCount(status=st, count=st_counts.get(st, 0) if (not status or status == st) else 0)
        for st in ALL_CASE_STATUSES
    ]

    # --- Top 10 source IPs ---
    ip_col = func.host(SecurityEvent.src_ip).label("ip")
    ip_rows = db.execute(
        select(
            ip_col,
            func.count(SecurityEvent.id).label("cnt"),
            func.array_agg(func.distinct(Source.source_type)).label("stypes"),
            func.array_agg(func.distinct(SecurityEvent.severity)).label("sevs"),
        )
        .join(Source, Source.id == SecurityEvent.source_id)
        .where(SecurityEvent.src_ip.is_not(None), SecurityEvent.is_duplicate.is_(False), *ev_conds)
        .group_by(ip_col)
        .order_by(func.count(SecurityEvent.id).desc())
        .limit(10)
    ).all()
    top_ips = [
        TopIp(
            ip=str(ip),
            count=int(cnt),
            source_types=sorted(s for s in (stypes or []) if s),
            max_severity=max_severity(*(sevs or [])),
        )
        for ip, cnt, stypes, sevs in ip_rows
    ]

    # --- Top 10 suspicious users ---
    user_ev_rows = db.execute(
        select(
            SecurityEvent.username,
            func.count(SecurityEvent.id).label("cnt"),
            func.array_agg(func.distinct(Source.source_type)).label("stypes"),
            func.array_agg(func.distinct(SecurityEvent.severity)).label("sevs"),
        )
        .join(Source, Source.id == SecurityEvent.source_id)
        .where(SecurityEvent.username.is_not(None), SecurityEvent.is_duplicate.is_(False), *ev_conds)
        .group_by(SecurityEvent.username)
    ).all()

    user_corr_rows = db.execute(
        select(
            EventCorrelation.group_key_value,
            func.count(EventCorrelation.id),
            func.max(EventCorrelation.risk_score),
        )
        .where(EventCorrelation.group_key_type == "username", *corr_conds)
        .group_by(EventCorrelation.group_key_value)
    ).all()
    corr_by_user = {str(u): (int(c), int(r or 0)) for u, c, r in user_corr_rows}

    suspicious: list[SuspiciousUser] = []
    for uname, cnt, stypes, sevs in user_ev_rows:
        if not uname:
            continue
        c_count, c_score = corr_by_user.get(uname, (0, 0))
        st_list = sorted(s for s in (stypes or []) if s)
        heuristic = min(50, max((SEVERITY_WEIGHTS.get(s, 0) * 3 for s in (sevs or [])), default=0) + 5 * len(st_list))
        score = max(c_score, heuristic)
        suspicious.append(
            SuspiciousUser(
                username=uname,
                risk_score=score,
                events=int(cnt),
                source_types=st_list,
                correlations=c_count,
            )
        )
    suspicious.sort(key=lambda u: (-u.risk_score, -u.correlations, -u.events, u.username))
    suspicious_users = suspicious[:10]

    # --- Recent 8 correlations ---
    recent_rows = list(
        db.execute(
            select(EventCorrelation)
            .where(and_(*corr_conds))
            .order_by(EventCorrelation.created_at.desc(), EventCorrelation.id.desc())
            .limit(8)
        ).scalars()
    )
    recent_correlations = serializers.correlations_out(db, recent_rows)

    return DashboardSummary(
        period=Period(date_from=d_from, date_to=d_to),
        kpis=kpis,
        events_by_source=events_by_source,
        events_timeline=timeline,
        risk_distribution=risk_distribution,
        alerts_by_status=alerts_by_status,
        top_ips=top_ips,
        suspicious_users=suspicious_users,
        recent_correlations=recent_correlations,
        services=health_service.check_services(db),
    )
