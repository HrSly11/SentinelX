"""Correlations, correlation rules and LangChain/Ollama AI endpoints (contract 6.5 & 6.6)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Body, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, require_permission
from app.schemas.common import Page
from app.schemas.correlations import (
    AiAnalysisOut,
    AiStatusOut,
    AiTestRequest,
    AiTestResult,
    CorrelationDetail,
    CorrelationOut,
    CorrelationRuleIn,
    CorrelationRuleOut,
    CorrelationRunOut,
    CorrelationRunRequest,
    CorrelationStatusUpdate,
)
from app.services import serializers
from app.services.ai import analyzer
from app.services.correlation import engine, rule_service

router = APIRouter(tags=["Correlación e IA"])


# Static paths /correlations/run and /correlations/runs MUST precede /correlations/{correlation_id}
@router.post("/correlations/run", response_model=CorrelationRunOut)
def run_correlations_manually(
    payload: CorrelationRunRequest | None = Body(default=None),
    ctx: AuthContext = Depends(require_permission("correlations:write")),
    db: Session = Depends(get_db),
) -> CorrelationRunOut:
    win = payload.window_minutes if payload else None
    run = engine.run_correlation(db, trigger="manual", window_minutes=win, actor=ctx.actor)
    return CorrelationRunOut.model_validate(run, from_attributes=True)


@router.get("/correlations/runs", response_model=Page[CorrelationRunOut])
def list_correlation_runs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permission("correlations:read")),
    db: Session = Depends(get_db),
) -> Page[CorrelationRunOut]:
    rows, total = engine.list_runs(db, page=page, page_size=page_size)
    items = [CorrelationRunOut.model_validate(r, from_attributes=True) for r in rows]
    return Page.build(items, total, page, page_size)


@router.get("/correlations", response_model=Page[CorrelationOut])
def list_correlations(
    severity: str | None = None,
    status: str | None = None,
    rule_id: int | None = None,
    group_key_type: str | None = None,
    search: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permission("correlations:read")),
    db: Session = Depends(get_db),
) -> Page[CorrelationOut]:
    rows, total = engine.list_correlations(
        db,
        severity=severity,
        status=status,
        rule_id=rule_id,
        group_key_type=group_key_type,
        search=search,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return Page.build(serializers.correlations_out(db, rows), total, page, page_size)


@router.get("/correlations/{correlation_id}", response_model=CorrelationDetail)
def get_correlation_detail(
    correlation_id: int,
    _ctx: AuthContext = Depends(require_permission("correlations:read")),
    db: Session = Depends(get_db),
) -> CorrelationDetail:
    return engine.get_correlation_detail(db, correlation_id)


@router.patch("/correlations/{correlation_id}", response_model=CorrelationOut)
def update_correlation_status(
    correlation_id: int,
    payload: CorrelationStatusUpdate,
    ctx: AuthContext = Depends(require_permission("correlations:write")),
    db: Session = Depends(get_db),
) -> CorrelationOut:
    corr = engine.update_correlation_status(db, correlation_id, payload.status, ctx.actor)
    return serializers.correlations_out(db, [corr])[0]


@router.post("/correlations/{correlation_id}/analyze", response_model=AiAnalysisOut)
def reanalyze_correlation(
    correlation_id: int,
    ctx: AuthContext = Depends(require_permission("ai:write")),
    db: Session = Depends(get_db),
) -> AiAnalysisOut:
    corr = engine.get_correlation(db, correlation_id)
    analysis = analyzer.analyze_correlation(db, corr, actor=ctx.actor)
    out = serializers.ai_out(analysis)
    assert out is not None
    return out


# --- Correlation rules -----------------------------------------------------------------------
@router.get("/correlation-rules", response_model=list[CorrelationRuleOut])
def list_correlation_rules(
    _ctx: AuthContext = Depends(require_permission("rules:read")),
    db: Session = Depends(get_db),
) -> list[CorrelationRuleOut]:
    return [rule_service.rule_out(r) for r in rule_service.list_rules(db)]


@router.post("/correlation-rules", response_model=CorrelationRuleOut, status_code=201)
def create_correlation_rule(
    payload: CorrelationRuleIn,
    ctx: AuthContext = Depends(require_permission("rules:write")),
    db: Session = Depends(get_db),
) -> CorrelationRuleOut:
    return rule_service.rule_out(rule_service.create_rule(db, payload, ctx.actor))


@router.get("/correlation-rules/{rule_id}", response_model=CorrelationRuleOut)
def get_correlation_rule(
    rule_id: int,
    _ctx: AuthContext = Depends(require_permission("rules:read")),
    db: Session = Depends(get_db),
) -> CorrelationRuleOut:
    return rule_service.rule_out(rule_service.get_rule(db, rule_id))


@router.put("/correlation-rules/{rule_id}", response_model=CorrelationRuleOut)
def update_correlation_rule(
    rule_id: int,
    payload: CorrelationRuleIn,
    ctx: AuthContext = Depends(require_permission("rules:write")),
    db: Session = Depends(get_db),
) -> CorrelationRuleOut:
    return rule_service.rule_out(rule_service.update_rule(db, rule_id, payload, ctx.actor))


@router.delete("/correlation-rules/{rule_id}", status_code=204)
def delete_correlation_rule(
    rule_id: int,
    ctx: AuthContext = Depends(require_permission("rules:write")),
    db: Session = Depends(get_db),
) -> Response:
    rule_service.delete_rule(db, rule_id, ctx.actor)
    return Response(status_code=204)


@router.patch("/correlation-rules/{rule_id}/toggle", response_model=CorrelationRuleOut)
def toggle_correlation_rule(
    rule_id: int,
    ctx: AuthContext = Depends(require_permission("rules:write")),
    db: Session = Depends(get_db),
) -> CorrelationRuleOut:
    return rule_service.rule_out(rule_service.toggle_rule(db, rule_id, ctx.actor))


# --- AI status & analyses --------------------------------------------------------------------
@router.get("/ai/status", response_model=AiStatusOut)
def get_ai_status(
    _ctx: AuthContext = Depends(require_permission("ai:read")),
    db: Session = Depends(get_db),
) -> AiStatusOut:
    return analyzer.get_ai_status(db)


@router.get("/ai/analyses", response_model=Page[AiAnalysisOut])
def list_ai_analyses(
    correlation_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    _ctx: AuthContext = Depends(require_permission("ai:read")),
    db: Session = Depends(get_db),
) -> Page[AiAnalysisOut]:
    rows, total = analyzer.list_analyses(db, correlation_id=correlation_id, page=page, page_size=page_size)
    items = [serializers.ai_out(a) for a in rows]
    return Page.build([i for i in items if i is not None], total, page, page_size)


@router.post("/ai/test", response_model=AiTestResult)
def test_ai_connectivity(
    payload: AiTestRequest | None = Body(default=None),
    ctx: AuthContext = Depends(require_permission("ai:write")),
    db: Session = Depends(get_db),
) -> AiTestResult:
    return analyzer.test_ai(db, payload.prompt if payload else None, ctx.actor)
