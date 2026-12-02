"""Correlation rules, runs, correlations and their event links."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (BigInteger, Boolean, Column, DateTime, ForeignKey, Index, Integer, String, Table, Text,
                        func)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.event import SecurityEvent
from app.models.mixins import created_at_col, pk, updated_at_col

correlation_events = Table(
    "correlation_events",
    Base.metadata,
    Column("correlation_id", BigInteger, ForeignKey("event_correlations.id", ondelete="CASCADE"), primary_key=True),
    Column("event_id", BigInteger, ForeignKey("security_events.id", ondelete="CASCADE"), primary_key=True,
           index=True),
)


class CorrelationRule(Base):
    """Configurable multi-source correlation rule."""

    __tablename__ = "correlation_rules"

    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    group_by: Mapped[str] = mapped_column(String(16), nullable=False)
    window_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    min_source_types: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    required_source_types: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    conditions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    min_events: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    base_severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    base_score: Mapped[int] = mapped_column(Integer, nullable=False, default=40)
    suppression_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class CorrelationRun(Base):
    """One execution of the correlation engine."""

    __tablename__ = "correlation_runs"

    id: Mapped[int] = pk()
    trigger: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    events_scanned: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    groups_evaluated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    correlations_created: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    correlations_updated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    alerts_created: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="running")
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at_col()


class EventCorrelation(Base):
    """A group of related multi-source events detected by a rule."""

    __tablename__ = "event_correlations"
    __table_args__ = (
        Index("ix_event_correlations_rule_group_window", "rule_id", "group_key_value", "window_end"),
    )

    id: Mapped[int] = pk()
    run_id: Mapped[int | None] = mapped_column(ForeignKey("correlation_runs.id", ondelete="SET NULL"))
    rule_id: Mapped[int | None] = mapped_column(ForeignKey("correlation_rules.id", ondelete="SET NULL"))
    group_key_type: Mapped[str] = mapped_column(String(16), nullable=False)
    group_key_value: Mapped[str] = mapped_column(String(255), nullable=False)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_types: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    event_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="new")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    narrative: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True,
                                                 server_default=func.now())
    updated_at: Mapped[datetime] = updated_at_col()

    rule: Mapped[CorrelationRule | None] = relationship(lazy="joined")
    events: Mapped[list[SecurityEvent]] = relationship(secondary=correlation_events, lazy="selectin",
                                                       order_by=SecurityEvent.occurred_at)
