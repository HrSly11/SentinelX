"""Public-benchmark-inspired Cybersecurity Byteplot & Spectrogram Image Dataset Builder (Phase 1).

Generates and manages the `Malimg / CyberVision-SentinelX` dataset:
- 240 RGB 64x64 PNG images (`ai_engine/data/raw/images/sample_XXXX.png`)
- 240 single-channel 64x64 binary ground-truth masks (`ai_engine/data/raw/masks/mask_XXXX.png`)
- `ai_engine/data/metadata.csv` with 40 disjoint campaign groups (`GRP-001`..`GRP-040`)
  and exact `70% Desarrollo / 15% Validación / 15% Prueba` stratified group splits.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from PIL import Image
from scipy import stats
from sklearn.model_selection import StratifiedGroupKFold
import torch
from torch.utils.data import Dataset

from ai_engine.config import (
    CLASS_CATALOG,
    CLASS_ID_TO_NAME,
    CLASS_NAMES,
    IMAGE_SIZE,
    METADATA_CSV_PATH,
    RAW_IMAGES_DIR,
    RAW_MASKS_DIR,
    SEED,
    SPLIT_DEV_LABEL,
    SPLIT_TEST_LABEL,
    SPLIT_VAL_LABEL,
    ensure_directories,
)


def _compute_shannon_entropy(gray_uint8: np.ndarray) -> float:
    """Compute discrete Shannon entropy (in bits/byte, range 0..8) from a 2D uint8 array."""
    hist, _ = np.histogram(gray_uint8.ravel(), bins=64, range=(0, 256), density=False)
    probs = hist / float(hist.sum() + 1e-12)
    probs = probs[probs > 0]
    entropy_64 = float(-np.sum(probs * np.log2(probs)))
    # Scale from 6-bit (64 bins) to 8-bit equivalent byte entropy
    return round(min(7.99, entropy_64 * (8.0 / 6.0)), 4)


def _synthesize_sample_and_mask(
    class_id: int,
    group_idx: int,
    member_idx: int,
    rng: np.random.Generator,
) -> Tuple[np.ndarray, np.ndarray]:
    """Synthesize a 64x64x3 uint8 cybersecurity byteplot/spectrogram image and 64x64 uint8 mask."""
    h, w = IMAGE_SIZE, IMAGE_SIZE
    yy, xx = np.meshgrid(np.linspace(0, 1, h), np.linspace(0, 1, w), indexing="ij")

    # Campaign-consistent phase and position offsets (so samples in same group share campaign signature)
    group_rng = np.random.default_rng(SEED + class_id * 1000 + group_idx * 37)
    campaign_shift_y = float(group_rng.uniform(-0.10, 0.10))
    campaign_shift_x = float(group_rng.uniform(-0.10, 0.10))
    campaign_freq = float(group_rng.uniform(3.5, 6.5))

    # Sample-level jitter
    jitter_y = float(rng.uniform(-0.04, 0.04))
    jitter_x = float(rng.uniform(-0.04, 0.04))
    cy = np.clip(0.5 + campaign_shift_y + jitter_y, 0.22, 0.78)
    cx = np.clip(0.5 + campaign_shift_x + jitter_x, 0.22, 0.78)

    img = np.zeros((h, w, 3), dtype=np.float32)
    mask = np.zeros((h, w), dtype=np.uint8)

    # Shared background harmonic carrier + sensor noise (uniform across image around 0.16)
    bg_wave = 0.16 + 0.04 * np.sin(2.0 * np.pi * campaign_freq * yy) * np.cos(2.0 * np.pi * 2.0 * xx)
    for ch in range(3):
        img[:, :, ch] = bg_wave + rng.normal(0.0, 0.035, size=(h, w))

    # Determine if this sample is a hard boundary case (~12% of samples have cross-class attenuation)
    is_boundary_case = (member_idx == 5) and (group_idx in (1, 4, 6, 8))

    if class_id == 0:
        # Class 0: Benigno_Operativo - localized structured maintenance header burst inside mask
        bh = int(rng.integers(12, 19))
        bw = int(rng.integers(16, 25))
        r0 = int(np.clip(cy * h - bh // 2, 5, h - bh - 5))
        c0 = int(np.clip(cx * w - bw // 2, 5, w - bw - 5))
        r1, c1 = r0 + bh, c0 + bw
        mask[r0:r1, c0:c1] = 255

        # Inside mask: clean cyan/blue harmonic pulse
        pulse_amp = 0.34 if is_boundary_case else 0.56
        img[r0:r1, c0:c1, 0] += 0.10 if not is_boundary_case else 0.42
        img[r0:r1, c0:c1, 1] += pulse_amp
        img[r0:r1, c0:c1, 2] += pulse_amp + 0.12

    elif class_id == 1:
        # Class 1: FuerzaBruta_VPN_AD - horizontal high-frequency burst band inside mask (T1110)
        band_half = int(rng.integers(7, 12))
        center_row = int(np.clip(cy * h, 14, h - 16))
        r0, r1 = max(3, center_row - band_half), min(h - 3, center_row + band_half)
        c0 = int(np.clip((cx - float(rng.uniform(0.26, 0.36))) * w, 4, 18))
        c1 = int(np.clip((cx + float(rng.uniform(0.26, 0.36))) * w, w - 18, w - 4))
        mask[r0:r1, c0:c1] = 255

        stripe_amp = 0.44 if is_boundary_case else float(rng.uniform(0.68, 0.86))
        img[r0:r1, c0:c1, 0] += stripe_amp
        img[r0:r1, c0:c1, 1] += stripe_amp * (0.65 if not is_boundary_case else 0.35)
        img[r0:r1, c0:c1, 2] += 0.08 if not is_boundary_case else 0.45

    elif class_id == 2:
        # Class 2: Malware_EDR_Byteplot - high-entropy packed payload block inside mask (T1027/T1059)
        bh = int(rng.integers(20, 28))
        bw = int(rng.integers(20, 28))
        r0 = int(np.clip(cy * h - bh // 2, 5, h - bh - 5))
        c0 = int(np.clip(cx * w - bw // 2, 5, w - bw - 5))
        r1, c1 = r0 + bh, c0 + bw
        mask[r0:r1, c0:c1] = 255

        # High-entropy encrypted byte texture strictly localized inside [r0:r1, c0:c1]
        packed_block = rng.uniform(0.48, 0.99, size=(bh, bw, 3)).astype(np.float32)
        grid_mod = ((np.indices((bh, bw)).sum(axis=0) % 2) * 0.20).astype(np.float32)
        packed_block[:, :, 0] = np.clip(packed_block[:, :, 0] + grid_mod, 0.45, 1.0)
        packed_block[:, :, 1] = np.clip(packed_block[:, :, 1] * 0.92, 0.40, 1.0)
        packed_block[:, :, 2] = np.clip(packed_block[:, :, 2] * (0.45 if not is_boundary_case else 0.85), 0.25, 1.0)
        img[r0:r1, c0:c1, :] = packed_block

    else:
        # Class 3: Exfiltracion_APT_Multifuente - diagonal cross-source C2 corridor inside mask (T1048)
        slope = 1.0 if (group_idx % 2 == 0) else -1.0
        corridor_w = float(rng.uniform(0.105, 0.145))
        if slope > 0:
            dist_diag = np.abs((yy - cy) - (xx - cx))
        else:
            dist_diag = np.abs((yy - cy) + (xx - cx))

        box_window = (np.abs(yy - cy) < 0.34) & (np.abs(xx - cx) < 0.34)
        corridor = (dist_diag < corridor_w) & box_window
        node1 = ((yy - (cy - 0.13)) ** 2 + (xx - (cx - 0.13 * slope)) ** 2) < 0.018
        node2 = ((yy - (cy + 0.13)) ** 2 + (xx - (cx + 0.13 * slope)) ** 2) < 0.018
        active = corridor | node1 | node2
        mask[active] = 255

        amp_apt = 0.46 if is_boundary_case else 0.72
        img[active, 0] += amp_apt
        img[active, 1] += 0.18 if not is_boundary_case else 0.46
        img[active, 2] += amp_apt + 0.08
        img[node1 | node2, :] = np.array([0.96, 0.70, 0.98], dtype=np.float32)

    # Add realistic spectral noise
    img += rng.normal(0.0, 0.045, size=(h, w, 3)).astype(np.float32)
    img_uint8 = np.clip(img * 255.0, 0, 255).astype(np.uint8)
    return img_uint8, mask


def build_or_load_dataset(force_rebuild: bool = False) -> pd.DataFrame:
    """Build or load the 240-sample cybersecurity image dataset and metadata table."""
    ensure_directories()

    if (
        not force_rebuild
        and METADATA_CSV_PATH.exists()
        and len(list(RAW_IMAGES_DIR.glob("*.png"))) >= 240
        and len(list(RAW_MASKS_DIR.glob("*.png"))) >= 240
    ):
        df = pd.read_csv(METADATA_CSV_PATH)
        if len(df) == 240:
            return df

    rng = np.random.default_rng(SEED)
    records: List[Dict[str, Any]] = []

    # Per class (60 samples across 10 disjoint campaign groups):
    # - Groups 0..6 (7 groups x 6 samples = 42 samples) -> Desarrollo (70 %)
    # - Group 7 (1 group x 9 samples = 9 samples) -> Validación (15 %)
    # - Groups 8..9 (2 groups: 5 + 4 = 9 samples) -> Prueba (15 %)
    group_specs_per_class = [
        (0, 6, SPLIT_DEV_LABEL),
        (1, 6, SPLIT_DEV_LABEL),
        (2, 6, SPLIT_DEV_LABEL),
        (3, 6, SPLIT_DEV_LABEL),
        (4, 6, SPLIT_DEV_LABEL),
        (5, 6, SPLIT_DEV_LABEL),
        (6, 6, SPLIT_DEV_LABEL),
        (7, 9, SPLIT_VAL_LABEL),
        (8, 5, SPLIT_TEST_LABEL),
        (9, 4, SPLIT_TEST_LABEL),
    ]

    sample_counter = 1
    for class_info in CLASS_CATALOG:
        class_id = int(class_info["class_id"])
        class_name = str(class_info["class_name"])
        source_modality = str(class_info["source_modality"])
        mitre_tech = str(class_info["mitre_technique"])
        base_sev = float(class_info["base_severity"])

        for local_grp_idx, count_in_grp, split_label in group_specs_per_class:
            global_grp_num = class_id * 10 + local_grp_idx + 1
            group_id = f"GRP-{global_grp_num:03d}"

            for member_idx in range(count_in_grp):
                sample_id = f"SX-IMG-{sample_counter:04d}"
                img_filename = f"sample_{sample_counter:04d}.png"
                mask_filename = f"mask_{sample_counter:04d}.png"

                img_arr, mask_arr = _synthesize_sample_and_mask(
                    class_id=class_id,
                    group_idx=local_grp_idx,
                    member_idx=member_idx,
                    rng=rng,
                )

                img_path = RAW_IMAGES_DIR / img_filename
                mask_path = RAW_MASKS_DIR / mask_filename
                Image.fromarray(img_arr, mode="RGB").save(img_path)
                Image.fromarray(mask_arr, mode="L").save(mask_path)

                gray = np.mean(img_arr, axis=2).astype(np.uint8)
                shannon_ent = _compute_shannon_entropy(gray)
                byte_density = round(float(np.mean(gray > 140)), 4)
                mean_intensity = round(float(np.mean(img_arr) / 255.0), 4)
                std_intensity = round(float(np.std(img_arr) / 255.0), 4)
                mask_area_ratio = round(float(np.mean(mask_arr > 127)), 4)
                ioc_matched = bool(class_id > 0 and (member_idx % 3 != 2))

                records.append(
                    {
                        "sample_id": sample_id,
                        "filename": img_filename,
                        "mask_filename": mask_filename,
                        "class_name": class_name,
                        "class_id": class_id,
                        "group_id": group_id,
                        "source_modality": source_modality,
                        "split": split_label,
                        "shannon_entropy": shannon_ent,
                        "byte_density": byte_density,
                        "mean_intensity": mean_intensity,
                        "std_intensity": std_intensity,
                        "mask_area_ratio": mask_area_ratio,
                        "ioc_matched": ioc_matched,
                        "mitre_technique": mitre_tech,
                        "base_severity": base_sev,
                    }
                )
                sample_counter += 1

    df = pd.DataFrame(records)
    df.to_csv(METADATA_CSV_PATH, index=False, encoding="utf-8")
    return df


def load_sample_arrays(row: pd.Series | Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray]:
    """Load RGB image array (64, 64, 3) float32 [0..1] and binary mask (64, 64) float32 {0, 1}."""
    img_path = RAW_IMAGES_DIR / str(row["filename"])
    mask_path = RAW_MASKS_DIR / str(row["mask_filename"])
    with Image.open(img_path) as im:
        img_rgb = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0
    with Image.open(mask_path) as mk:
        mask_bin = (np.asarray(mk.convert("L"), dtype=np.float32) > 127.0).astype(np.float32)
    return img_rgb, mask_bin


def save_uploaded_custom_image(
    pil_image: Image.Image,
    class_name: str = "Malware_EDR_Byteplot",
    source_modality: str = "edr",
) -> Dict[str, Any]:
    """Process an uploaded PIL image into 64x64 format and compute its visual telemetry."""
    rgb_64 = pil_image.convert("RGB").resize((IMAGE_SIZE, IMAGE_SIZE), Image.Resampling.BILINEAR)
    arr = np.asarray(rgb_64, dtype=np.uint8)
    gray = np.mean(arr, axis=2).astype(np.uint8)
    p75 = np.percentile(gray, 75)
    synth_mask = np.where(gray >= p75, 255, 0).astype(np.uint8)

    return {
        "image_uint8": arr,
        "image_float": arr.astype(np.float32) / 255.0,
        "mask_float": (synth_mask > 127).astype(np.float32),
        "class_name": class_name,
        "source_modality": source_modality,
        "shannon_entropy": _compute_shannon_entropy(gray),
        "byte_density": round(float(np.mean(gray > 140)), 4),
        "mean_intensity": round(float(np.mean(arr) / 255.0), 4),
        "std_intensity": round(float(np.std(arr) / 255.0), 4),
        "mask_area_ratio": round(float(np.mean(synth_mask > 127)), 4),
    }


def validate_group_integrity(df: pd.DataFrame) -> Dict[str, Any]:
    """Verify zero group leakage across splits and across 5-fold StratifiedGroupKFold."""
    dev_groups = set(df.loc[df["split"] == SPLIT_DEV_LABEL, "group_id"])
    val_groups = set(df.loc[df["split"] == SPLIT_VAL_LABEL, "group_id"])
    test_groups = set(df.loc[df["split"] == SPLIT_TEST_LABEL, "group_id"])

    overlap_dev_val = dev_groups.intersection(val_groups)
    overlap_dev_test = dev_groups.intersection(test_groups)
    overlap_val_test = val_groups.intersection(test_groups)
    total_overlap = len(overlap_dev_val) + len(overlap_dev_test) + len(overlap_val_test)

    # Contingency table: class_name vs split
    contingency = pd.crosstab(df["class_name"], df["split"])[
        [SPLIT_DEV_LABEL, SPLIT_VAL_LABEL, SPLIT_TEST_LABEL]
    ]
    chi2_stat, chi2_p, dof, _ = stats.chi2_contingency(contingency.values)

    # Check 5-fold StratifiedGroupKFold on Desarrollo (70 %)
    dev_df = df[df["split"] == SPLIT_DEV_LABEL].reset_index(drop=True)
    sgkf = StratifiedGroupKFold(n_splits=5)
    fold_summary: List[Dict[str, Any]] = []
    seen_val_groups: set[str] = set()
    cv_group_leakage = 0

    for fold_idx, (tr_idx, va_idx) in enumerate(
        sgkf.split(dev_df, dev_df["class_id"], dev_df["group_id"]), start=1
    ):
        tr_g = set(dev_df.iloc[tr_idx]["group_id"])
        va_g = set(dev_df.iloc[va_idx]["group_id"])
        inter = len(tr_g.intersection(va_g))
        cv_group_leakage += inter
        seen_val_groups.update(va_g)
        fold_summary.append(
            {
                "Fold Externo": f"Fold {fold_idx}",
                "Muestras Train": len(tr_idx),
                "Muestras Val": len(va_idx),
                "Grupos Train": len(tr_g),
                "Grupos Val": len(va_g),
                "Grupos Solapados": inter,
            }
        )

    return {
        "total_samples": int(len(df)),
        "total_groups": int(df["group_id"].nunique()),
        "dev_groups_count": len(dev_groups),
        "val_groups_count": len(val_groups),
        "test_groups_count": len(test_groups),
        "group_overlap_count": int(total_overlap),
        "cv_group_leakage_count": int(cv_group_leakage),
        "chi2_homogeneity_stat": round(float(chi2_stat), 6),
        "chi2_homogeneity_pvalue": round(float(chi2_p), 6),
        "degrees_of_freedom": int(dof),
        "split_contingency_df": contingency.reindex(CLASS_NAMES),
        "fold_group_df": pd.DataFrame(fold_summary),
        "is_valid": bool(total_overlap == 0 and cv_group_leakage == 0),
    }


def compute_descriptive_statistics(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute parametric and non-parametric descriptive statistics per class and omnibus tests."""
    numeric_cols = [
        "shannon_entropy",
        "byte_density",
        "mean_intensity",
        "std_intensity",
        "mask_area_ratio",
    ]
    col_labels = {
        "shannon_entropy": "Entropía de Shannon (bits/byte)",
        "byte_density": "Densidad de Bytes Activos ([0-1])",
        "mean_intensity": "Intensidad Media Normalizada ([0-1])",
        "std_intensity": "Desviación Estándar Espacial ([0-1])",
        "mask_area_ratio": "Proporción de Área de Máscara ([0-1])",
    }

    rows: List[Dict[str, Any]] = []
    omnibus_rows: List[Dict[str, Any]] = []

    for col in numeric_cols:
        class_groups = []
        for cls_name in CLASS_NAMES:
            sub = df.loc[df["class_name"] == cls_name, col].dropna().to_numpy(dtype=float)
            class_groups.append(sub)
            n = len(sub)
            mean_val = float(np.mean(sub))
            sd_val = float(np.std(sub, ddof=1))
            se_val = sd_val / np.sqrt(max(n, 1))
            ci95_low = mean_val - 1.96 * se_val
            ci95_high = mean_val + 1.96 * se_val
            q25, med_val, q75 = np.percentile(sub, [25, 50, 75])
            iqr_val = float(q75 - q25)
            skew_val = float(stats.skew(sub))
            shapiro_stat, shapiro_p = stats.shapiro(sub)

            rows.append(
                {
                    "Variable": col_labels[col],
                    "Clase": cls_name,
                    "N": n,
                    "Media": round(mean_val, 4),
                    "DE": round(sd_val, 4),
                    "IC 95 % Inf": round(ci95_low, 4),
                    "IC 95 % Sup": round(ci95_high, 4),
                    "Mediana": round(float(med_val), 4),
                    "IQR": round(iqr_val, 4),
                    "Mín": round(float(np.min(sub)), 4),
                    "Máx": round(float(np.max(sub)), 4),
                    "Asimetría": round(skew_val, 4),
                    "Shapiro-Wilk p": round(float(shapiro_p), 4),
                }
            )

        f_stat, f_p = stats.f_oneway(*class_groups)
        kw_stat, kw_p = stats.kruskal(*class_groups)
        omnibus_rows.append(
            {
                "Variable": col_labels[col],
                "ANOVA F": round(float(f_stat), 3),
                "ANOVA p-valor": float(f_p),
                "Kruskal-Wallis H": round(float(kw_stat), 3),
                "Kruskal-Wallis p-valor": float(kw_p),
                "Decisión Estadística (alfa=0.05)": (
                    "Diferencia altamente significativa entre clases"
                    if kw_p < 0.05
                    else "Sin diferencia significativa"
                ),
            }
        )

    summary_metrics = {
        "kruskal_entropy_pvalue": float(omnibus_rows[0]["Kruskal-Wallis p-valor"]),
        "benign_entropy_mean": float(
            df.loc[df["class_name"] == "Benigno_Operativo", "shannon_entropy"].mean()
        ),
        "malware_entropy_mean": float(
            df.loc[df["class_name"] == "Malware_EDR_Byteplot", "shannon_entropy"].mean()
        ),
        "apt_mask_area_mean": float(
            df.loc[df["class_name"] == "Exfiltracion_APT_Multifuente", "mask_area_ratio"].mean()
        ),
    }

    return {
        "descriptive_df": pd.DataFrame(rows),
        "omnibus_df": pd.DataFrame(omnibus_rows),
        "summary_metrics": summary_metrics,
    }


class CyberVisionDataset(Dataset):
    """PyTorch Dataset returning (image_tensor [3,64,64], label_int, mask_tensor [1,64,64], sample_id)."""

    def __init__(self, metadata_df: pd.DataFrame) -> None:
        self.df = metadata_df.reset_index(drop=True)
        self.images: List[torch.Tensor] = []
        self.masks: List[torch.Tensor] = []
        self.labels: List[int] = []
        self.sample_ids: List[str] = []

        for _, row in self.df.iterrows():
            img_rgb, mask_bin = load_sample_arrays(row)
            # HWC -> CHW
            img_t = torch.from_numpy(np.transpose(img_rgb, (2, 0, 1))).float()
            mask_t = torch.from_numpy(mask_bin[None, :, :]).float()
            self.images.append(img_t)
            self.masks.append(mask_t)
            self.labels.append(int(row["class_id"]))
            self.sample_ids.append(str(row["sample_id"]))

    def __len__(self) -> int:
        return len(self.df)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, int, torch.Tensor, str]:
        return self.images[idx], self.labels[idx], self.masks[idx], self.sample_ids[idx]
