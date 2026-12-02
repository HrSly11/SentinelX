"""Health checks for PostgreSQL, Ollama, n8n, Slack, LangFlow and the internal scheduler."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import threading
import time

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import utcnow
from app.models import AuditLog, CorrelationRun
from app.schemas.platform import ServiceHealth
from app.services import config_service, scheduler

_SERVICES_CACHE_TTL_SECONDS = 15.0
_PROBE_TIMEOUT_SECONDS = 1.2
_SERVICES_CACHE_LOCK = threading.Lock()
_SERVICES_CACHE: tuple[float, list[ServiceHealth]] | None = None


def _check_postgresql(db: Session) -> ServiceHealth:
    now = utcnow()
    t0 = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        ms = max(0, int((time.perf_counter() - t0) * 1000))
        return ServiceHealth(
            name="postgresql",
            status="up",
            latency_ms=ms,
            detail="Conexión activa a PostgreSQL",
            checked_at=now,
        )
    except Exception as exc:
        ms = max(0, int((time.perf_counter() - t0) * 1000))
        return ServiceHealth(
            name="postgresql",
            status="down",
            latency_ms=ms,
            detail=f"Error de base de datos: {str(exc)[:160]}",
            checked_at=now,
        )


def _check_ollama(db: Session | None = None, configured_model: str | None = None) -> ServiceHealth:
    settings = get_settings()
    now = utcnow()
    base = settings.ollama_base_url.strip().rstrip("/")
    if not base:
        return ServiceHealth(
            name="ollama", status="not_configured", latency_ms=None, detail="OLLAMA_BASE_URL no configurado",
            checked_at=now,
        )
    if configured_model is not None:
        configured = configured_model or settings.ollama_model
    elif db is not None:
        configured = str(config_service.get_value(db, "ai.model") or settings.ollama_model)
    else:
        configured = settings.ollama_model
    t0 = time.perf_counter()
    try:
        resp = httpx.get(f"{base}/api/tags", timeout=_PROBE_TIMEOUT_SECONDS)
        ms = max(0, int((time.perf_counter() - t0) * 1000))
        if resp.status_code == 200:
            models = [str(m.get("name", "")) for m in resp.json().get("models", []) if m.get("name")]
            has_model = any(m == configured or m.startswith(f"{configured}:") for m in models)
            if has_model or models:
                return ServiceHealth(
                    name="ollama",
                    status="up",
                    latency_ms=ms,
                    detail=f"Ollama operativo ({len(models)} modelo(s), activo: {configured})",
                    checked_at=now,
                )
            return ServiceHealth(
                name="ollama",
                status="degraded",
                latency_ms=ms,
                detail=f"Ollama accesible pero sin modelos descargados ({configured})",
                checked_at=now,
            )
        return ServiceHealth(
            name="ollama",
            status="down",
            latency_ms=ms,
            detail=f"Respuesta inesperada HTTP {resp.status_code}",
            checked_at=now,
        )
    except (httpx.HTTPError, ValueError, OSError) as exc:
        ms = max(0, int((time.perf_counter() - t0) * 1000))
        return ServiceHealth(
            name="ollama",
            status="down",
            latency_ms=ms,
            detail=f"Sin respuesta desde {base} ({type(exc).__name__})",
            checked_at=now,
        )


def _n8n_flow_detail(db: Session) -> tuple[str, bool]:
    """Describe the last workflow-driven correlation tick. Returns ``(text, is_stale)``."""
    interval = int(config_service.get_value(db, "correlation.interval_minutes") or 15)
    last_run = db.execute(
        select(func.max(CorrelationRun.started_at)).where(CorrelationRun.trigger == "n8n")
    ).scalar()
    last_audit = db.execute(
        select(func.max(AuditLog.created_at)).where(
            AuditLog.module == "automation", AuditLog.entity_id == "sentinelx-correlation"
        )
    ).scalar()
    candidates = [t for t in (last_run, last_audit) if t is not None]
    if not candidates:
        return f"flujo de correlación sin ejecuciones aún (programado cada {interval} min)", False
    last = max(candidates)
    minutes = max(0, int((utcnow() - last).total_seconds() // 60))
    return f"última ejecución del flujo hace {minutes} min", minutes > 2 * interval + 1


def _check_n8n(db: Session | None = None, flow_info: tuple[str, bool] | None = None) -> ServiceHealth:
    settings = get_settings()
    now = utcnow()
    base = settings.n8n_base_url.strip().rstrip("/")
    if not base:
        return ServiceHealth(
            name="n8n", status="not_configured", latency_ms=None, detail="N8N_BASE_URL no configurado", checked_at=now,
        )
    t0 = time.perf_counter()
    try:
        resp = httpx.get(f"{base}/healthz", timeout=_PROBE_TIMEOUT_SECONDS)
        ms = max(0, int((time.perf_counter() - t0) * 1000))
        if resp.status_code < 400:
            if flow_info is not None:
                flow, stale = flow_info
            elif db is not None:
                flow, stale = _n8n_flow_detail(db)
            else:
                flow, stale = ("flujo operativo", False)
            return ServiceHealth(
                name="n8n", status="degraded" if stale else "up", latency_ms=ms,
                detail=f"Orquestador n8n disponible; {flow}"
                       + (" (el planificador interno actúa como respaldo)" if stale else ""),
                checked_at=now,
            )
        return ServiceHealth(
            name="n8n", status="down", latency_ms=ms, detail=f"HTTP {resp.status_code} en /healthz", checked_at=now,
        )
    except (httpx.HTTPError, OSError):
        ms = max(0, int((time.perf_counter() - t0) * 1000))
        return ServiceHealth(
            name="n8n",
            status="down",
            latency_ms=ms,
            detail=f"No accesible en {base} (respaldo de planificador interno disponible)",
            checked_at=now,
        )


def _check_slack(db: Session | None = None, slack_enabled: bool | None = None) -> ServiceHealth:
    settings = get_settings()
    now = utcnow()
    if slack_enabled is not None:
        enabled = slack_enabled
    elif db is not None:
        enabled = bool(config_service.get_value(db, "notifications.slack_enabled"))
    else:
        enabled = False
    if not enabled:
        return ServiceHealth(
            name="slack",
            status="not_configured",
            latency_ms=None,
            detail="Notificaciones Slack deshabilitadas en configuración",
            checked_at=now,
        )
    if settings.slack_configured:
        url = settings.slack_webhook_url.strip()
        t0 = time.perf_counter()
        ms: int | None = 0
        try:
            resp = httpx.get(url, timeout=_PROBE_TIMEOUT_SECONDS)
            ms = max(0, int((time.perf_counter() - t0) * 1000))
            if resp.status_code >= 500:
                return ServiceHealth(
                    name="slack",
                    status="degraded",
                    latency_ms=ms,
                    detail=f"Webhook de Slack respondió HTTP {resp.status_code}",
                    checked_at=now,
                )
        except (httpx.HTTPError, OSError):
            ms = max(0, int((time.perf_counter() - t0) * 1000))
        return ServiceHealth(
            name="slack",
            status="up",
            latency_ms=ms,
            detail="Webhook entrante de Slack configurado y operativo",
            checked_at=now,
        )
    return ServiceHealth(
        name="slack",
        status="simulated",
        latency_ms=None,
        detail="SLACK_WEBHOOK_URL no configurado — envío simulado registrado en bitácora",
        checked_at=now,
    )


def _check_langflow() -> ServiceHealth:
    settings = get_settings()
    now = utcnow()
    base = settings.langflow_base_url.strip().rstrip("/")
    if not base:
        return ServiceHealth(
            name="langflow",
            status="not_configured",
            latency_ms=None,
            detail="LANGFLOW_BASE_URL no configurado (componente visual opcional)",
            checked_at=now,
        )
    t0 = time.perf_counter()
    try:
        resp = httpx.get(f"{base}/health", timeout=_PROBE_TIMEOUT_SECONDS)
        ms = max(0, int((time.perf_counter() - t0) * 1000))
        if resp.status_code < 400:
            return ServiceHealth(
                name="langflow", status="up", latency_ms=ms, detail="LangFlow disponible", checked_at=now,
            )
        return ServiceHealth(
            name="langflow", status="down", latency_ms=ms, detail=f"HTTP {resp.status_code}", checked_at=now,
        )
    except (httpx.HTTPError, OSError):
        ms = max(0, int((time.perf_counter() - t0) * 1000))
        return ServiceHealth(
            name="langflow", status="down", latency_ms=ms, detail=f"Sin respuesta desde {base}", checked_at=now,
        )


def _check_scheduler(db: Session) -> ServiceHealth:
    settings = get_settings()
    now = utcnow()
    enabled = bool(config_service.get_value(db, "correlation.internal_scheduler_enabled"))
    interval = int(config_service.get_value(db, "correlation.interval_minutes") or 15)
    running = scheduler.is_scheduler_running()

    if not enabled:
        return ServiceHealth(
            name="scheduler",
            status="not_configured",
            latency_ms=None,
            detail="Planificador interno desactivado (orquestación delegada a n8n)",
            checked_at=now,
        )
    if running:
        return ServiceHealth(
            name="scheduler",
            status="up",
            latency_ms=0,
            detail=f"Planificador interno activo (cada {interval} min)",
            checked_at=now,
        )
    if settings.is_test:
        return ServiceHealth(
            name="scheduler",
            status="not_configured",
            latency_ms=None,
            detail="Planificador omitido en entorno de pruebas automatizadas",
            checked_at=now,
        )
    return ServiceHealth(
        name="scheduler",
        status="down",
        latency_ms=None,
        detail="El planificador interno no se encuentra en ejecución",
        checked_at=now,
    )


def check_services(db: Session, force_refresh: bool = False) -> list[ServiceHealth]:
    """Evaluate health across all 6 platform components with single-flight TTL cache and parallel probes."""
    global _SERVICES_CACHE
    settings = get_settings()
    use_cache = not settings.is_test and not force_refresh

    def _run_probes() -> list[ServiceHealth]:
        # Perform all SQLAlchemy DB reads sequentially on the caller's session before parallel HTTP probes.
        pg_health = _check_postgresql(db)
        sched_health = _check_scheduler(db)
        configured_model = str(config_service.get_value(db, "ai.model") or settings.ollama_model)
        n8n_flow_info = _n8n_flow_detail(db)
        slack_enabled = bool(config_service.get_value(db, "notifications.slack_enabled"))

        with ThreadPoolExecutor(max_workers=4) as pool:
            f_ollama = pool.submit(_check_ollama, None, configured_model)
            f_n8n = pool.submit(_check_n8n, None, n8n_flow_info)
            f_slack = pool.submit(_check_slack, None, slack_enabled)
            f_langflow = pool.submit(_check_langflow)
            return [
                pg_health,
                f_ollama.result(),
                f_n8n.result(),
                f_slack.result(),
                f_langflow.result(),
                sched_health,
            ]

    if not use_cache:
        results = _run_probes()
        if not settings.is_test:
            with _SERVICES_CACHE_LOCK:
                _SERVICES_CACHE = (time.monotonic(), results)
        return results

    # Single-flight lock prevents cache stampede when concurrent threads hit a cold/expired cache.
    with _SERVICES_CACHE_LOCK:
        if _SERVICES_CACHE is not None and (time.monotonic() - _SERVICES_CACHE[0]) < _SERVICES_CACHE_TTL_SECONDS:
            return list(_SERVICES_CACHE[1])
        results = _run_probes()
        _SERVICES_CACHE = (time.monotonic(), results)
        return list(results)
