"""AI analysis results attached to correlations."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import created_at_col, pk


class AiAnalysis(Base):
    """Validated LLM (or deterministic fallback) analysis of a correlation."""

    __tablename__ = "ai_analysis"

    id: Mapped[int] = pk()
    correlation_id: Mapped[int] = mapped_column(ForeignKey("event_correlations.id", ondelete="CASCADE"),
                                                nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    observed_facts: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    inferences: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    attack_patterns: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    risk_classification: Mapped[str] = mapped_column(String(16), nullable=False)
    recommendations: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    narrative: Mapped[str] = mapped_column(Text, nullable=False, default="")
    raw_response: Mapped[str | None] = mapped_column(Text)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at_col()
