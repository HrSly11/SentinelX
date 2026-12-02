"""Fine-grained trial-and-error threshold refinement (80, 85, 90, 95 simultaneous users)."""

from __future__ import annotations

import json
import shutil
import sys
import time
import urllib.request
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import run_stress_sweep as rss  # noqa: E402


def _backend_healthy() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/api/v1/health", timeout=2.5) as resp:
            return resp.status == 200
    except Exception:
        return False


def main() -> None:
    res_path = rss.SWEEP_DIR / "stress_sweep_results.json"
    data = json.loads(res_path.read_text(encoding="utf-8"))
    # Keep only valid baseline points (10, 25, 50, 75, 100) and drop prior contaminated runs
    rows_by_u = {r["users"]: r for r in data["req3_stress_sweep"] if r["users"] in {10, 25, 50, 75, 100}}

    for _ in range(15):
        if _backend_healthy():
            break
        time.sleep(1.0)
    if not _backend_healthy():
        raise RuntimeError("Backend :8000 not healthy before refinement sweep")

    for u in [80, 85, 90, 95]:
        if not _backend_healthy():
            print(f"   [STOP] Backend became unresponsive after prior step; skipping {u} to avoid contaminated data.")
            break
        time.sleep(7.5)
        r = rss.run_jmeter_cli(
            rss.PROF_PLANS_DIR / "03_Prueba_Estres_Variabilidad_Hilos_MaxUsuarios.jmx",
            tag=f"03_sweep_{u:03d}u",
            j_props={"USUARIOS": u, "RAMP_UP": 3, "LOOPS": 3, "SLA_MS": 3000},
            generate_html=True,
            report_title=f"SentinelX Estres - {u} Usuarios Simultaneos (Apache JMeter 5.6.3)",
        )
        if r["total_samples"] < 10:
            print(f"   [WARN] Skipping {u}u (only {r['total_samples']} samples due to login timeout).")
            break
        stage = rss.classify_stage(r)
        row = {
            "users": u,
            "ramp_up_sec": 3,
            "loops": 3,
            "total_samples": r["total_samples"],
            "error_count": r["error_count"],
            "error_rate_pct": r["error_rate_pct"],
            "throughput_rps": r["throughput_rps"],
            "avg_ms": r["avg_ms"],
            "median_ms": r["median_ms"],
            "p90_ms": r["p90_ms"],
            "p95_ms": r["p95_ms"],
            "p99_ms": r["p99_ms"],
            "max_ms": r["max_ms"],
            "apdex": r["apdex"],
            "stage": stage,
            "top_failure_reason": r["top_failure_reason"],
            "report_dir": r["report_dir"],
        }
        rows_by_u[u] = row
        print(
            f"   -> {u:3d} users | samples={row['total_samples']:4d} | rps={row['throughput_rps']:6.1f} | "
            f"avg={row['avg_ms']:6.1f}ms | p95={row['p95_ms']:6.1f}ms | err={row['error_rate_pct']:5.2f}% | "
            f"apdex={row['apdex']:.3f} | {stage} ({row['top_failure_reason']})"
        )

    sweep_rows = [rows_by_u[k] for k in sorted(rows_by_u)]
    opt = [r["users"] for r in sweep_rows if r["stage"] == "Optimo (Carga Normal)"]
    sust = [r["users"] for r in sweep_rows if r["stage"] in {"Optimo (Carga Normal)", "Estable / Limite Sostenible"}]
    col = [r["users"] for r in sweep_rows if r["stage"] in {"Degradado (Zona de Estres)", "Colapso / Saturacion"}]

    data["req3_stress_sweep"] = sweep_rows
    data["max_optimal_users"] = max(opt) if opt else sweep_rows[0]["users"]
    data["max_sustainable_users"] = max(sust) if sust else data["max_optimal_users"]
    data["collapse_users"] = min(col) if col else None
    res_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    chart = rss.SWEEP_DIR / "curva_capacidad_y_colapso_jmeter.png"
    rss.generate_stress_curve_600dpi(
        sweep_rows, data["max_optimal_users"], data["max_sustainable_users"], data["collapse_users"], chart
    )
    shutil.copy2(chart, rss.PROF_JMETER_ROOT / chart.name)
    rss.generate_evidence_docx(
        data,
        chart,
        [
            rss.REPO_ROOT / "Evidencia_Semana14_JMeter_SentinelX.docx",
            rss.PROF_JMETER_ROOT / "Evidencia_Semana14_JMeter_SentinelX.docx",
        ],
    )
    print(f"\nREFINED MAX OPTIMAL: {data['max_optimal_users']} | MAX SUSTAINABLE: {data['max_sustainable_users']} | FIRST COLLAPSE: {data['collapse_users']}")


if __name__ == "__main__":
    main()
