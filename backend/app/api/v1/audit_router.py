"""Immutable audit log, hash-chain verification and module navigation endpoints (contract 6.8)."""

from __future__ import annotations

import csv
from datetime import datetime
import io
import json

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, get_auth, require_permission
from app.schemas.common import Page
from app.schemas.platform import (
    AuditFilters,
    AuditLogOut,
    AuditVerifyResult,
    ClientAuditEventIn,
    ClientAuditEventOut,
    ModuleEnterRequest,
    ModuleEnterResult,
    ModuleExitResult,
    ModuleSessionOut,
)
from app.services import audit, module_session_service

router = APIRouter(prefix="/audit", tags=["Bitácora y Auditoría"])


# Static paths /audit/logs/filters and /audit/logs/export.csv MUST precede any path-param routes
@router.get("/logs/filters", response_model=AuditFilters)
def get_audit_filters(
    _ctx: AuthContext = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> AuditFilters:
    return module_session_service.get_audit_filters(db)


@router.get("/logs/export.csv")
def export_audit_logs_csv(
    user_id: int | None = None,
    username: str | None = None,
    module: str | None = None,
    action: str | None = None,
    result: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = Query(1000, ge=1, le=5000),
    _ctx: AuthContext = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    rows = module_session_service.export_audit_logs(
        db,
        user_id=user_id,
        username=username,
        module=module,
        action=action,
        result=result,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "created_at",
            "username",
            "module",
            "action",
            "result",
            "entity_type",
            "entity_id",
            "ip_address",
            "user_agent",
            "details",
            "hash",
        ]
    )
    for row in rows:
        writer.writerow(
            [
                row.id,
                row.created_at.isoformat() if row.created_at else "",
                row.username or "",
                row.module,
                row.action,
                row.result,
                row.entity_type or "",
                row.entity_id or "",
                row.ip_address or "",
                row.user_agent or "",
                json.dumps(row.details, ensure_ascii=False, default=str) if row.details is not None else "",
                row.hash,
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="sentinelx_audit_logs.csv"'},
    )


@router.post("/client-events", response_model=ClientAuditEventOut, status_code=201)
def record_client_audit_event(
    payload: ClientAuditEventIn,
    ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> ClientAuditEventOut:
    """Record authenticated UI/chatbot preference events in the immutable audit hash chain."""
    log = audit.record(
        db,
        module=payload.module,
        action=payload.action,
        actor=ctx.actor,
        entity_type="client_ui",
        details=payload.details,
    )
    db.commit()
    return ClientAuditEventOut(recorded=True, id=log.id)


@router.get("/logs", response_model=Page[AuditLogOut])
def list_audit_logs(
    user_id: int | None = None,
    username: str | None = None,
    module: str | None = None,
    action: str | None = None,
    result: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> Page[AuditLogOut]:
    rows, total = module_session_service.list_audit_logs(
        db,
        user_id=user_id,
        username=username,
        module=module,
        action=action,
        result=result,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    items = [AuditLogOut.model_validate(r, from_attributes=True) for r in rows]
    return Page.build(items, total, page, page_size)


@router.get("/verify", response_model=AuditVerifyResult)
def verify_audit_chain(
    _ctx: AuthContext = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> AuditVerifyResult:
    valid, checked, first_invalid = audit.verify_chain(db)
    return AuditVerifyResult(valid=valid, checked=checked, first_invalid_id=first_invalid)


@router.post("/module-sessions/enter", response_model=ModuleEnterResult, status_code=201)
def enter_module_session(
    payload: ModuleEnterRequest,
    ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> ModuleEnterResult:
    ms = module_session_service.enter_module(db, payload.module, ctx.actor)
    return ModuleEnterResult(id=ms.id, entered_at=ms.entered_at)


@router.post("/module-sessions/{session_id}/exit", response_model=ModuleExitResult)
def exit_module_session(
    session_id: int,
    ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> ModuleExitResult:
    ms = module_session_service.exit_module(db, session_id, ctx.actor)
    return ModuleExitResult(
        id=ms.id,
        exited_at=ms.exited_at or ms.entered_at,
        duration_seconds=ms.duration_seconds or 0,
    )


@router.get("/module-sessions", response_model=Page[ModuleSessionOut])
def list_module_sessions(
    user_id: int | None = None,
    module: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> Page[ModuleSessionOut]:
    items, total = module_session_service.list_module_sessions(
        db,
        user_id=user_id,
        module=module,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return Page.build(items, total, page, page_size)
