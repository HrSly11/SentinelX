"""Dashboard, reports, notifications, configuration, IoC, health and n8n endpoints (6.9-6.12)."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app import __version__
from app.core.database import get_db
from app.core.deps import (
    AuthContext,
    client_ip,
    client_user_agent,
    get_auth,
    require_permission,
    require_service_key,
)
from app.core.security import utcnow
from app.models import SystemConfiguration
from app.schemas.common import CountResponse, Page
from app.schemas.platform import (
    ConfigItemOut,
    ConfigUpdate,
    DashboardSummary,
    GeneratedReportOut,
    HealthOut,
    IocIn,
    IocOut,
    JMeterSummaryOut,
    N8nAuditRequest,
    N8nCorrelateRequest,
    N8nCorrelateResponse,
    N8nCorrelationResult,
    NotificationOut,
    OkResponse,
    ReportRequest,
    ReportTypeOut,
    ServiceHealth,
    SlackTestResult,
)
from app.services import (
    audit,
    config_service,
    dashboard_service,
    health_service,
    ioc_service,
    notification_service,
    scheduler,
    serializers,
)
from app.services.audit import Actor
from app.services.config_service import SECRET_MASK
from app.services.correlation import engine as correlation_engine
from app.services.reports import service as report_service

router = APIRouter(tags=["Plataforma, Reportes e Integraciones"])


# --- Dashboard (6.9) -------------------------------------------------------------------------
@router.get("/dashboard/summary", response_model=DashboardSummary)
def get_dashboard_summary(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    source_type: str | None = None,
    severity: str | None = None,
    status: str | None = None,
    _ctx: AuthContext = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
) -> DashboardSummary:
    return dashboard_service.get_summary(
        db,
        date_from=date_from,
        date_to=date_to,
        source_type=source_type,
        severity=severity,
        status=status,
    )


# --- Reports (6.10) --------------------------------------------------------------------------
@router.get("/reports/types", response_model=list[ReportTypeOut])
def get_report_types(
    _ctx: AuthContext = Depends(require_permission("reports:read")),
) -> list[ReportTypeOut]:
    return report_service.list_report_types()


@router.post("/reports/generate")
def generate_report_file(
    payload: ReportRequest,
    ctx: AuthContext = Depends(require_permission("reports:generate")),
    db: Session = Depends(get_db),
) -> Response:
    label = f"{ctx.user.full_name} ({ctx.user.username})"
    content, file_name, media_type = report_service.generate_report(
        db, payload, generated_by_label=label, actor=ctx.actor
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )


@router.get("/reports/history", response_model=Page[GeneratedReportOut])
def list_report_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
) -> Page[GeneratedReportOut]:
    items, total = report_service.list_history(db, page=page, page_size=page_size)
    return Page.build(items, total, page, page_size)


# --- Notifications (6.11) — static paths BEFORE /notifications/{id}/read ---------------------
def _notif_out(row) -> NotificationOut:
    return NotificationOut.model_validate(row, from_attributes=True)


@router.get("/notifications/me", response_model=Page[NotificationOut])
def list_my_notifications(
    unread_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> Page[NotificationOut]:
    rows, total = notification_service.list_for_user(
        db, user_id=ctx.user.id, unread_only=unread_only, page=page, page_size=page_size
    )
    return Page.build([_notif_out(r) for r in rows], total, page, page_size)


@router.get("/notifications/me/unread-count", response_model=CountResponse)
def get_my_unread_count(
    ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> CountResponse:
    return CountResponse(count=notification_service.unread_count(db, ctx.user.id))


@router.post("/notifications/read-all", status_code=204)
def mark_all_my_notifications_read(
    ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> Response:
    notification_service.mark_all_read(db, ctx.user.id)
    return Response(status_code=204)


@router.post("/notifications/test-slack", response_model=SlackTestResult)
def test_slack_channel(
    ctx: AuthContext = Depends(require_permission("notifications:write")),
    db: Session = Depends(get_db),
) -> SlackTestResult:
    return notification_service.test_slack(db, ctx.actor)


@router.get("/notifications", response_model=Page[NotificationOut])
def list_all_notifications(
    channel: str | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permission("notifications:read")),
    db: Session = Depends(get_db),
) -> Page[NotificationOut]:
    rows, total = notification_service.list_all(db, channel=channel, status=status, page=page, page_size=page_size)
    return Page.build([_notif_out(r) for r in rows], total, page, page_size)


@router.patch("/notifications/{notification_id}/read", status_code=204)
def mark_notification_read(
    notification_id: int,
    ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> Response:
    notification_service.mark_read(db, notification_id, ctx.user.id)
    return Response(status_code=204)


# --- Configuration (6.11) --------------------------------------------------------------------
def _config_out(row: SystemConfiguration) -> ConfigItemOut:
    return ConfigItemOut(
        key=row.key,
        value=SECRET_MASK if row.is_secret and row.value else row.value,
        category=row.category,
        description=row.description,
        is_secret=row.is_secret,
        updated_at=row.updated_at,
        updated_by=serializers.user_ref(row.updated_by),
    )


@router.get("/config", response_model=list[ConfigItemOut])
def list_configuration(
    _ctx: AuthContext = Depends(require_permission("config:read")),
    db: Session = Depends(get_db),
) -> list[ConfigItemOut]:
    return [_config_out(r) for r in config_service.list_items(db)]


@router.put("/config/{key}", response_model=ConfigItemOut)
def update_configuration_key(
    key: str,
    payload: ConfigUpdate,
    ctx: AuthContext = Depends(require_permission("config:write")),
    db: Session = Depends(get_db),
) -> ConfigItemOut:
    row, old_val = config_service.set_value(db, key, payload.value, ctx.user.id)
    if key == "correlation.interval_minutes":
        scheduler.reschedule_interval(int(row.value))
    audit.record(
        db,
        module="config",
        action="update",
        actor=ctx.actor,
        entity_type="config",
        entity_id=key,
        details={
            "key": key,
            "old_value": SECRET_MASK if row.is_secret else old_val,
            "new_value": SECRET_MASK if row.is_secret else row.value,
        },
    )
    return _config_out(row)


# --- Indicators of Compromise (6.11) ---------------------------------------------------------
@router.get("/iocs", response_model=Page[IocOut])
def list_iocs(
    ioc_type: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permission("iocs:read")),
    db: Session = Depends(get_db),
) -> Page[IocOut]:
    rows, total = ioc_service.list_iocs(
        db, ioc_type=ioc_type, is_active=is_active, search=search, page=page, page_size=page_size
    )
    items = [IocOut.model_validate(r, from_attributes=True) for r in rows]
    return Page.build(items, total, page, page_size)


@router.post("/iocs", response_model=IocOut, status_code=201)
def create_ioc(
    payload: IocIn,
    ctx: AuthContext = Depends(require_permission("iocs:write")),
    db: Session = Depends(get_db),
) -> IocOut:
    row = ioc_service.create_ioc(db, payload, ctx.actor)
    return IocOut.model_validate(row, from_attributes=True)


@router.put("/iocs/{ioc_id}", response_model=IocOut)
def update_ioc(
    ioc_id: int,
    payload: IocIn,
    ctx: AuthContext = Depends(require_permission("iocs:write")),
    db: Session = Depends(get_db),
) -> IocOut:
    row = ioc_service.update_ioc(db, ioc_id, payload, ctx.actor)
    return IocOut.model_validate(row, from_attributes=True)


@router.delete("/iocs/{ioc_id}", status_code=204)
def delete_ioc(
    ioc_id: int,
    ctx: AuthContext = Depends(require_permission("iocs:write")),
    db: Session = Depends(get_db),
) -> Response:
    ioc_service.delete_ioc(db, ioc_id, ctx.actor)
    return Response(status_code=204)


# --- Health (6.11) ---------------------------------------------------------------------------
@router.get("/health", response_model=HealthOut)
@router.get("/health/live", response_model=HealthOut)
def health_liveness() -> HealthOut:
    return HealthOut(status="ok", version=__version__, time=utcnow())


@router.get("/health/services", response_model=list[ServiceHealth])
def health_services(
    _ctx: AuthContext = Depends(require_permission("health:read")),
    db: Session = Depends(get_db),
) -> list[ServiceHealth]:
    return health_service.check_services(db)


@router.get("/health/jmeter", response_model=JMeterSummaryOut)
def health_jmeter_summary(
    _ctx: AuthContext = Depends(require_permission("health:read")),
) -> JMeterSummaryOut:
    """Return latest parsed Apache JMeter performance test summary if generated."""
    repo_root = Path(__file__).resolve().parents[4]
    summary_path = repo_root / "performance" / "jmeter" / "results" / "summary.json"
    if not summary_path.is_file():
        return JMeterSummaryOut(available=False)
    try:
        data = json.loads(summary_path.read_text(encoding="utf-8"))
        return JMeterSummaryOut(available=True, **data)
    except Exception:
        return JMeterSummaryOut(available=False)


# --- n8n integration (6.12) ------------------------------------------------------------------
@router.post(
    "/integrations/n8n/correlate",
    response_model=N8nCorrelateResponse,
    dependencies=[Depends(require_service_key)],
)
def n8n_correlate(
    payload: N8nCorrelateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> N8nCorrelateResponse:
    actor = Actor(username="n8n", ip_address=client_ip(request), user_agent=client_user_agent(request))
    run, outcomes = correlation_engine.run_correlation_detailed(
        db,
        trigger="n8n",
        n8n_groups=payload.groups,
        window_bounds=(payload.window_start, payload.window_end),
        actor=actor,
    )
    return N8nCorrelateResponse(
        run_id=run.id,
        correlations=[
            N8nCorrelationResult(
                correlation_id=o.correlation.id,
                created=o.created,
                severity=o.correlation.severity,
                risk_score=o.correlation.risk_score,
                alert_id=o.alert.id if o.alert else None,
                narrative=o.narrative,
                notify_slack=o.notify_slack,
                slack_text=o.slack_text,
            )
            for o in outcomes
        ],
    )


@router.post(
    "/integrations/n8n/audit",
    response_model=OkResponse,
    dependencies=[Depends(require_service_key)],
)
def n8n_audit(
    payload: N8nAuditRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> OkResponse:
    actor = Actor(username="n8n", ip_address=client_ip(request), user_agent=client_user_agent(request))
    audit.record(
        db,
        module="automation",
        action=payload.action,
        actor=actor,
        entity_type="workflow",
        entity_id="sentinelx-correlation",
        details=payload.details,
    )
    return OkResponse(ok=True)


@router.get(
    "/integrations/n8n/heartbeat",
    response_model=OkResponse,
    dependencies=[Depends(require_service_key)],
)
def n8n_heartbeat() -> OkResponse:
    return OkResponse(ok=True)
