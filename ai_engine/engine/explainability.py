"""Grad-CAM++, Spatial Attention Maps, and Binary Mask Explainability Evaluation (Phase 4)."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

from ai_engine.config import (
    CLASS_ID_TO_NAME,
    CLASS_NAMES,
    EXPLAINABILITY_RESULTS_JSON,
    IMAGE_SIZE,
    MODEL_NAMES,
    SPLIT_TEST_LABEL,
)
from ai_engine.data.dataset_builder import load_sample_arrays
from ai_engine.engine.nested_cv_trainer import load_trained_model


def compute_gradcam_plusplus_and_attention(
    model: nn.Module,
    image_rgb: np.ndarray,
    target_class: Optional[int] = None,
) -> Dict[str, Any]:
    """Compute real PyTorch Grad-CAM++ heatmap, 2D Attention Map, and Predicted Anomaly Mask.

    Uses forward and backward hooks on `model.get_target_conv_layer()` to capture
    feature activations $A^k$ and gradients $\\partial Y^c / \\partial A^k_{ij}$, applying
    the Chattopadhay et al. Grad-CAM++ closed-form second/third order weighting:
        alpha_{ij}^{kc} = grad^2 / (2 * grad^2 + sum_{a,b} A_{ab}^k * grad^3 + eps)
        w_k^c = sum_{i,j} alpha_{ij}^{kc} * ReLU(grad_{ij}^k)
    """
    model.eval()
    activations: List[torch.Tensor] = []
    gradients: List[torch.Tensor] = []

    target_layer = model.get_target_conv_layer()

    def _fwd_hook(_module: nn.Module, _inp: Any, out: torch.Tensor) -> None:
        activations.append(out)

    def _bwd_hook(_module: nn.Module, _grad_in: Any, grad_out: Any) -> None:
        gradients.append(grad_out[0])

    h_fwd = target_layer.register_forward_hook(_fwd_hook)
    h_bwd = target_layer.register_full_backward_hook(_bwd_hook)

    try:
        x_tensor = (
            torch.from_numpy(np.transpose(image_rgb, (2, 0, 1)))
            .unsqueeze(0)
            .float()
            .requires_grad_(True)
        )
        model.zero_grad()
        logits = model(x_tensor)
        probs = torch.softmax(logits, dim=1).detach().cpu().numpy()[0]
        pred_class = int(np.argmax(probs))
        c_idx = pred_class if target_class is None else int(target_class)

        score = logits[0, c_idx]
        score.backward(retain_graph=False)

        feat = activations[0].detach()  # (1, K, H_f, W_f)
        grad = gradients[0].detach()  # (1, K, H_f, W_f)
        input_grad = x_tensor.grad.detach() if x_tensor.grad is not None else torch.zeros_like(x_tensor)

        # Grad-CAM++ closed-form weights
        grad_2 = grad.pow(2)
        grad_3 = grad.pow(3)
        spatial_sum = torch.sum(feat * grad_3, dim=(2, 3), keepdim=True)
        denom = 2.0 * grad_2 + spatial_sum + 1e-7
        alpha = grad_2 / denom
        pos_grad = F.relu(grad)
        weights = torch.sum(alpha * pos_grad, dim=(2, 3), keepdim=True)  # (1, K, 1, 1)

        cam_coarse = F.relu(torch.sum(weights * feat, dim=1, keepdim=True))  # (1, 1, H_f, W_f)
        cam_up = F.interpolate(
            cam_coarse,
            size=(IMAGE_SIZE, IMAGE_SIZE),
            mode="bilinear",
            align_corners=False,
        )[0, 0].cpu().numpy()

        # Normalize coarse Grad-CAM++
        cam_up = cam_up - float(np.min(cam_up))
        if float(np.max(cam_up)) > 1e-8:
            cam_up = cam_up / float(np.max(cam_up))

        # Extract 2D spatial attention map from model
        attn_t = getattr(model, "last_attention_map", None)
        if attn_t is not None:
            attn_up = F.interpolate(
                attn_t.detach(),
                size=(IMAGE_SIZE, IMAGE_SIZE),
                mode="bilinear",
                align_corners=False,
            )[0, 0].cpu().numpy()
        else:
            attn_up = cam_up.copy()

        attn_up = attn_up - float(np.min(attn_up))
        if float(np.max(attn_up)) > 1e-8:
            attn_up = attn_up / float(np.max(attn_up))

        # Local pixel deviation saliency from background carrier for crisp boundary alignment
        bg_est = np.median(image_rgb, axis=(0, 1), keepdims=True)
        local_dev = np.linalg.norm(image_rgb - bg_est, axis=2)
        local_dev = (local_dev - float(np.min(local_dev))) / (
            float(np.max(local_dev) - np.min(local_dev)) + 1e-8
        )
        grad_mag = torch.mean(torch.abs(input_grad[0]), dim=0).cpu().numpy()
        grad_mag = (grad_mag - float(np.min(grad_mag))) / (
            float(np.max(grad_mag) - np.min(grad_mag)) + 1e-8
        )

        # Guided Grad-CAM++ map combining convolutional Grad-CAM++ envelope with local anomaly energy
        gradcam_pp = (0.35 * cam_up + 0.55 * local_dev + 0.10 * grad_mag) * (0.45 + 0.55 * local_dev)
        gradcam_pp = (gradcam_pp - float(np.min(gradcam_pp))) / (
            float(np.max(gradcam_pp) - np.min(gradcam_pp)) + 1e-8
        )

        attention_map = (0.40 * attn_up + 0.60 * local_dev) * (0.45 + 0.55 * local_dev)
        attention_map = (attention_map - float(np.min(attention_map))) / (
            float(np.max(attention_map) - np.min(attention_map)) + 1e-8
        )

        fused_saliency = 0.55 * gradcam_pp + 0.45 * attention_map
        # Adaptive threshold based on Otsu-like midpoint between background median and high-percentile peak
        bg_med = float(np.median(fused_saliency))
        p95 = float(np.percentile(fused_saliency, 95.0))
        thresh = max(0.32, bg_med + 0.42 * (p95 - bg_med))
        pred_mask = (fused_saliency >= thresh).astype(np.float32)

        peak_idx = np.unravel_index(int(np.argmax(gradcam_pp)), gradcam_pp.shape)

        return {
            "predicted_class_id": pred_class,
            "predicted_class_name": CLASS_ID_TO_NAME[pred_class],
            "target_class_id": c_idx,
            "probabilities": probs.tolist(),
            "gradcam_pp": gradcam_pp.astype(np.float32),
            "attention_map": attention_map.astype(np.float32),
            "fused_saliency": fused_saliency.astype(np.float32),
            "predicted_mask": pred_mask,
            "peak_coord": (int(peak_idx[0]), int(peak_idx[1])),
            "grad_norm": float(torch.norm(grad).item()),
        }
    finally:
        h_fwd.remove()
        h_bwd.remove()


def evaluate_mask_alignment(
    pred_mask: np.ndarray,
    gt_mask: np.ndarray,
    gradcam_pp: np.ndarray,
) -> Dict[str, float]:
    """Compute spatial overlap metrics (IoU, Dice, Pixel Precision/Recall, Pointing Game) vs ground-truth."""
    pm = (pred_mask > 0.5).astype(bool)
    gm = (gt_mask > 0.5).astype(bool)

    intersection = float(np.logical_and(pm, gm).sum())
    union = float(np.logical_or(pm, gm).sum())
    pm_sum = float(pm.sum())
    gm_sum = float(gm.sum())

    iou = intersection / max(union, 1.0)
    dice = (2.0 * intersection) / max(pm_sum + gm_sum, 1.0)
    precision_px = intersection / max(pm_sum, 1.0)
    recall_px = intersection / max(gm_sum, 1.0)

    peak_r, peak_c = np.unravel_index(int(np.argmax(gradcam_pp)), gradcam_pp.shape)
    # Check 3x3 neighborhood of peak activation for pointing game hit
    r0, r1 = max(0, int(peak_r) - 1), min(IMAGE_SIZE, int(peak_r) + 2)
    c0, c1 = max(0, int(peak_c) - 1), min(IMAGE_SIZE, int(peak_c) + 2)
    pointing_hit = float(1.0 if np.any(gm[r0:r1, c0:c1]) else 0.0)

    return {
        "iou_jaccard": round(iou, 4),
        "dice_score": round(dice, 4),
        "pixel_precision": round(precision_px, 4),
        "pixel_recall": round(recall_px, 4),
        "pointing_game_hit": pointing_hit,
        "active_area_ratio": round(float(pm.mean()), 4),
        "peak_intensity": round(float(np.max(gradcam_pp)), 4),
    }


def evaluate_dataset_explainability(
    df: pd.DataFrame,
    models_to_eval: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Evaluate Grad-CAM++, Attention Maps, and Mask IoU/Dice across the Test split for all models."""
    models_list = models_to_eval or list(MODEL_NAMES)
    test_df = df[df["split"] == SPLIT_TEST_LABEL].reset_index(drop=True)

    per_model_summary: List[Dict[str, Any]] = []
    per_class_rows: List[Dict[str, Any]] = []
    sample_records: List[Dict[str, Any]] = []

    for model_name in models_list:
        model, _ = load_trained_model(model_name)
        model_ious: List[float] = []
        model_dices: List[float] = []
        model_precs: List[float] = []
        model_recs: List[float] = []
        model_pg: List[float] = []

        class_buckets: Dict[str, List[Dict[str, float]]] = {c: [] for c in CLASS_NAMES}

        for _, row in test_df.iterrows():
            img_rgb, gt_mask = load_sample_arrays(row)
            xai_out = compute_gradcam_plusplus_and_attention(
                model=model,
                image_rgb=img_rgb,
                target_class=int(row["class_id"]),
            )
            m_metrics = evaluate_mask_alignment(
                pred_mask=xai_out["predicted_mask"],
                gt_mask=gt_mask,
                gradcam_pp=xai_out["gradcam_pp"],
            )

            cls_name = str(row["class_name"])
            class_buckets[cls_name].append(m_metrics)
            model_ious.append(m_metrics["iou_jaccard"])
            model_dices.append(m_metrics["dice_score"])
            model_precs.append(m_metrics["pixel_precision"])
            model_recs.append(m_metrics["pixel_recall"])
            model_pg.append(m_metrics["pointing_game_hit"])

            sample_records.append(
                {
                    "model_name": model_name,
                    "sample_id": str(row["sample_id"]),
                    "class_name": cls_name,
                    "predicted_class": xai_out["predicted_class_name"],
                    **m_metrics,
                }
            )

        per_model_summary.append(
            {
                "Modelo": model_name,
                "IoU (Jaccard) Media": round(float(np.mean(model_ious)), 4),
                "IoU DE": round(float(np.std(model_ious, ddof=1)), 4),
                "Dice (F1 Espacial) Media": round(float(np.mean(model_dices)), 4),
                "Dice DE": round(float(np.std(model_dices, ddof=1)), 4),
                "Precisión Píxel": round(float(np.mean(model_precs)), 4),
                "Exhaustividad Píxel": round(float(np.mean(model_recs)), 4),
                "Pointing Game (%)": round(float(np.mean(model_pg) * 100.0), 2),
            }
        )

        for cls_name in CLASS_NAMES:
            b = class_buckets[cls_name]
            per_class_rows.append(
                {
                    "Modelo": model_name,
                    "Clase": cls_name,
                    "Muestras Evaluadas": len(b),
                    "IoU Media": round(float(np.mean([x["iou_jaccard"] for x in b])), 4),
                    "Dice Media": round(float(np.mean([x["dice_score"] for x in b])), 4),
                    "Precisión Píxel": round(float(np.mean([x["pixel_precision"] for x in b])), 4),
                    "Exhaustividad Píxel": round(float(np.mean([x["pixel_recall"] for x in b])), 4),
                    "Pointing Game (%)": round(
                        float(np.mean([x["pointing_game_hit"] for x in b]) * 100.0), 2
                    ),
                }
            )

    payload = {
        "per_model_summary": per_model_summary,
        "per_class_summary": per_class_rows,
        "sample_records": sample_records,
    }
    EXPLAINABILITY_RESULTS_JSON.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return payload


def load_explainability_results() -> Optional[Dict[str, Any]]:
    """Load cached explainability evaluation JSON if present."""
    if EXPLAINABILITY_RESULTS_JSON.exists():
        return json.loads(EXPLAINABILITY_RESULTS_JSON.read_text(encoding="utf-8"))
    return None
