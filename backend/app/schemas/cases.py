"""Alert and incident schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.core.enums import CaseStatus, IncidentActionType, Severity
from app.schemas.common import UserRef, UtcDatetime
from app.schemas.correlations import AiAnalysisOut, CorrelationOut
from app.schemas.events import SecurityEventOut


class HistoryEntry(BaseModel):
    id: int
    user: UserRef | None
    action: str
    action_type: str | None = None
    field: str | None
    old_value: str | None
    new_value: str | None
    comment: str | None
    created_at: UtcDatetime


class AlertOut(BaseModel):
    id: int
    title: str
    description: str
    severity: str
    status: str
    risk_score: int
    correlation_id: int | None
    assigned_to: UserRef | None
    created_at: UtcDatetime
    updated_at: UtcDatetime
    resolved_at: UtcDatetime | None
    incident_ids: list[int]


class AlertDetail(AlertOut):
    correlation: CorrelationOut | None
    events: list[SecurityEventOut]
    ai_analysis: AiAnalysisOut | None
    history: list[HistoryEntry]


class AlertUpdate(BaseModel):
    status: CaseStatus | None = None
    severity: Severity | None = None
    assigned_to_id: int | None = None
    comment: str | None = Field(None, max_length=4000)


class CommentRequest(BaseModel):
    comment: str = Field(min_length=1, max_length=4000)


class AlertToIncident(BaseModel):
    title: str | None = Field(None, max_length=255)
    description: str | None = Field(None, max_length=8000)
    severity: Severity | None = None
    assigned_to_id: int | None = None


class IncidentOut(BaseModel):
    id: int
    code: str
    title: str
    description: str
    severity: str
    status: str
    assigned_to: UserRef | None
    created_by: UserRef | None
    opened_at: UtcDatetime
    resolved_at: UtcDatetime | None
    resolution: str | None
    updated_at: UtcDatetime
    alert_count: int


class IncidentDetail(IncidentOut):
    alerts: list[AlertOut]
    history: list[HistoryEntry]


class IncidentCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field("", max_length=8000)
    severity: Severity
    assigned_to_id: int | None = None
    alert_ids: list[int] = Field(default_factory=list)


class IncidentUpdate(BaseModel):
    status: CaseStatus | None = None
    severity: Severity | None = None
    assigned_to_id: int | None = None
    resolution: str | None = Field(None, max_length=8000)
    comment: str | None = Field(None, max_length=4000)


class IncidentActionRequest(BaseModel):
    action_type: IncidentActionType
    description: str = Field(min_length=1, max_length=4000)
