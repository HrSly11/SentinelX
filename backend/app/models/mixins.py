"""Reusable column helpers for ORM models."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column


def pk() -> Mapped[int]:
    """BIGSERIAL primary key."""
    return mapped_column(BigInteger, primary_key=True, autoincrement=True)


def created_at_col() -> Mapped[datetime]:
    """``created_at timestamptz default now()``."""
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


def updated_at_col() -> Mapped[datetime]:
    """``updated_at timestamptz`` refreshed on ORM updates."""
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
