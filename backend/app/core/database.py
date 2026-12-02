"""SQLAlchemy engine, session factory and declarative base."""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import MetaData, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Declarative base with a deterministic constraint naming convention."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def build_engine(url: str) -> Engine:
    """Create an engine whose sessions always operate in UTC (PgBouncer/cloud safe)."""
    is_postgres = url.startswith("postgresql") or url.startswith("postgres")
    engine_kwargs: dict[str, object] = {
        "pool_pre_ping": True,
        "future": True,
    }
    if is_postgres:
        engine_kwargs["pool_size"] = 10
        engine_kwargs["max_overflow"] = 20
        # Do NOT pass `options: -c timezone=utc` in connect_args: Neon/Supabase PgBouncer
        # poolers reject startup `options` parameters. Enforce UTC via connect event below.
        engine_kwargs["connect_args"] = {"connect_timeout": 5}

    eng = create_engine(url, **engine_kwargs)

    if is_postgres:
        @event.listens_for(eng, "connect")
        def _set_utc_timezone(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("SET TIME ZONE 'UTC'")
                if not getattr(dbapi_connection, "autocommit", False):
                    dbapi_connection.commit()
            finally:
                cursor.close()

    return eng


engine: Engine = build_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def configure_engine(url: str) -> None:
    """Rebind the global engine/session factory (used by the test-suite)."""
    global engine
    engine.dispose()
    engine = build_engine(url)
    SessionLocal.configure(bind=engine)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a session that commits on success."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
