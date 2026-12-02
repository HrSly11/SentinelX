"""Dataset assembly for all 13 operational and executive report types (contract section 6.10)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.enums import OPEN_CASE_STATUSES, SEVERITIES
from app.core.exceptions import ValidationAppError
from app.core.security import utcnow
from app.models import (
    Alert,
    AuditLog,
    CorrelationRun,
    EventCorrelation,
    Incident,
    SecurityEvent,
    Source,
    UserModuleSession,
)
from app.repositories.events import correlated_expr, period_conditions
from app.schemas.platform import ReportFilters, ReportRequest, ReportTypeOut
from app.services import config_service, dashboard_service

SEVERITY_LABELS = {
    "info": "Informativa",
    "low": "Baja",
    "medium": "Media",
    "high": "Alta",
    "critical": "Crítica",
}
STATUS_LABELS = {
    "new": "Nueva",
    "investigating": "En investigación",
    "confirmed": "Confirmada",
    "dismissed": "Descartada",
    "resolved": "Resuelta",
}
SOURCE_LABELS = {
    "vpn": "VPN",
    "edr": "EDR",
    "firewall": "Firewall",
    "active_directory": "Active Directory",
    "other": "Otra",
}

REPORT_CATALOGUE: list[ReportTypeOut] = [
    ReportTypeOut(
        key="events_summary",
        name="Resumen operativo de eventos",
        category="operational",
        description="Distribución de eventos normalizados por tipo, categoría y severidad.",
    ),
    ReportTypeOut(
        key="events_by_source",
        name="Eventos por fuente de telemetría",
        category="operational",
        description="Volumen de eventos, duplicados y detecciones IoC desglosados por fuente.",
    ),
    ReportTypeOut(
        key="correlations",
        name="Correlaciones multi-fuente detectadas",
        category="operational",
        description="Listado detallado de correlaciones generadas, entidades, reglas y puntaje de riesgo.",
    ),
    ReportTypeOut(
        key="alerts",
        name="Gestión de alertas SOC",
        category="operational",
        description="Estado operativo de alertas, responsables asignados y severidades.",
    ),
    ReportTypeOut(
        key="incidents",
        name="Incidentes de seguridad y respuesta",
        category="operational",
        description="Registro de incidentes abiertos y resueltos con alertas vinculadas.",
    ),
    ReportTypeOut(
        key="analyst_activity",
        name="Actividad de analistas y trazabilidad",
        category="operational",
        description="Acciones registradas en bitácora y sesiones por módulo de los operadores.",
    ),
    ReportTypeOut(
        key="event_history",
        name="Historial detallado de eventos",
        category="operational",
        description="Muestra cronológica de eventos normalizados recibidos en el periodo.",
    ),
    ReportTypeOut(
        key="executive_summary",
        name="Resumen ejecutivo de ciberseguridad",
        category="executive",
        description="Panorama integral de postura de monitoreo, riesgo promedio y casos críticos.",
    ),
    ReportTypeOut(
        key="kpis",
        name="Indicadores clave de desempeño (KPIs SOC)",
        category="executive",
        description="Métricas consolidadas de volumen, correlación, atención de alertas e incidentes.",
    ),
    ReportTypeOut(
        key="alert_trends",
        name="Tendencias de alertas",
        category="executive",
        description="Evolución temporal y distribución por estado de las alertas generadas.",
    ),
    ReportTypeOut(
        key="risk_distribution",
        name="Distribución de riesgo organizacional",
        category="executive",
        description="Concentración de riesgo por severidad, entidades expuestas y fuentes críticas.",
    ),
    ReportTypeOut(
        key="incident_trends",
        name="Evolución y resolución de incidentes",
        category="executive",
        description="Análisis gerencial de incidentes por severidad, estado y tasa de cierre.",
    ),
    ReportTypeOut(
        key="correlation_effectiveness",
        name="Efectividad del motor de correlación",
        category="executive",
        description="Tasa de reducción de ruido, ejecuciones del motor y rendimiento por regla.",
    ),
]

REPORT_BY_KEY: dict[str, ReportTypeOut] = {r.key: r for r in REPORT_CATALOGUE}


@dataclass
class ReportDataset:
    """Normalized data container consumed by PDF, DOCX and XLSX builders."""

    key: str
    title: str
    category: Literal["operational", "executive"]
    description: str
    platform_name: str
    organization: str
    date_from: datetime
    date_to: datetime
    generated_at: datetime
    generated_by: str
    applied_filters: dict[str, str]
    summary_metrics: list[tuple[str, str]]
    chart_title: str
    chart_kind: Literal["bar", "line", "pie"]
    chart_series: list[tuple[str, float]]
    columns: list[str]
    rows: list[list[Any]]
    recommendations: list[str] = field(default_factory=list)


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _fmt_dt(dt: datetime | None) -> str:
    if dt is None:
        return "—"
    return _utc(dt).strftime("%Y-%m-%d %H:%M UTC")


def _describe_filters(f: ReportFilters | None) -> dict[str, str]:
    if f is None:
        return {"Filtros adicionales": "Ninguno (todos los registros del periodo)"}
    out: dict[str, str] = {}
    if f.source_type:
        out["Tipo de fuente"] = SOURCE_LABELS.get(f.source_type, f.source_type)
    if f.severity:
        out["Severidad"] = SEVERITY_LABELS.get(f.severity.value, f.severity.value)
    if f.status:
        out["Estado"] = STATUS_LABELS.get(f.status, f.status)
    return out or {"Filtros adicionales": "Ninguno (todos los registros del periodo)"}


def _executive_recommendations(
    total_events: int,
    correlations: int,
    open_alerts: int,
    critical_incidents: int,
    mean_risk: float,
) -> list[str]:
    recs: list[str] = []
    if critical_incidents > 0:
        recs.append(
            f"Priorizar la contención y cierre documentado de los {critical_incidents} incidente(s) crítico(s) pendientes."
        )
    if open_alerts > 0:
        recs.append(
            f"Asignar responsable y clasificar las {open_alerts} alerta(s) abiertas para reducir el tiempo medio de respuesta."
        )
    if mean_risk >= 65:
        recs.append(
            f"El puntaje de riesgo promedio ({mean_risk:.1f}/100) se ubica en banda alta; revisar controles de acceso VPN y privilegios en Active Directory."
        )
    if correlations > 0 and total_events > 0:
        ratio = (1.0 - min(correlations / max(total_events, 1), 1.0)) * 100
        recs.append(
            f"Mantener la calibración de reglas multi-fuente (consolidación actual del {ratio:.1f}% frente a eventos individuales) conforme al control ISO/IEC 27001 A.8.16."
        )
    recs.append(
        "Verificar periódicamente la integridad criptográfica de la bitácora y actualizar el catálogo de indicadores de compromiso (IoC)."
    )
    return recs


def build_report_dataset(db: Session, req: ReportRequest, generated_by: str) -> ReportDataset:
    """Query PostgreSQL and construct the structured ``ReportDataset`` for ``req``."""
    spec = REPORT_BY_KEY.get(req.report_type)
    if spec is None:
        raise ValidationAppError(f"Tipo de reporte desconocido: {req.report_type}")

    d_from = _utc(req.date_from)
    d_to = _utc(req.date_to)
    if d_to < d_from:
        raise ValidationAppError("La fecha final debe ser posterior o igual a la fecha inicial")

    f = req.filters or ReportFilters()
    sev_val = f.severity.value if f.severity else None
    ev_conds = period_conditions(d_from, d_to, f.source_type, sev_val)

    platform_name = str(config_service.get_value(db, "platform.name") or "SentinelX")
    organization = str(config_service.get_value(db, "platform.organization") or "Organización Demo")
    dash = dashboard_service.get_summary(db, d_from, d_to, f.source_type, sev_val, f.status)
    k = dash.kpis

    summary_metrics: list[tuple[str, str]] = [
        ("Eventos totales", str(k.total_events)),
        ("Correlaciones detectadas", str(k.correlations)),
        ("Alertas abiertas", str(k.open_alerts)),
        ("Incidentes pendientes", str(k.pending_incidents)),
        ("Riesgo medio", f"{k.mean_risk_score:.1f} / 100"),
    ]
    chart_title = "Eventos por severidad"
    chart_kind: Literal["bar", "line", "pie"] = "bar"
    chart_series: list[tuple[str, float]] = [
        (SEVERITY_LABELS.get(item.severity, item.severity), float(item.count)) for item in dash.risk_distribution
    ]
    columns: list[str] = []
    rows: list[list[Any]] = []

    if spec.key == "events_summary":
        by_type = db.execute(
            select(SecurityEvent.event_type, SecurityEvent.category, SecurityEvent.severity, func.count(SecurityEvent.id))
            .where(and_(*ev_conds))
            .group_by(SecurityEvent.event_type, SecurityEvent.category, SecurityEvent.severity)
            .order_by(func.count(SecurityEvent.id).desc())
        ).all()
        columns = ["Tipo de evento", "Categoría", "Severidad", "Cantidad"]
        rows = [[et, cat, SEVERITY_LABELS.get(sev, sev), int(cnt)] for et, cat, sev, cnt in by_type]
        chart_title = "Eventos por tipo (principales)"
        top_et: dict[str, float] = {}
        for et, _, _, cnt in by_type:
            top_et[et] = top_et.get(et, 0.0) + float(cnt)
        chart_series = list(top_et.items())[:8] or [("Sin eventos", 0.0)]

    elif spec.key == "events_by_source":
        src_stmt = (
            select(
                Source.name,
                Source.source_type,
                Source.operational_status,
                func.count(SecurityEvent.id),
                func.count(SecurityEvent.id).filter(SecurityEvent.is_duplicate.is_(True)),
                func.count(SecurityEvent.id).filter(SecurityEvent.ioc_match.is_(True)),
            )
            .outerjoin(SecurityEvent, and_(SecurityEvent.source_id == Source.id, *ev_conds))
            .group_by(Source.id)
            .order_by(func.count(SecurityEvent.id).desc(), Source.name.asc())
        )
        if f.source_type:
            src_stmt = src_stmt.where(Source.source_type == f.source_type)
        src_rows = db.execute(src_stmt).all()
        columns = ["Fuente", "Tipo", "Estado operativo", "Eventos", "Duplicados", "Coincidencias IoC"]
        rows = [
            [name, SOURCE_LABELS.get(st, st), op_st, int(tot), int(dups), int(iocs)]
            for name, st, op_st, tot, dups, iocs in src_rows
        ]
        chart_title = "Eventos recibidos por fuente"
        chart_kind = "bar"
        chart_series = [(str(name)[:24], float(tot)) for name, _, _, tot, _, _ in src_rows] or [("Sin fuentes", 0.0)]

    elif spec.key == "correlations":
        c_conds = [EventCorrelation.created_at >= d_from, EventCorrelation.created_at <= d_to]
        if sev_val:
            c_conds.append(EventCorrelation.severity == sev_val)
        if f.source_type:
            c_conds.append(EventCorrelation.source_types.any(f.source_type))
        corrs = list(
            db.execute(
                select(EventCorrelation)
                .where(and_(*c_conds))
                .order_by(EventCorrelation.risk_score.desc(), EventCorrelation.created_at.desc())
                .limit(250)
            ).scalars()
        )
        columns = ["ID", "Fecha UTC", "Regla", "Entidad", "Fuentes", "Eventos", "Riesgo", "Severidad"]
        rows = [
            [
                c.id,
                _fmt_dt(c.created_at),
                c.rule.name if c.rule else "—",
                f"{c.group_key_type}={c.group_key_value}",
                ", ".join(c.source_types or []),
                c.event_count,
                c.risk_score,
                SEVERITY_LABELS.get(c.severity, c.severity),
            ]
            for c in corrs
        ]
        chart_title = "Correlaciones por severidad"
        sev_tally = {s: 0.0 for s in SEVERITIES}
        for c in corrs:
            sev_tally[c.severity] = sev_tally.get(c.severity, 0.0) + 1.0
        chart_series = [(SEVERITY_LABELS[s], sev_tally[s]) for s in SEVERITIES]

    elif spec.key == "alerts":
        a_conds = [Alert.created_at >= d_from, Alert.created_at <= d_to]
        if sev_val:
            a_conds.append(Alert.severity == sev_val)
        if f.status:
            a_conds.append(Alert.status == f.status)
        alerts_list = list(
            db.execute(select(Alert).where(and_(*a_conds)).order_by(Alert.created_at.desc()).limit(250)).scalars()
        )
        columns = ["ID", "Fecha UTC", "Título", "Severidad", "Riesgo", "Estado", "Responsable"]
        rows = [
            [
                a.id,
                _fmt_dt(a.created_at),
                a.title,
                SEVERITY_LABELS.get(a.severity, a.severity),
                a.risk_score,
                STATUS_LABELS.get(a.status, a.status),
                a.assigned_to.full_name if a.assigned_to else "Sin asignar",
            ]
            for a in alerts_list
        ]
        chart_title = "Alertas por estado"
        chart_kind = "pie"
        chart_series = [
            (STATUS_LABELS.get(item.status, item.status), float(item.count)) for item in dash.alerts_by_status
        ]

    elif spec.key == "incidents":
        i_conds = [Incident.opened_at >= d_from, Incident.opened_at <= d_to]
        if sev_val:
            i_conds.append(Incident.severity == sev_val)
        if f.status:
            i_conds.append(Incident.status == f.status)
        inc_list = list(
            db.execute(select(Incident).where(and_(*i_conds)).order_by(Incident.opened_at.desc()).limit(250)).scalars()
        )
        columns = ["Código", "Apertura UTC", "Título", "Severidad", "Estado", "Alertas", "Responsable"]
        rows = [
            [
                inc.code,
                _fmt_dt(inc.opened_at),
                inc.title,
                SEVERITY_LABELS.get(inc.severity, inc.severity),
                STATUS_LABELS.get(inc.status, inc.status),
                len(inc.alerts),
                inc.assigned_to.full_name if inc.assigned_to else "Sin asignar",
            ]
            for inc in inc_list
        ]
        chart_title = "Incidentes por severidad"
        inc_sev = {s: 0.0 for s in SEVERITIES}
        for inc in inc_list:
            inc_sev[inc.severity] = inc_sev.get(inc.severity, 0.0) + 1.0
        chart_series = [(SEVERITY_LABELS[s], inc_sev[s]) for s in SEVERITIES]

    elif spec.key == "analyst_activity":
        act_rows = db.execute(
            select(
                func.coalesce(AuditLog.username, "sistema"),
                AuditLog.module,
                func.count(AuditLog.id),
                func.count(AuditLog.id).filter(AuditLog.result == "success"),
                func.count(AuditLog.id).filter(AuditLog.result != "success"),
            )
            .where(AuditLog.created_at >= d_from, AuditLog.created_at <= d_to)
            .group_by(func.coalesce(AuditLog.username, "sistema"), AuditLog.module)
            .order_by(func.count(AuditLog.id).desc())
        ).all()
        mod_time = int(
            db.execute(
                select(func.coalesce(func.sum(UserModuleSession.duration_seconds), 0)).where(
                    UserModuleSession.entered_at >= d_from, UserModuleSession.entered_at <= d_to
                )
            ).scalar_one()
        )
        summary_metrics.append(("Tiempo total en módulos (s)", str(mod_time)))
        columns = ["Operador", "Módulo", "Acciones totales", "Exitosas", "Fallidas/Denegadas"]
        rows = [[str(u), str(m), int(tot), int(ok), int(nok)] for u, m, tot, ok, nok in act_rows]
        per_user: dict[str, float] = {}
        for u, _, tot, _, _ in act_rows:
            per_user[str(u)] = per_user.get(str(u), 0.0) + float(tot)
        chart_title = "Acciones auditadas por operador"
        chart_series = list(per_user.items())[:8] or [("Sin actividad", 0.0)]

    elif spec.key == "event_history":
        evs = list(
            db.execute(
                select(SecurityEvent)
                .where(and_(*ev_conds))
                .order_by(SecurityEvent.occurred_at.desc(), SecurityEvent.id.desc())
                .limit(300)
            ).scalars()
        )
        columns = ["ID", "Ocurrido UTC", "Fuente", "Tipo", "Severidad", "IP origen", "Usuario", "Equipo"]
        rows = [
            [
                e.id,
                _fmt_dt(e.occurred_at),
                e.source.name if e.source else "—",
                e.event_type,
                SEVERITY_LABELS.get(e.severity, e.severity),
                str(e.src_ip) if e.src_ip else "—",
                e.username or "—",
                e.hostname or "—",
            ]
            for e in evs
        ]
        chart_title = "Serie temporal de eventos"
        chart_kind = "line"
        chart_series = [
            (b.bucket.strftime("%m-%d %H:%M"), float(b.total)) for b in dash.events_timeline[-24:]
        ] or [("Periodo", 0.0)]

    elif spec.key == "executive_summary":
        columns = ["Indicador gerencial", "Valor en el periodo", "Observación"]
        rows = [
            ["Eventos procesados", k.total_events, "Telemetría normalizada multi-fuente"],
            ["Eventos correlacionados", k.correlated_events, "Eventos vinculados a campañas o incidentes"],
            ["Eventos duplicados filtrados", k.duplicate_events, "Reducción de ruido en ingesta"],
            ["Correlaciones multi-fuente", k.correlations, "Cruces entre 2 o más fuentes independientes"],
            ["Alertas totales / abiertas", f"{k.alerts} / {k.open_alerts}", "Casos accionables para el SOC"],
            ["Incidentes pendientes / críticos", f"{k.pending_incidents} / {k.critical_incidents}",
             "Seguimiento prioritario"],
            ["Puntaje medio de riesgo", f"{k.mean_risk_score:.1f} / 100", "Promedio de correlaciones del periodo"],
        ]
        chart_title = "Eventos por fuente de monitoreo"
        chart_kind = "bar"
        chart_series = [(s.source_name[:22], float(s.count)) for s in dash.events_by_source] or [("Sin datos", 0.0)]

    elif spec.key == "kpis":
        dedup_rate = (k.duplicate_events / k.total_events * 100.0) if k.total_events else 0.0
        corr_ratio = (k.correlated_events / k.total_events * 100.0) if k.total_events else 0.0
        closed_alerts = max(0, k.alerts - k.open_alerts)
        close_rate = (closed_alerts / k.alerts * 100.0) if k.alerts else 100.0
        columns = ["KPI", "Valor", "Meta referencial", "Interpretación"]
        rows = [
            ["Volumen de eventos analizados", k.total_events, "Monitoreo continuo", "Cobertura de fuentes activas"],
            ["Tasa de deduplicación (%)", f"{dedup_rate:.1f}%", "< 15%", "Higiene de telemetría entrante"],
            ["Proporción de eventos correlacionados (%)", f"{corr_ratio:.1f}%", "Focalización",
             "Eventos asociados a patrones multi-fuente"],
            ["Tasa de atención/cierre de alertas (%)", f"{close_rate:.1f}%", ">= 80%",
             "Capacidad operativa de respuesta SOC"],
            ["Puntaje medio de riesgo", f"{k.mean_risk_score:.1f}", "< 65", "Exposición media de hallazgos"],
            ["Incidentes críticos abiertos", k.critical_incidents, "0", "Impacto potencial alto"],
        ]
        chart_title = "Comparativa de indicadores operativos"
        chart_kind = "bar"
        chart_series = [
            ("Eventos", float(k.total_events)),
            ("Correlac.", float(k.correlations)),
            ("Alertas", float(k.alerts)),
            ("Abiertas", float(k.open_alerts)),
            ("Inc. pend.", float(k.pending_incidents)),
        ]

    elif spec.key == "alert_trends":
        columns = ["Estado de alerta", "Cantidad", "Porcentaje"]
        sum_al = sum(x.count for x in dash.alerts_by_status)
        rows = [
            [
                STATUS_LABELS.get(x.status, x.status),
                x.count,
                f"{(x.count / sum_al * 100.0):.1f}%" if sum_al > 0 else "0.0%",
            ]
            for x in dash.alerts_by_status
        ]
        chart_title = "Distribución de alertas por estado"
        chart_kind = "pie"
        chart_series = [(STATUS_LABELS.get(x.status, x.status), float(x.count)) for x in dash.alerts_by_status]

    elif spec.key == "risk_distribution":
        columns = ["Usuario / Entidad", "Puntaje de riesgo", "Eventos", "Fuentes involucradas", "Correlaciones"]
        rows = [
            [u.username, u.risk_score, u.events, ", ".join(u.source_types), u.correlations]
            for u in dash.suspicious_users
        ]
        if not rows:
            rows = [["Sin entidades de riesgo en el periodo", 0, 0, "—", 0]]
        chart_title = "Distribución de eventos por severidad"
        chart_kind = "pie"
        chart_series = [
            (SEVERITY_LABELS.get(r.severity, r.severity), float(r.count)) for r in dash.risk_distribution
        ]

    elif spec.key == "incident_trends":
        inc_rows = db.execute(
            select(
                Incident.severity,
                func.count(Incident.id),
                func.count(Incident.id).filter(Incident.status.in_(OPEN_CASE_STATUSES)),
                func.count(Incident.id).filter(Incident.status == "resolved"),
            )
            .where(Incident.opened_at >= d_from, Incident.opened_at <= d_to)
            .group_by(Incident.severity)
        ).all()
        by_sev = {str(s): (int(t), int(op), int(res)) for s, t, op, res in inc_rows}
        columns = ["Severidad", "Total incidentes", "Abiertos / En curso", "Resueltos"]
        rows = [
            [SEVERITY_LABELS[s], by_sev.get(s, (0, 0, 0))[0], by_sev.get(s, (0, 0, 0))[1],
             by_sev.get(s, (0, 0, 0))[2]]
            for s in SEVERITIES
        ]
        chart_title = "Incidentes por severidad"
        chart_kind = "bar"
        chart_series = [(SEVERITY_LABELS[s], float(by_sev.get(s, (0, 0, 0))[0])) for s in SEVERITIES]

    elif spec.key == "correlation_effectiveness":
        runs = list(
            db.execute(
                select(CorrelationRun)
                .where(CorrelationRun.started_at >= d_from, CorrelationRun.started_at <= d_to)
                .order_by(CorrelationRun.started_at.desc())
                .limit(100)
            ).scalars()
        )
        non_dup_events = max(0, k.total_events - k.duplicate_events)
        noise_reduction = (
            (1.0 - (k.alerts / non_dup_events)) * 100.0 if non_dup_events > 0 and k.alerts <= non_dup_events else 100.0
        )
        summary_metrics.append(("Reducción de ruido estimada", f"{max(0.0, noise_reduction):.1f}%"))
        columns = ["Ejecución", "Disparador", "Inicio UTC", "Eventos evaluados", "Grupos", "Nuevas", "Suprimidas",
                   "Alertas"]
        rows = [
            [
                r.id,
                r.trigger,
                _fmt_dt(r.started_at),
                r.events_scanned,
                r.groups_evaluated,
                r.correlations_created,
                r.correlations_updated,
                r.alerts_created,
            ]
            for r in runs
        ]
        chart_title = "Embudo de reducción de ruido"
        chart_kind = "bar"
        chart_series = [
            ("Eventos brutos", float(k.total_events)),
            ("No duplicados", float(non_dup_events)),
            ("Correlaciones", float(k.correlations)),
            ("Alertas", float(k.alerts)),
        ]

    if not rows:
        rows = [["Sin registros en el periodo seleccionado"] + ["—"] * max(0, len(columns) - 1)]

    recommendations = (
        _executive_recommendations(
            k.total_events, k.correlations, k.open_alerts, k.critical_incidents, k.mean_risk_score
        )
        if spec.category == "executive"
        else []
    )

    return ReportDataset(
        key=spec.key,
        title=spec.name,
        category=spec.category,
        description=spec.description,
        platform_name=platform_name,
        organization=organization,
        date_from=d_from,
        date_to=d_to,
        generated_at=utcnow(),
        generated_by=generated_by,
        applied_filters=_describe_filters(req.filters),
        summary_metrics=summary_metrics,
        chart_title=chart_title,
        chart_kind=chart_kind,
        chart_series=chart_series,
        columns=columns,
        rows=rows,
        recommendations=recommendations,
    )
