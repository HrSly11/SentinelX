"""Pytest fixtures binding SentinelX to ``sentinelx_test`` with RBAC, catalogues and trigger enforcement."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from urllib.parse import urlsplit, urlunsplit

# Force test environment BEFORE importing application modules so APScheduler stays disabled
os.environ["ENVIRONMENT"] = "test"
os.environ["SLACK_WEBHOOK_URL"] = ""
os.environ["LANGFLOW_BASE_URL"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core import database  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.database import Base  # noqa: E402
from app.core.permissions import PERMISSIONS, ROLES, permission_module  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import Permission, Role, SystemConfiguration, User  # noqa: E402
from app.services import audit  # noqa: E402
from app.services.audit import SYSTEM_ACTOR  # noqa: E402
from scripts.seed import seed_catalogues  # noqa: E402

AUDIT_TRIGGER_SQL = """
CREATE OR REPLACE FUNCTION audit_logs_block_mutation() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit_logs es inmutable: % no permitido', TG_OP
        USING ERRCODE = 'insufficient_privilege';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_logs_immutable ON audit_logs;
CREATE TRIGGER trg_audit_logs_immutable
    BEFORE UPDATE OR DELETE ON audit_logs
    FOR EACH ROW EXECUTE FUNCTION audit_logs_block_mutation();
"""


def _resolve_test_db_url() -> str:
    get_settings.cache_clear()
    settings = get_settings()
    if settings.test_database_url.strip():
        url = settings.test_database_url.strip()
    else:
        parts = urlsplit(settings.database_url)
        db_name = parts.path.lstrip("/")
        test_name = db_name if db_name.endswith("_test") else f"{db_name}_test"
        url = urlunsplit((parts.scheme, parts.netloc, f"/{test_name}", parts.query, parts.fragment))

    target_db = urlsplit(url).path.lstrip("/")
    if not target_db.endswith("_test"):
        raise RuntimeError(f"Refusing to run destructive test suite against non-test database: {target_db}")
    return url


TEST_DATABASE_URL = _resolve_test_db_url()
database.configure_engine(TEST_DATABASE_URL)

from app.api.v1.auth import login_limiter  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def password_hashes() -> dict[str, str]:
    """Compute real 12-round bcrypt hashes once per test session."""
    settings = get_settings()
    return {
        "admin": hash_password(settings.seed_admin_password),
        "analista": hash_password(settings.seed_analyst_password),
        "supervisor": hash_password(settings.seed_supervisor_password),
        "auditor": hash_password(settings.seed_auditor_password),
    }


@pytest.fixture(scope="session")
def test_schema(password_hashes: dict[str, str]) -> Iterator[None]:
    """Recreate schema and immutability trigger on ``sentinelx_test`` once per session."""
    with database.engine.begin() as conn:
        conn.execute(text("DROP FUNCTION IF EXISTS audit_logs_block_mutation() CASCADE"))
    Base.metadata.drop_all(bind=database.engine)
    Base.metadata.create_all(bind=database.engine)
    with database.engine.begin() as conn:
        conn.execute(text(AUDIT_TRIGGER_SQL))
    yield
    database.engine.dispose()


@pytest.fixture()
def seeded_db(test_schema: None, password_hashes: dict[str, str]) -> Iterator[None]:
    """Truncate all tables and seed RBAC, 4 demo users, sources, rules, IoCs and config."""
    login_limiter.reset()
    table_list = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with database.engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE {table_list} RESTART IDENTITY CASCADE"))

    db = database.SessionLocal()
    try:
        perms: dict[str, Permission] = {}
        for code, desc in PERMISSIONS.items():
            p = Permission(code=code, module=permission_module(code), description=desc)
            db.add(p)
            perms[code] = p
        db.flush()

        roles: dict[str, Role] = {}
        for rname, spec in ROLES.items():
            r = Role(
                name=rname,
                display_name=str(spec["display_name"]),
                description=str(spec["description"]),
                is_system=True,
                permissions=[perms[c] for c in spec["permissions"]],  # type: ignore[index]
            )
            db.add(r)
            roles[rname] = r
        db.flush()

        users_spec = [
            ("admin", "admin@sentinelx.local", "Administrador SOC", "admin"),
            ("analista", "analista@sentinelx.local", "Analista SOC", "soc_analyst"),
            ("supervisor", "supervisor@sentinelx.local", "Supervisor SOC", "supervisor"),
            ("auditor", "auditor@sentinelx.local", "Auditor de Seguridad", "auditor"),
        ]
        admin_user: User | None = None
        for uname, email, full_name, rname in users_spec:
            u = User(
                username=uname,
                email=email,
                full_name=full_name,
                password_hash=password_hashes[uname],
                is_active=True,
                roles=[roles[rname]],
            )
            db.add(u)
            db.flush()
            if uname == "admin":
                admin_user = u
            audit.record(
                db,
                module="users",
                action="create",
                actor=SYSTEM_ACTOR,
                entity_type="user",
                entity_id=u.id,
                details={"username": uname, "role": rname, "seed": True},
            )

        seed_catalogues(db, admin_user=admin_user)
        # Default ai.enabled to false in standard API tests for deterministic speed;
        # test_ollama_live.py explicitly enables and tests the LLM chain.
        ai_cfg = db.execute(
            select(SystemConfiguration).where(SystemConfiguration.key == "ai.enabled")
        ).scalar_one_or_none()
        if ai_cfg is not None:
            ai_cfg.value = False

        db.commit()
    finally:
        db.close()
    yield


@pytest.fixture()
def db_session(seeded_db: None) -> Iterator[Session]:
    """Provide a direct SQLAlchemy session against ``sentinelx_test``."""
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(seeded_db: None) -> Iterator[TestClient]:
    """Provide a FastAPI TestClient bound to ``sentinelx_test``."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def login_as(client: TestClient) -> Callable[[str, str], dict[str, str]]:
    """Authenticate a user via ``POST /api/v1/auth/login`` and return Bearer headers."""

    def _do_login(username: str, password: str) -> dict[str, str]:
        resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
        assert resp.status_code == 200, resp.text
        token = resp.json()["access_token"]
        login_limiter.reset()
        return {"Authorization": f"Bearer {token}"}

    return _do_login


@pytest.fixture()
def admin_headers(login_as: Callable[[str, str], dict[str, str]]) -> dict[str, str]:
    return login_as("admin", get_settings().seed_admin_password)


@pytest.fixture()
def analyst_headers(login_as: Callable[[str, str], dict[str, str]]) -> dict[str, str]:
    return login_as("analista", get_settings().seed_analyst_password)


@pytest.fixture()
def supervisor_headers(login_as: Callable[[str, str], dict[str, str]]) -> dict[str, str]:
    return login_as("supervisor", get_settings().seed_supervisor_password)


@pytest.fixture()
def auditor_headers(login_as: Callable[[str, str], dict[str, str]]) -> dict[str, str]:
    return login_as("auditor", get_settings().seed_auditor_password)
