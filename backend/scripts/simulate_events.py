"""CLI helper to inject DEMO multi-source security scenarios and optionally run correlation."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal  # noqa: E402
from app.services import simulator  # noqa: E402
from app.services.audit import Actor  # noqa: E402
from app.services.correlation import engine as correlation_engine  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Simulador CLI de escenarios DEMO para SentinelX.")
    parser.add_argument(
        "--scenario",
        choices=["campaign", "bruteforce_vpn", "recon", "lateral_movement", "noise"],
        default="campaign",
        help="Escenario DEMO a generar.",
    )
    parser.add_argument("--minutes-ago", type=int, default=5, help="Minutos hacia atrás para las marcas de tiempo.")
    parser.add_argument("--correlate", action="store_true", help="Ejecutar el motor de correlación tras la ingesta.")
    args = parser.parse_args()

    actor = Actor(username="cli-simulator", ip_address="127.0.0.1")
    db = SessionLocal()
    try:
        result = simulator.simulate(db, args.scenario, args.minutes_ago, actor)
        print(
            f"[simulate] Escenario DEMO '{args.scenario}': aceptados={result.accepted}, "
            f"duplicados={result.duplicates}, rechazados={result.rejected}"
        )
        if args.correlate:
            run = correlation_engine.run_correlation(
                db, trigger="manual", window_minutes=max(args.minutes_ago + 15, 15), actor=actor
            )
            print(
                f"[correlate] Run #{run.id}: eventos={run.events_scanned}, "
                f"correlaciones_nuevas={run.correlations_created}, alertas={run.alerts_created}"
            )
        db.commit()
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
