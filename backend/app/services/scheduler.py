"""Internal fallback APScheduler job for periodic multi-source correlation."""

from __future__ import annotations

import logging
import threading
from datetime import timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import utcnow
from app.models import AuditLog, CorrelationRun
from app.services import config_service
from app.services.audit import SYSTEM_ACTOR
from app.services.correlation import engine as correlation_engine

logger = logging.getLogger("sentinelx.scheduler")

JOB_ID = "sentinelx_periodic_correlation"
_lock = threading.Lock()
_scheduler: BackgroundScheduler | None = None
_current_interval: int = 15


def _n8n_is_orchestrating(db: Session) -> bool:
    """True when n8n completed a correlation or workflow tick recently (primary orchestrator).

    The internal scheduler is a failover: it only runs when n8n has been silent for more than
    two intervals, so both orchestrators never duplicate work while n8n is healthy.
    """
    window = timedelta(minutes=max(2 * _current_interval, 2))
    last_run = db.execute(
        select(func.max(CorrelationRun.started_at)).where(
            CorrelationRun.trigger == "n8n", CorrelationRun.status == "success"
        )
    ).scalar()
    last_audit = db.execute(
        select(func.max(AuditLog.created_at)).where(
            AuditLog.module == "automation", AuditLog.entity_id == "sentinelx-correlation"
        )
    ).scalar()
    candidates = [t for t in (last_run, last_audit) if t is not None]
    if not candidates:
        return False
    return utcnow() - max(candidates) <= window


def _run_scheduled_correlation() -> None:
    """Background tick executing correlation when internal scheduling is enabled."""
    db = SessionLocal()
    try:
        enabled = bool(config_service.get_value(db, "correlation.internal_scheduler_enabled"))
        if not enabled:
            return
        if _n8n_is_orchestrating(db):
            logger.info("scheduled_correlation_skipped_n8n_active")
            return
        run = correlation_engine.run_correlation(db, trigger="scheduler", actor=SYSTEM_ACTOR)
        db.commit()
        logger.info(
            "scheduled_correlation_completed",
            extra={
                "run_id": run.id,
                "events_scanned": run.events_scanned,
                "correlations_created": run.correlations_created,
                "alerts_created": run.alerts_created,
            },
        )
    except Exception:
        db.rollback()
        logger.exception("scheduled_correlation_failed")
    finally:
        db.close()


def start_scheduler() -> None:
    """Start the background correlation scheduler unless running in test mode."""
    global _scheduler, _current_interval
    if get_settings().is_test:
        return
    with _lock:
        if _scheduler is not None and _scheduler.running:
            return
        interval = 15
        db = SessionLocal()
        try:
            interval = max(1, int(config_service.get_value(db, "correlation.interval_minutes") or 15))
        except Exception:
            logger.warning("scheduler_default_interval_fallback")
        finally:
            db.close()

        _current_interval = interval
        sched = BackgroundScheduler(timezone="UTC")
        sched.add_job(
            _run_scheduled_correlation,
            trigger=IntervalTrigger(minutes=interval),
            id=JOB_ID,
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        sched.start()
        _scheduler = sched
        logger.info("scheduler_started", extra={"interval_minutes": interval})


def reschedule_interval(interval_minutes: int) -> None:
    """Update the job interval dynamically when ``correlation.interval_minutes`` changes."""
    global _current_interval
    with _lock:
        _current_interval = max(1, int(interval_minutes))
        if _scheduler is not None and _scheduler.running and _scheduler.get_job(JOB_ID):
            _scheduler.reschedule_job(JOB_ID, trigger=IntervalTrigger(minutes=_current_interval))


def stop_scheduler() -> None:
    """Gracefully shut down the background scheduler."""
    global _scheduler
    with _lock:
        if _scheduler is not None:
            if _scheduler.running:
                _scheduler.shutdown(wait=False)
            _scheduler = None
            logger.info("scheduler_stopped")


def is_scheduler_running() -> bool:
    """Return True if the APScheduler instance is currently active."""
    return bool(_scheduler is not None and _scheduler.running)
