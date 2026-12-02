# SentinelX Reproducible Datasets

This directory provides reproducible, versioned datasets supporting **SentinelX** (Multi-Source SOC Correlation Platform & Scientific Explainable AI Engine). All records are synthetic and sanitized for academic, benchmarking, and demonstration purposes (zero real credentials or PII).

---

## 1. SOC Multi-Source Telemetry Dataset (`datasets/`)

Generated deterministically from SentinelX's real normalization pipeline (`backend/app/services/normalization.py`) and scenario simulator (`backend/app/services/simulator.py`).

### Artifacts

| File | Format | Records | Description |
| --- | --- | ---: | --- |
| `datasets/soc_telemetry_events.csv` | CSV (UTF-8) | 174 | Flattened normalized multi-source security events across 6 deterministic waves. |
| `datasets/soc_telemetry_events.json` | JSON (UTF-8) | 174 | Structured dataset metadata + normalized events with original `raw_payload`. |
| `datasets/soc_iocs.csv` | CSV (UTF-8) | 8 | Active Indicators of Compromise (IPs, C2 domains, SHA-256 hashes) for enrichment & correlation scoring. |

### Distribution by Scenario

| Scenario | Events | Operational Role |
| --- | ---: | --- |
| `campaign` | 48 | Malicious / Correlatable |
| `bruteforce_vpn` | 30 | Malicious / Correlatable |
| `recon` | 24 | Malicious / Correlatable |
| `lateral_movement` | 30 | Malicious / Correlatable |
| `noise` | 42 | Benign / Disjoint Baseline |

### Distribution by Telemetry Source

| Source Type | Events |
| --- | ---: |
| `active_directory` | 66 |
| `edr` | 24 |
| `firewall` | 36 |
| `vpn` | 48 |

### Distribution by Normalized Severity

| Severity | Events |
| --- | ---: |
| `critical` | 6 |
| `high` | 30 |
| `medium` | 12 |
| `low` | 90 |
| `info` | 36 |

- **IoC-Matched Events:** `96 / 174` (55.2%)
- **Reference UTC Window:** `2026-04-01T00:00:00Z` to `2026-04-01T21:41:05Z` (6 waves spaced every 4 hours)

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
