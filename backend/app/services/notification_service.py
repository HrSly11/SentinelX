"""In-app and Slack notification dispatch and user inbox queries."""

from __future__ import annotations

import logging
from typing import Any

import httpx
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.enums import severity_at_least
from app.core.exceptions import NotFoundError
from app.core.security import utcnow
from app.models import Alert, EventCorrelation, Notification, User
from app.repositories.base import paginate
from app.schemas.platform import SlackTestResult
from app.services import audit, config_service
from app.services.audit import SYSTEM_ACTOR, Actor

logger = logging.getLogger("sentinelx.notifications")

SEVERITY_ES = {
    "info": "Informativa",
    "low": "Baja",
    "medium": "Media",
    "high": "Alta",
    "critical": "Crítica",
}


def format_slack_alert_text(alert: Alert, corr: EventCorrelation | None = None) -> str:
    """Build a concise Spanish summary suitable for a Slack Incoming Webhook."""
    sev_label = SEVERITY_ES.get(alert.severity, alert.severity)
    lines = [
        f"*SentinelX SOC — Nueva alerta ({sev_label}, riesgo {alert.risk_score}/100)*",
        f"*{alert.title}*",
    ]
    if corr is not None:
        sources = ", ".join(corr.source_types or [])
        lines.append(f"Entidad: `{corr.group_key_type}={corr.group_key_value}` | Fuentes: {sources}")
    if alert.description:
        lines.append(alert.description[:500])
    return "\n".join(lines)


def build_slack_audit_kwargs(notif: Notification, actor: Actor = SYSTEM_ACTOR) -> dict[str, Any]:
    """Build keyword arguments for ``audit.record`` corresponding to a Slack ``Notification``."""
    return {
        "module": "notifications",
        "action": "notification_sent",
        "actor": actor,
        "result": "failure" if notif.status == "failed" else "success",
        "entity_type": "notification",
        "entity_id": notif.id,
        "details": {
            "channel": "slack",
            "status": notif.status,
            "related_type": notif.related_type,
            "related_id": notif.related_id,
        },
    }


def send_slack_notification(
    db: Session,
    *,
    title: str,
    message: str,
    severity: str = "info",
    related_type: str | None = None,
    related_id: int | None = None,
    actor: Actor = SYSTEM_ACTOR,
    record_audit: bool = True,
) -> Notification:
    """Send a Slack webhook message, or store a simulated notification when unconfigured."""
    settings = get_settings()
    now = utcnow()
    status: str
    error: str | None = None
    sent_at = None

    if not settings.slack_configured:
        status = "simulated"
        error = "SLACK_WEBHOOK_URL no configurado — envío simulado"
        sent_at = now
    else:
        try:
            resp = httpx.post(settings.slack_webhook_url, json={"text": message}, timeout=5.0)
            if 200 <= resp.status_code < 300:
                status = "sent"
                sent_at = now
            else:
                status = "failed"
                error = f"Respuesta HTTP {resp.status_code} del webhook de Slack"
        except httpx.HTTPError as exc:
            status = "failed"
            error = f"Error de red al contactar Slack: {str(exc)[:250]}"
            logger.warning("slack_webhook_failed", extra={"error": error})

    notif = Notification(
        user_id=None,
        channel="slack",
        title=title[:255],
        message=message,
        severity=severity,
        related_type=related_type,
        related_id=related_id,
        status=status,
        is_read=True,
        error=error,
        sent_at=sent_at,
    )
    db.add(notif)
    db.flush()

    if record_audit:
        audit.record(db, **build_slack_audit_kwargs(notif, actor=actor))
    return notif


def notify_new_alert(
    db: Session,
    alert: Alert,
    corr: EventCorrelation | None = None,
    *,
    actor: Actor = SYSTEM_ACTOR,
    skip_live_slack: bool = False,
    record_audit: bool = True,
    deferred_audits: list[dict[str, Any]] | None = None,
) -> tuple[bool, str]:
    """Create per-user in-app notifications and dispatch Slack if configured thresholds match.

    When ``record_audit=False``, skips acquiring the audit advisory lock during external HTTP calls
    and appends generated audit payloads to ``deferred_audits`` when provided.

    Returns ``(should_notify_slack, slack_text)``.
    """
    now = utcnow()
    active_users = list(db.execute(select(User).where(User.is_active.is_(True))).scalars())
    recipients = [u for u in active_users if "alerts:read" in u.permission_codes]

    for user in recipients:
        db.add(
            Notification(
                user_id=user.id,
                channel="in_app",
                title=alert.title[:255],
                message=(alert.description or alert.title)[:2000],
                severity=alert.severity,
                related_type="alert",
                related_id=alert.id,
                status="sent",
                is_read=False,
                sent_at=now,
            )
        )
    db.flush()

    audit_entries: list[dict[str, Any]] = []
    if recipients:
        in_app_entry: dict[str, Any] = {
            "module": "notifications",
            "action": "notification_sent",
            "actor": actor,
            "entity_type": "alert",
            "entity_id": alert.id,
            "details": {"channel": "in_app", "recipients": len(recipients)},
        }
        if record_audit:
            audit.record(db, **in_app_entry)
        else:
            audit_entries.append(in_app_entry)

    slack_enabled = bool(config_service.get_value(db, "notifications.slack_enabled"))
    slack_min = str(config_service.get_value(db, "notifications.slack_min_severity") or "high")
    should_slack = slack_enabled and severity_at_least(alert.severity, slack_min)
    slack_text = format_slack_alert_text(alert, corr)

    if should_slack and not (skip_live_slack and get_settings().slack_configured):
        slack_notif = send_slack_notification(
            db,
            title=alert.title,
            message=slack_text,
            severity=alert.severity,
            related_type="alert",
            related_id=alert.id,
            actor=actor,
            record_audit=record_audit,
        )
        if not record_audit:
            audit_entries.append(build_slack_audit_kwargs(slack_notif, actor=actor))

    if not record_audit and deferred_audits is not None:
        deferred_audits.extend(audit_entries)

    return should_slack, slack_text


def list_for_user(
    db: Session, user_id: int, unread_only: bool, page: int, page_size: int
) -> tuple[list[Notification], int]:
    """In-app notifications addressed to ``user_id`` or broadcast (``user_id IS NULL``)."""
    conds = [
        Notification.channel == "in_app",
        or_(Notification.user_id == user_id, Notification.user_id.is_(None)),
    ]
    if unread_only:
        conds.append(Notification.is_read.is_(False))
    stmt = select(Notification).where(and_(*conds)).order_by(Notification.created_at.desc(), Notification.id.desc())
    return paginate(db, stmt, page, page_size)


def unread_count(db: Session, user_id: int) -> int:
    """Unread in-app notification count for ``user_id``."""
    count = db.execute(
        select(func.count(Notification.id)).where(
            Notification.channel == "in_app",
            or_(Notification.user_id == user_id, Notification.user_id.is_(None)),
            Notification.is_read.is_(False),
        )
    ).scalar_one()
    return int(count)


def mark_read(db: Session, notification_id: int, user_id: int) -> None:
    """Mark one in-app notification as read."""
    notif = db.get(Notification, notification_id)
    if notif is None or notif.channel != "in_app" or (notif.user_id is not None and notif.user_id != user_id):
        raise NotFoundError("Notificación no encontrada")
    notif.is_read = True
    db.flush()


def mark_all_read(db: Session, user_id: int) -> None:
    """Mark all in-app notifications for ``user_id`` as read."""
    db.execute(
        update(Notification)
        .where(
            Notification.channel == "in_app",
            or_(Notification.user_id == user_id, Notification.user_id.is_(None)),
            Notification.is_read.is_(False),
        )
        .values(is_read=True)
    )
    db.flush()


def list_all(
    db: Session, channel: str | None, status: str | None, page: int, page_size: int
) -> tuple[list[Notification], int]:
    """List all notifications across channels (for administration/audit)."""
    conds = []
    if channel:
        conds.append(Notification.channel == channel)
    if status:
        conds.append(Notification.status == status)
    stmt = select(Notification)
    if conds:
        stmt = stmt.where(and_(*conds))
    return paginate(db, stmt.order_by(Notification.created_at.desc(), Notification.id.desc()), page, page_size)


def test_slack(db: Session, actor: Actor) -> SlackTestResult:
    """Trigger a test Slack notification and return its delivery status."""
    platform_name = str(config_service.get_value(db, "platform.name") or "SentinelX")
    notif = send_slack_notification(
        db,
        title=f"Prueba de canal Slack — {platform_name}",
        message=f"Mensaje de prueba desde *{platform_name}* enviado por `{actor.username or 'sistema'}`.",
        severity="info",
        related_type="system",
        related_id=None,
        actor=actor,
    )
    if notif.status == "sent":
        detail = "Notificación de prueba enviada correctamente al canal de Slack"
    elif notif.status == "simulated":
        detail = notif.error or "SLACK_WEBHOOK_URL no configurado — envío simulado"
    else:
        detail = notif.error or "Falló el envío al webhook de Slack"
    return SlackTestResult(status=notif.status, detail=detail)
