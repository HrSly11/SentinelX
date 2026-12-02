"""Parse Apache JMeter .jtl results into a structured summary.json consumed by SentinelX UI."""

from __future__ import annotations

import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(sorted_vals[int(k)], 2)
    return round(sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f), 2)


def _compute_apdex(elapsed_list: list[float], success_list: list[bool], t_ms: float = 500.0) -> float:
    if not elapsed_list:
        return 0.0
    satisfied = 0
    tolerating = 0
    for ms, ok in zip(elapsed_list, success_list):
        if not ok:
            continue
        if ms <= t_ms:
            satisfied += 1
        elif ms <= 4.0 * t_ms:
            tolerating += 1
    return round((satisfied + 0.5 * tolerating) / len(elapsed_list), 4)


def parse_jtl(jtl_path: Path, out_json: Path) -> dict[str, Any]:
    rows: list[dict[str, str]] = []
    with jtl_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rows.append(row)

    if not rows:
        raise RuntimeError(f"No samples found in {jtl_path}")

    timestamps = [int(r["timeStamp"]) for r in rows]
    elapsed = [float(r["elapsed"]) for r in rows]
    successes = [r["success"].strip().lower() == "true" for r in rows]
    total_bytes = sum(int(r.get("bytes") or 0) for r in rows)

    start_ms = min(timestamps)
    end_ms = max(int(r["timeStamp"]) + int(float(r["elapsed"])) for r in rows)
    duration_sec = max((end_ms - start_ms) / 1000.0, 0.001)

    total_samples = len(rows)
    error_count = sum(1 for ok in successes if not ok)
    error_rate_pct = round((error_count / total_samples) * 100.0, 2)
    sorted_all = sorted(elapsed)

    by_label: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_label[r["label"]].append(
            {
                "elapsed": float(r["elapsed"]),
                "success": r["success"].strip().lower() == "true",
                "code": r.get("responseCode", ""),
                "ts": int(r["timeStamp"]),
            }
        )

    endpoints: list[dict[str, Any]] = []
    for label in sorted(by_label.keys()):
        items = by_label[label]
        raw_vals = [i["elapsed"] for i in items]
        vals = sorted(raw_vals)
        oks = [i["success"] for i in items]
        errs = sum(1 for ok in oks if not ok)
        ep_start = min(i["ts"] for i in items)
        ep_end = max(i["ts"] + i["elapsed"] for i in items)
        ep_dur = max((ep_end - ep_start) / 1000.0, 0.001)
        endpoints.append(
            {
                "label": label,
                "samples": len(items),
                "errors": errs,
                "error_rate_pct": round((errs / len(items)) * 100.0, 2),
                "avg_ms": round(statistics.mean(vals), 2),
                "median_ms": _percentile(vals, 50),
                "p90_ms": _percentile(vals, 90),
                "p95_ms": _percentile(vals, 95),
                "p99_ms": _percentile(vals, 99),
                "min_ms": round(vals[0], 2),
                "max_ms": round(vals[-1], 2),
                "throughput_rps": round(len(items) / ep_dur, 2),
                "apdex": _compute_apdex(raw_vals, oks),
            }
        )

    summary: dict[str, Any] = {
        "tool": "Apache JMeter 5.6.3",
        "plan_file": "performance/jmeter/SentinelX_LoadTest_Plan.jmx",
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "duration_sec": round(duration_sec, 2),
        "total_samples": total_samples,
        "error_count": error_count,
        "error_rate_pct": error_rate_pct,
        "throughput_rps": round(total_samples / duration_sec, 2),
        "received_kb_per_sec": round((total_bytes / 1024.0) / duration_sec, 2),
        "avg_ms": round(statistics.mean(sorted_all), 2),
        "median_ms": _percentile(sorted_all, 50),
        "p90_ms": _percentile(sorted_all, 90),
        "p95_ms": _percentile(sorted_all, 95),
        "p99_ms": _percentile(sorted_all, 99),
        "min_ms": round(sorted_all[0], 2),
        "max_ms": round(sorted_all[-1], 2),
        "apdex": _compute_apdex(elapsed, successes, t_ms=500.0),
        "sla_passed": error_rate_pct == 0.0 and _percentile(sorted_all, 95) <= 2500.0,
        "report_url": "/jmeter-report/index.html",
        "endpoints": endpoints,
    }

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("Usage: python parse_jtl_summary.py <results.jtl> <summary.json>")
    res = parse_jtl(Path(sys.argv[1]), Path(sys.argv[2]))
    print(
        f"[JMeter Summary] samples={res['total_samples']} errors={res['error_count']} "
        f"({res['error_rate_pct']}%) throughput={res['throughput_rps']} req/s "
        f"avg={res['avg_ms']}ms p95={res['p95_ms']}ms p99={res['p99_ms']}ms apdex={res['apdex']}"
    )
