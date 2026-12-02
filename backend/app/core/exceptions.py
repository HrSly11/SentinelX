"""Domain exceptions and FastAPI handlers producing the contract error envelope."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("sentinelx.errors")


class AppError(Exception):
    """Base application error mapped to ``{error: {code, message, details}}``."""

    status_code = 400
    code = "validation_error"
    default_message = "Solicitud inválida"

    def __init__(self, message: str | None = None, details: Any = None,
                 headers: dict[str, str] | None = None) -> None:
        super().__init__(message or self.default_message)
        self.message = message or self.default_message
        self.details = details
        self.headers = headers


class ValidationAppError(AppError):
    status_code = 422
    code = "validation_error"
    default_message = "Los datos enviados no son válidos"


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"
    default_message = "No autenticado"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"
    default_message = "No tiene permisos para realizar esta acción"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    default_message = "Recurso no encontrado"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"
    default_message = "Conflicto con el estado actual del recurso"


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"
    default_message = "Demasiadas solicitudes. Intente nuevamente más tarde."


class IntegrationError(AppError):
    status_code = 502
    code = "integration_error"
    default_message = "Error al comunicarse con un servicio externo"


_STATUS_CODES = {
    400: "validation_error", 401: "unauthorized", 403: "forbidden", 404: "not_found",
    405: "not_found", 409: "conflict", 422: "validation_error", 429: "rate_limited",
    502: "integration_error",
}
_STATUS_MESSAGES = {
    401: "No autenticado", 403: "No tiene permisos para realizar esta acción",
    404: "Recurso no encontrado", 405: "Método no permitido",
}


def error_body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    """Build the contract error envelope."""
    return {"error": {"code": code, "message": message, "details": details}}


def _format_validation(exc: RequestValidationError) -> list[dict[str, Any]]:
    """Translate Pydantic errors into ``[{field, message, type}]``."""
    items: list[dict[str, Any]] = []
    for err in exc.errors():
        loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path")]
        items.append({
            "field": ".".join(loc) or None,
            "message": err.get("msg", "Valor inválido"),
            "type": err.get("type", "value_error"),
        })
    return items


def register_exception_handlers(app: FastAPI) -> None:
    """Attach the centralized exception handlers."""

    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(error_body(exc.code, exc.message, exc.details),
                            status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            error_body("validation_error", "Los datos enviados no son válidos", _format_validation(exc)),
            status_code=422,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _STATUS_CODES.get(exc.status_code, "internal_error" if exc.status_code >= 500 else "validation_error")
        message = _STATUS_MESSAGES.get(exc.status_code) or (exc.detail if isinstance(exc.detail, str) else "Error")
        return JSONResponse(error_body(code, message), status_code=exc.status_code,
                            headers=getattr(exc, "headers", None))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_error", extra={"path": request.url.path, "method": request.method})
        return JSONResponse(error_body("internal_error", "Error interno del servidor"), status_code=500)
