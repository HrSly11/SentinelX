"""Wait until PostgreSQL accepts connections before running migrations or starting the server."""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import build_engine  # noqa: E402


def wait_for_db(max_attempts: int = 30, delay_seconds: float = 1.0) -> int:
    url = get_settings().database_url
    eng = build_engine(url)
    for attempt in range(1, max_attempts + 1):
        try:
            with eng.connect() as conn:
                conn.execute(text("SELECT 1"))
            print(f"[wait_for_db] PostgreSQL disponible (intento {attempt}/{max_attempts}).")
            eng.dispose()
            return 0
        except Exception as exc:
            print(f"[wait_for_db] Esperando PostgreSQL ({attempt}/{max_attempts}): {exc}")
            time.sleep(delay_seconds)
    eng.dispose()
    print("[wait_for_db] Tiempo de espera agotado al conectar con PostgreSQL.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(wait_for_db())
