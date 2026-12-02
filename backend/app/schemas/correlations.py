"""Correlation, rule, run and AI analysis schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.core.enums import CorrelationStatus, GroupKeyType, Severity, SourceType
from app.schemas.common import UtcDatetime
from app.schemas.events import SecurityEventOut


class ObservedFact(BaseModel):
    statement: str
    event_ids: list[int]


class Inference(BaseModel):
    statement: str
    confidence: Literal["low", "medium", "high"]


class AttackPattern(BaseModel):
    technique_id: str
    name: str
    evidence_event_ids: list[int]


class AiAnalysisOut(BaseModel):
    id: int
    correlation_id: int
    provider: Literal["ollama", "deterministic"]
    model: str
    prompt_version: str
    status: Literal["success", "fallback", "failed"]
    observed_facts: list[ObservedFact]
    inferences: list[Inference]
    attack_patterns: list[AttackPattern]
    risk_classification: Severity
    recommendations: list[str]
    narrative: str
    duration_ms: int
    error: str | None
    created_at: UtcDatetime


class CorrelationOut(BaseModel):
    id: int
    rule_id: int | None
    rule_name: str | None
    group_key_type: str
    group_key_value: str
    window_start: UtcDatetime
    window_end: UtcDatetime
    source_types: list[str]
    event_count: int
    risk_score: int
    severity: str
    status: str
    summary: str
    created_at: UtcDatetime
    updated_at: UtcDatetime
    alert_id: int | None
    has_ai_analysis: bool


class GraphNode(BaseModel):
    id: str
    type: Literal["entity", "event", "source"]
    label: str
    severity: str | None = None
    source_type: str | None = None


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    label: str | None = None


class CorrelationGraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class CorrelationDetail(CorrelationOut):
    narrative: str | None
    events: list[SecurityEventOut]
    ai_analysis: AiAnalysisOut | None
    graph: CorrelationGraph


class CorrelationStatusUpdate(BaseModel):
    status: CorrelationStatus


class CorrelationRunRequest(BaseModel):
    window_minutes: int | None = Field(None, ge=1, le=10080)


class CorrelationRunOut(BaseModel):
    id: int
    trigger: str
    started_at: UtcDatetime
    finished_at: UtcDatetime | None
    window_start: UtcDatetime
    window_end: UtcDatetime
    events_scanned: int
    groups_evaluated: int
    correlations_created: int
    correlations_updated: int
    alerts_created: int
    status: str
    error: str | None


class RuleCondition(BaseModel):
    source_type: SourceType
    event_types: list[str] = Field(min_length=1)
    min_count: int = Field(1, ge=1, le=1000)


class CorrelationRuleOut(BaseModel):
    id: int
    name: str
    description: str
    is_enabled: bool
    group_by: str
    window_minutes: int
    min_source_types: int
    required_source_types: list[str]
    conditions: list[RuleCondition]
    min_events: int
    base_severity: str
    base_score: int
    suppression_minutes: int
    created_at: UtcDatetime
    updated_at: UtcDatetime


class CorrelationRuleIn(BaseModel):
    name: str = Field(min_length=3, max_length=160)
    description: str = Field("", max_length=4000)
    is_enabled: bool = True
    group_by: GroupKeyType
    window_minutes: int = Field(15, ge=1, le=10080)
    min_source_types: int = Field(2, ge=1, le=5)
    required_source_types: list[SourceType] = Field(default_factory=list)
    conditions: list[RuleCondition] = Field(default_factory=list)
    min_events: int = Field(2, ge=1, le=10000)
    base_severity: Severity = Severity.MEDIUM
    base_score: int = Field(40, ge=0, le=100)
    suppression_minutes: int = Field(60, ge=0, le=10080)

    @model_validator(mode="after")
    def _consistency(self) -> "CorrelationRuleIn":
        from app.core.enums import EVENT_TYPES
        for cond in self.conditions:
            unknown = [e for e in cond.event_types if e not in EVENT_TYPES]
            if unknown:
                raise ValueError(f"Tipos de evento desconocidos: {', '.join(unknown)}")
        if len(set(self.required_source_types)) > self.min_source_types:
            self.min_source_types = len(set(self.required_source_types))
        return self


class AiStatusLangflow(BaseModel):
    configured: bool
    url: str | None
    reachable: bool


class AiStatusOut(BaseModel):
    enabled: bool
    provider: Literal["ollama"] = "ollama"
    base_url: str
    model: str
    reachable: bool
    available_models: list[str]
    langchain_version: str
    langflow: AiStatusLangflow


class AiTestRequest(BaseModel):
    prompt: str | None = Field(None, max_length=2000)


class AiTestResult(BaseModel):
    ok: bool
    model: str
    response: str
    duration_ms: int
