"""Source, ingestion and security event schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.enums import ConnectionStatus, IntegrationType, OperationalStatus, SourceType
from app.schemas.common import IpStr, UtcDatetime


class SourceOut(BaseModel):
    id: int
    name: str
    source_type: str
    integration_type: str
    vendor: str | None
    description: str | None
    config: dict[str, Any]
    ingest_key_prefix: str | None
    connection_status: str
    operational_status: str
    last_sync_at: UtcDatetime | None
    events_count: int
    events_last_24h: int
    created_at: UtcDatetime
    updated_at: UtcDatetime


class SourceWithKey(SourceOut):
    ingest_key: str


class SourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=128)
    source_type: SourceType
    integration_type: IntegrationType
    vendor: str | None = Field(None, max_length=128)
    description: str | None = Field(None, max_length=2000)
    config: dict[str, Any] = Field(default_factory=dict)
    operational_status: OperationalStatus = OperationalStatus.ACTIVE


class SourceUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=128)
    source_type: SourceType
    integration_type: IntegrationType
    vendor: str | None = Field(None, max_length=128)
    description: str | None = Field(None, max_length=2000)
    config: dict[str, Any] = Field(default_factory=dict)
    operational_status: OperationalStatus = OperationalStatus.ACTIVE


class SourceTestResult(BaseModel):
    status: ConnectionStatus
    message: str
    checked_at: UtcDatetime


class IngestError(BaseModel):
    index: int
    message: str


class IngestResult(BaseModel):
    accepted: int
    duplicates: int
    rejected: int
    event_ids: list[int]
    errors: list[IngestError]


class EventsCreate(BaseModel):
    source_id: int
    events: list[dict[str, Any]] = Field(min_length=1, max_length=500)


SimulationScenario = Literal["campaign", "bruteforce_vpn", "recon", "lateral_movement", "noise"]


class SimulateRequest(BaseModel):
    scenario: SimulationScenario
    minutes_ago: int | None = Field(None, ge=0, le=1440 * 7)


class SimulateResult(IngestResult):
    scenario: str
    demo: bool = True


class SecurityEventOut(BaseModel):
    id: int
    source_id: int
    source_name: str
    source_type: str
    external_id: str | None
    event_type: str
    category: str
    severity: str
    occurred_at: UtcDatetime
    received_at: UtcDatetime
    src_ip: IpStr
    dst_ip: IpStr
    src_port: int | None
    dst_port: int | None
    username: str | None
    hostname: str | None
    country: str | None
    action: str | None
    outcome: str | None
    message: str
    is_duplicate: bool
    duplicate_of_id: int | None
    ioc_match: bool
    correlated: bool


class EventCorrelationRef(BaseModel):
    id: int
    severity: str
    risk_score: int
    group_key_type: str
    group_key_value: str
    created_at: UtcDatetime


class TraceStep(BaseModel):
    stage: Literal["received", "normalized", "deduplicated", "stored", "correlated", "alerted"]
    at: UtcDatetime
    detail: str


class SecurityEventDetail(SecurityEventOut):
    raw: dict[str, Any]
    normalized: dict[str, Any]
    fingerprint: str
    ingest_channel: str
    correlations: list[EventCorrelationRef]
    trace: list[TraceStep]


class KeyCount(BaseModel):
    key: str
    count: int


class EventStats(BaseModel):
    by_source_type: list[KeyCount]
    by_severity: list[KeyCount]
    by_event_type: list[KeyCount]


class EventFilters(BaseModel):
    """Query filters for the events list."""

    source_id: int | None = None
    source_type: str | None = None
    event_type: str | None = None
    severity: str | None = None
    src_ip: str | None = None
    username: str | None = None
    hostname: str | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    is_duplicate: bool | None = None
    correlated: bool | None = None
    search: str | None = None
    sort: Literal["occurred_at", "-occurred_at", "severity", "-severity"] = "-occurred_at"
