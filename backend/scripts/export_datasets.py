"""Deterministic offline exporter for SentinelX SOC multi-source telemetry datasets.

Generates reproducible CSV/JSON telemetry events (all 5 SOC scenarios across VPN, EDR,
Firewall, and Active Directory normalized through the real ingestion normalizer), the
IoC threat-intelligence catalog, and the academic/engineering dataset card in ``datasets/``.
Does NOT require a running PostgreSQL database.
"""

from __future__ import annotations

from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.normalization import normalize  # noqa: E402
from app.services.simulator import DEFAULT_SOURCES, build_scenario_batches  # noqa: E402
from scripts.seed import DEFAULT_IOCS  # noqa: E402

SCENARIOS: tuple[str, ...] = (
    "campaign",
    "bruteforce_vpn",
    "recon",
    "lateral_movement",
    "noise",
)

NUM_WAVES = 6
BASE_REFERENCE_UTC = datetime(2026, 4, 1, 0, 0, 0, tzinfo=timezone.utc)

EXTRA_DEMO_IOCS: list[dict[str, Any]] = [
    {
        "ioc_type": "ip",
        "value": "185.220.101.77",
        "description": "Secondary Tor exit relay observed in multi-stage VPN and AD campaigns (synthetic DEMO).",
        "severity": "critical",
        "source": "ThreatIntel-Demo",
    },
    {
        "ioc_type": "ip",
        "value": "91.214.124.94",
        "description": "External brute-force infrastructure targeting corporate VPN concentrators (synthetic DEMO).",
        "severity": "high",
        "source": "AbuseIPDB-Demo",
    },
    {
        "ioc_type": "ip",
        "value": "45.155.205.112",
        "description": "Automated perimeter port-scanning host reported in threat feeds (synthetic DEMO).",
        "severity": "high",
        "source": "CERT-Demo",
    },
]

# Deterministic wave-level actor/IP variations (wave 1 keeps exact canonical seed values)
_WAVE_VARIATIONS: dict[int, dict[str, str]] = {
    1: {},
    2: {
        "mrodriguez": "dcabrera",
        "WS-FIN-04": "WS-FIN-09",
        "jperez": "kramirez",
        "clopez": "vsalazar",
        "SRV-APP-02": "SRV-APP-05",
    },
    3: {
        "185.220.101.42": "185.220.101.77",
        "91.214.124.88": "91.214.124.94",
        "45.155.205.99": "45.155.205.112",
        "mrodriguez": "mrodriguez",
        "WS-FIN-04": "WS-OPS-11",
    },
    4: {
        "185.220.101.42": "185.220.101.77",
        "mrodriguez": "rvega",
        "jperez": "pmorales",
        "clopez": "agarcia",
        "SRV-APP-02": "SRV-DB-03",
        "10.20.15.32": "10.20.15.48",
    },
    5: {
        "91.214.124.88": "91.214.124.94",
        "45.155.205.99": "45.155.205.112",
        "mrodriguez": "fcastro",
        "WS-FIN-04": "WS-ADM-07",
        "clopez": "jnavarro",
        "SRV-APP-02": "SRV-APP-08",
    },
    6: {
        "mrodriguez": "smedina",
        "WS-FIN-04": "WS-FIN-12",
        "jperez": "lortega",
        "clopez": "eherrera",
        "SRV-APP-02": "SRV-ERP-01",
        "10.20.15.32": "10.20.15.61",
    },
}


def _apply_replacements(payload: dict[str, Any], replacements: dict[str, str]) -> dict[str, Any]:
    if not replacements:
        return dict(payload)
    out: dict[str, Any] = {}
    for k, v in payload.items():
        if isinstance(v, str):
            updated = v
            for old, new in replacements.items():
                if old in updated:
                    updated = updated.replace(old, new)
            out[k] = updated
        else:
            out[k] = v
    return out


def build_ioc_catalog() -> list[dict[str, Any]]:
    """Return the combined deterministic IoC catalog."""
    catalog: list[dict[str, Any]] = []
    for idx, item in enumerate([*DEFAULT_IOCS, *EXTRA_DEMO_IOCS], start=1):
        catalog.append(
            {
                "ioc_id": f"IOC-{idx:03d}",
                "ioc_type": item["ioc_type"],
                "value": item["value"],
                "severity": item["severity"],
                "source": item["source"],
                "is_active": True,
                "description": item["description"],
            }
        )
    return catalog


def _matches_ioc(ev_dict: dict[str, Any], raw_payload: dict[str, Any], iocs: list[dict[str, Any]]) -> bool:
    ip_set = {i["value"].strip() for i in iocs if i["ioc_type"] == "ip"}
    user_set = {i["value"].strip().lower() for i in iocs if i["ioc_type"] == "username"}
    needles = [i["value"].strip().lower() for i in iocs if i["ioc_type"] in ("domain", "hash")]

    if ev_dict.get("src_ip") in ip_set or ev_dict.get("dst_ip") in ip_set:
        return True
    if ev_dict.get("username") and str(ev_dict["username"]).lower() in user_set:
        return True
    blob = (str(ev_dict.get("message", "")) + " " + json.dumps(raw_payload, default=str)).lower()
    return any(n in blob for n in needles)


def generate_normalized_events(iocs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deterministically generate and normalize multi-source SOC telemetry across all scenarios."""
    source_meta = {s["source_type"]: s for s in DEFAULT_SOURCES}
    records: list[dict[str, Any]] = []
    seq = 1

    # Reference "now" well after the latest wave so parse_timestamp never caps timestamps
    ref_now = BASE_REFERENCE_UTC + timedelta(days=7)

    for wave in range(1, NUM_WAVES + 1):
        wave_start = BASE_REFERENCE_UTC + timedelta(hours=(wave - 1) * 4)
        replacements = _WAVE_VARIATIONS.get(wave, {})

        for sc_idx, scenario in enumerate(SCENARIOS):
            scenario_base = wave_start + timedelta(minutes=sc_idx * 25)
            batch = build_scenario_batches(scenario, scenario_base)  # type: ignore[arg-type]

            for item_idx, (source_type, raw_item) in enumerate(batch, start=1):
                mutated = _apply_replacements(raw_item, replacements)
                event_uid = f"SX-EV-{seq:04d}"
                mutated["external_id"] = f"sx-{scenario}-w{wave:02d}-{item_idx:02d}"
                mutated["_wave"] = wave

                normalized = normalize(source_type, mutated, ref_now)
                norm_dict = normalized.as_dict()
                src_info = source_meta[source_type]
                ioc_hit = _matches_ioc(norm_dict, mutated, iocs)

                records.append(
                    {
                        "event_uid": event_uid,
                        "wave": wave,
                        "scenario": scenario,
                        "is_malicious_scenario": scenario != "noise",
                        "source_type": source_type,
                        "source_name": src_info["name"],
                        "vendor": src_info["vendor"],
                        "external_id": norm_dict["external_id"],
                        "occurred_at": norm_dict["occurred_at"],
                        "event_type": norm_dict["event_type"],
                        "category": norm_dict["category"],
                        "severity": norm_dict["severity"],
                        "src_ip": norm_dict["src_ip"] or "",
                        "dst_ip": norm_dict["dst_ip"] or "",
                        "src_port": norm_dict["src_port"] if norm_dict["src_port"] is not None else "",
                        "dst_port": norm_dict["dst_port"] if norm_dict["dst_port"] is not None else "",
                        "username": norm_dict["username"] or "",
                        "hostname": norm_dict["hostname"] or "",
                        "country": norm_dict["country"] or "",
                        "action": norm_dict["action"] or "",
                        "outcome": norm_dict["outcome"] or "",
                        "ioc_match": ioc_hit,
                        "message": norm_dict["message"],
                        "raw_payload": mutated,
                    }
                )
                seq += 1

    return records


def write_dataset_readme(
    out_dir: Path,
    events: list[dict[str, Any]],
    iocs: list[dict[str, Any]],
) -> None:
    """Write a comprehensive dataset card covering both SOC telemetry and CyberVision-SentinelX."""
    by_scenario = Counter(e["scenario"] for e in events)
    by_source = Counter(e["source_type"] for e in events)
    by_severity = Counter(e["severity"] for e in events)
    ioc_hits = sum(1 for e in events if e["ioc_match"])

    scenario_rows = "\n".join(
        f"| `{sc}` | {by_scenario[sc]} | {'Malicious / Correlatable' if sc != 'noise' else 'Benign / Disjoint Baseline'} |"
        for sc in SCENARIOS
    )
    source_rows = "\n".join(
        f"| `{st}` | {by_source[st]} |"
        for st in ("active_directory", "edr", "firewall", "vpn")
    )
    severity_rows = "\n".join(
        f"| `{sev}` | {by_severity.get(sev, 0)} |"
        for sev in ("critical", "high", "medium", "low", "info")
    )

    readme = f"""# SentinelX Reproducible Datasets

This directory provides reproducible, versioned datasets supporting **SentinelX** (Multi-Source SOC Correlation Platform & Scientific Explainable AI Engine). All records are synthetic and sanitized for academic, benchmarking, and demonstration purposes (zero real credentials or PII).

---

## 1. SOC Multi-Source Telemetry Dataset (`datasets/`)

Generated deterministically from SentinelX's real normalization pipeline (`backend/app/services/normalization.py`) and scenario simulator (`backend/app/services/simulator.py`).

### Artifacts

| File | Format | Records | Description |
| --- | --- | ---: | --- |
| `datasets/soc_telemetry_events.csv` | CSV (UTF-8) | {len(events)} | Flattened normalized multi-source security events across {NUM_WAVES} deterministic waves. |
| `datasets/soc_telemetry_events.json` | JSON (UTF-8) | {len(events)} | Structured dataset metadata + normalized events with original `raw_payload`. |
| `datasets/soc_iocs.csv` | CSV (UTF-8) | {len(iocs)} | Active Indicators of Compromise (IPs, C2 domains, SHA-256 hashes) for enrichment & correlation scoring. |

### Distribution by Scenario

| Scenario | Events | Operational Role |
| --- | ---: | --- |
{scenario_rows}

### Distribution by Telemetry Source

| Source Type | Events |
| --- | ---: |
{source_rows}

### Distribution by Normalized Severity

| Severity | Events |
| --- | ---: |
{severity_rows}

- **IoC-Matched Events:** `{ioc_hits} / {len(events)}` ({ioc_hits / len(events) * 100:.1f}%)
- **Reference UTC Window:** `2026-04-01T00:00:00Z` to `2026-04-01T21:41:05Z` ({NUM_WAVES} waves spaced every 4 hours)

### Key Columns (`soc_telemetry_events.csv`)

`event_uid`, `wave`, `scenario`, `is_malicious_scenario`, `source_type`, `source_name`, `vendor`, `external_id`, `occurred_at`, `event_type`, `category`, `severity`, `src_ip`, `dst_ip`, `src_port`, `dst_port`, `username`, `hostname`, `country`, `action`, `outcome`, `ioc_match`, `message`.

### Reproduction Command

```bash
python backend/scripts/export_datasets.py
```

Running this script does not require a running PostgreSQL instance and regenerates byte-for-byte deterministic output.

---

## 2. CyberVision-SentinelX Visual Threat Dataset (`ai_engine/data/`)

Located in `ai_engine/data/`, this curated visual cybersecurity dataset powers SentinelX's **Scientific & Explainable AI Engine** (Streamlit Phases 0–7, PyTorch Nested CV 5×3, Optuna TPE, Grad-CAM++, and Conformal Prediction).

### Specification Summary

| Property | Value |
| --- | --- |
| **Directory** | `ai_engine/data/` (`metadata.csv`, `raw/images/*.png`, `raw/masks/*.png`) |
| **Total Samples** | `240` RGB byteplot/telemetry images (`64×64×3` PNG) + `240` binary ground-truth anomaly masks (`64×64` PNG) |
| **Classes (4 balanced × 60)** | `Normal_Benigno`, `Escaneo_Reconocimiento`, `Malware_EDR_Byteplot`, `Exfiltracion_APT_Multifuente` |
| **Independent Campaign Groups** | `40` disjoint groups (`GRP-001` .. `GRP-040`, 10 per class) |
| **Official Stratified Group Split** | `Desarrollo (70 %) = 168`, `Validacion (15 %) = 36`, `Prueba (15 %) = 36` (`0` group leakage verified) |
| **Experimental Seed** | `SEED = 42` |
| **Architectures Evaluated** | `CyberCNN_Attention`, `ResNet_CyberLite`, `ViT_Hybrid_PatchAttention` |

### Reproduction Command

```bash
python ai_engine/scripts/run_pipeline.py
```
"""
    (out_dir / "README.md").write_text(readme, encoding="utf-8")


def export_all(out_dir: Path | None = None) -> dict[str, Any]:
    """Export CSV, JSON, IoCs CSV, and README dataset card."""
    target_dir = out_dir or (REPO_ROOT / "datasets")
    target_dir.mkdir(parents=True, exist_ok=True)

    iocs = build_ioc_catalog()
    events = generate_normalized_events(iocs)

    # 1. Write soc_telemetry_events.csv
    csv_fields = [
        "event_uid",
        "wave",
        "scenario",
        "is_malicious_scenario",
        "source_type",
        "source_name",
        "vendor",
        "external_id",
        "occurred_at",
        "event_type",
        "category",
        "severity",
        "src_ip",
        "dst_ip",
        "src_port",
        "dst_port",
        "username",
        "hostname",
        "country",
        "action",
        "outcome",
        "ioc_match",
        "message",
    ]
    csv_path = target_dir / "soc_telemetry_events.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=csv_fields)
        writer.writeheader()
        for ev in events:
            writer.writerow({k: ev[k] for k in csv_fields})

    # 2. Write soc_telemetry_events.json
    json_path = target_dir / "soc_telemetry_events.json"
    json_payload = {
        "dataset_name": "SentinelX SOC Multi-Source Telemetry Dataset",
        "version": "1.0.0",
        "generated_deterministically": True,
        "reference_window_start_utc": BASE_REFERENCE_UTC.isoformat(),
        "waves": NUM_WAVES,
        "scenarios": list(SCENARIOS),
        "total_events": len(events),
        "total_iocs": len(iocs),
        "events": events,
    }
    json_path.write_text(json.dumps(json_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 3. Write soc_iocs.csv
    ioc_fields = ["ioc_id", "ioc_type", "value", "severity", "source", "is_active", "description"]
    ioc_path = target_dir / "soc_iocs.csv"
    with ioc_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=ioc_fields)
        writer.writeheader()
        for item in iocs:
            writer.writerow(item)

    # 4. Write datasets/README.md
    write_dataset_readme(target_dir, events, iocs)

    return {
        "output_dir": str(target_dir),
        "events_exported": len(events),
        "iocs_exported": len(iocs),
    }


def main() -> int:
    summary = export_all()
    print(f"[export_datasets] Completed successfully: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
