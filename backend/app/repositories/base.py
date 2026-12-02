"""Generic query helpers shared by repositories."""

from __future__ import annotations

from typing import Any, TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

T = TypeVar("T")


def paginate(db: Session, stmt: Select[Any], page: int, page_size: int) -> tuple[list[Any], int]:
    """Execute ``stmt`` with LIMIT/OFFSET and return ``(rows, total)``."""
    total = db.execute(select(func.count()).select_from(stmt.order_by(None).subquery())).scalar_one()
    rows = list(db.execute(stmt.limit(page_size).offset((page - 1) * page_size)).unique().scalars())
    return rows, int(total)


def like_pattern(term: str) -> str:
    """Escape LIKE wildcards and wrap the term for a contains search."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
