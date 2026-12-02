"""Telemetry source management endpoints (contract 6.3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, require_permission
from app.core.enums import ConnectionStatus
from app.core.security import utcnow
from app.schemas.common import Page
from app.schemas.events import SourceCreate, SourceOut, SourceTestResult, SourceUpdate, SourceWithKey
from app.services import ingestion_service, source_service

router = APIRouter(prefix="/sources", tags=["Fuentes"])


@router.get("", response_model=Page[SourceOut])
def list_sources(
    source_type: str | None = None,
    operational_status: str | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permission("sources:read")),
    db: Session = Depends(get_db),
) -> Page[SourceOut]:
    rows, total = source_service.list_sources(
        db, source_type=source_type, operational_status=operational_status, search=search,
        page=page, page_size=page_size,
    )
    return Page.build(source_service.sources_out(db, rows), total, page, page_size)


@router.post("", response_model=SourceWithKey, status_code=201)
def create_source(
    payload: SourceCreate,
    ctx: AuthContext = Depends(require_permission("sources:write")),
    db: Session = Depends(get_db),
) -> SourceWithKey:
    return source_service.create_source(db, payload, ctx.actor)


@router.get("/{source_id}", response_model=SourceOut)
def get_source(
    source_id: int,
    _ctx: AuthContext = Depends(require_permission("sources:read")),
    db: Session = Depends(get_db),
) -> SourceOut:
    return source_service.source_out(db, ingestion_service.get_source(db, source_id))


@router.put("/{source_id}", response_model=SourceOut)
def update_source(
    source_id: int,
    payload: SourceUpdate,
    ctx: AuthContext = Depends(require_permission("sources:write")),
    db: Session = Depends(get_db),
) -> SourceOut:
    updated = source_service.update_source(db, source_id, payload, ctx.actor)
    return source_service.source_out(db, updated)


@router.delete("/{source_id}", status_code=204)
def delete_source(
    source_id: int,
    ctx: AuthContext = Depends(require_permission("sources:write")),
    db: Session = Depends(get_db),
) -> Response:
    source_service.delete_source(db, source_id, ctx.actor)
    return Response(status_code=204)


@router.post("/{source_id}/rotate-key", response_model=SourceWithKey)
def rotate_source_key(
    source_id: int,
    ctx: AuthContext = Depends(require_permission("sources:write")),
    db: Session = Depends(get_db),
) -> SourceWithKey:
    return source_service.rotate_key(db, source_id, ctx.actor)


@router.post("/{source_id}/test", response_model=SourceTestResult)
def test_source_connection(
    source_id: int,
    ctx: AuthContext = Depends(require_permission("sources:write")),
    db: Session = Depends(get_db),
) -> SourceTestResult:
    status, message = source_service.test_source(db, source_id, ctx.actor)
    return SourceTestResult(status=ConnectionStatus(status), message=message, checked_at=utcnow())
