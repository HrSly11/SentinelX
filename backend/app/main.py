"""FastAPI application factory, security middlewares, CORS, lifespan and OpenAPI setup."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse

from app import __version__
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.services import scheduler


@asynccontextmanager
async def _lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    if not settings.is_test:
        scheduler.start_scheduler()
    try:
        yield
    finally:
        scheduler.stop_scheduler()


def create_app() -> FastAPI:
    """Create and configure the SentinelX FastAPI application."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="SentinelX API",
        description="Plataforma SOC de correlación multi-fuente de eventos con asistencia de IA (LangChain + Ollama).",
        version=__version__,
        docs_url="/docs",
        openapi_url="/openapi.json",
        lifespan=_lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Service-Key", "X-Ingest-Key"],
        expose_headers=["Content-Disposition", "Retry-After"],
    )

    @app.middleware("http")
    async def _security_headers(request: Request, call_next) -> Response:
        response: Response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        if request.url.path.startswith("/jmeter-report"):
            response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        else:
            response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    register_exception_handlers(app)
    app.include_router(api_router, prefix="/api/v1")

    backend_dir = Path(__file__).resolve().parents[1]
    repo_root = backend_dir.parent if backend_dir.parent != backend_dir else backend_dir
    jmeter_report_dir = (repo_root / "performance" / "jmeter" / "report").resolve()

    @app.get("/jmeter-report", include_in_schema=False)
    def jmeter_report_root() -> RedirectResponse:
        return RedirectResponse(url="/jmeter-report/index.html")

    @app.get("/jmeter-report/{asset_path:path}", include_in_schema=False)
    def jmeter_report_asset(asset_path: str) -> FileResponse:
        rel = asset_path.strip("/") or "index.html"
        target = (jmeter_report_dir / rel).resolve()
        if not target.is_relative_to(jmeter_report_dir) or not target.is_file():
            raise HTTPException(status_code=404, detail="Reporte JMeter no encontrado")
        return FileResponse(target)

    return app


app = create_app()
