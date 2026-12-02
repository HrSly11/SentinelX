"""High-resolution 600 DPI figure generator and PDF / Word (.docx) / Excel (.xlsx) exporter (Phase 5)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any, Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table as RLTable,
    TableStyle,
)

from ai_engine.config import (
    CLASS_NAMES,
    FIGURES_600DPI_DIR,
    OPTUNA_TRIALS_CSV,
    PROMPTS_DOCX_PATH,
    PROMPTS_MD_PATH,
    REPORT_DOCX_PATH,
    REPORT_PDF_PATH,
    REPORT_XLSX_PATH,
    SPLIT_TEST_LABEL,
    ensure_directories,
)
from ai_engine.data.dataset_builder import (
    compute_descriptive_statistics,
    load_sample_arrays,
    validate_group_integrity,
)
from ai_engine.engine.explainability import compute_gradcam_plusplus_and_attention
from ai_engine.engine.nested_cv_trainer import (
    build_split_table_dataframe,
    get_assumed_hyperparameters_table,
    load_trained_model,
)
from ai_engine.engine.stats_and_inference import run_robust_individual_inference
from ai_engine.harness.deepseek_harness import get_default_harness


def _save_figure_600dpi(fig: plt.Figure, out_path: Path) -> Path:
    """Save Matplotlib figure at strict 600 DPI PNG resolution."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=600, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def generate_all_600dpi_figures(
    df: pd.DataFrame,
    training_payload: Dict[str, Any],
    evaluation_payload: Dict[str, Any],
    explainability_payload: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Generate all 7 scientific figures at 600 DPI with Interpretability and Explainability metadata."""
    ensure_directories()
    harness = get_default_harness()
    figures_catalog: List[Dict[str, Any]] = []

    plt.rcParams.update(
        {
            "font.size": 8.5,
            "axes.titlesize": 9.5,
            "axes.labelsize": 8.5,
            "figure.titlesize": 11,
        }
    )

    # --- Figure 1: Phase 1 Dataset Distributions & Group Split Integrity ---
    fig1, axes1 = plt.subplots(1, 3, figsize=(11.5, 3.6))
    palette = ["#2563eb", "#d97706", "#dc2626", "#7c3aed"]

    ent_by_cls = [
        df.loc[df["class_name"] == c, "shannon_entropy"].to_numpy() for c in CLASS_NAMES
    ]
    bp = axes1[0].boxplot(ent_by_cls, patch_artist=True, tick_labels=["Benigno", "F.Bruta", "Malware", "APT"])
    for patch, col in zip(bp["boxes"], palette):
        patch.set_facecolor(col)
        patch.set_alpha(0.75)
    axes1[0].set_title("A) Entropía de Shannon por Clase")
    axes1[0].set_ylabel("Bits / Byte")
    axes1[0].grid(axis="y", linestyle="--", alpha=0.35)

    for c_name, col in zip(CLASS_NAMES, palette):
        sub = df[df["class_name"] == c_name]
        axes1[1].scatter(
            sub["shannon_entropy"],
            sub["mask_area_ratio"],
            label=c_name.split("_")[0],
            color=col,
            alpha=0.72,
            s=18,
        )
    axes1[1].set_title("B) Espacio Entropía vs. Área de Anomalía")
    axes1[1].set_xlabel("Entropía de Shannon (bits/byte)")
    axes1[1].set_ylabel("Proporción de Área de Máscara")
    axes1[1].legend(fontsize=7, loc="best")
    axes1[1].grid(True, linestyle="--", alpha=0.35)

    grp_val = validate_group_integrity(df)
    split_df = grp_val["split_contingency_df"]
    x_pos = np.arange(len(CLASS_NAMES))
    w = 0.25
    for idx, sp_col in enumerate(split_df.columns):
        axes1[2].bar(x_pos + (idx - 1) * w, split_df[sp_col].values, width=w, label=sp_col)
    axes1[2].set_xticks(x_pos)
    axes1[2].set_xticklabels(["Benigno", "F.Bruta", "Malware", "APT"])
    axes1[2].set_title("C) Partición Estratificada (70/15/15) Sin Fuga")
    axes1[2].set_ylabel("Número de Imágenes")
    axes1[2].legend(fontsize=6.5)
    axes1[2].grid(axis="y", linestyle="--", alpha=0.35)

    fig1.suptitle("Figura 1. Distribución Estadística del Dataset Público y Partición por Grupos (600 DPI)", fontweight="bold")
    fig1.tight_layout()
    f1_path = _save_figure_600dpi(fig1, FIGURES_600DPI_DIR / "fig01_dataset_distributions_600dpi.png")
    desc_stats = compute_descriptive_statistics(df)
    f1_narr = harness.generate_interpretation_and_explanation(
        "phase1_descriptive",
        "Figura 1: Distribución del Dataset y Validación de Grupos",
        desc_stats["summary_metrics"],
    )
    figures_catalog.append(
        {
            "figure_id": "FIG-01",
            "phase": "Fase 1: Módulo de Datos",
            "title": "Figura 1. Distribución Estadística del Dataset y Partición Estratificada sin Fuga de Grupos",
            "path": str(f1_path),
            "dpi": 600,
            "interpretabilidad": f1_narr["interpretabilidad"],
            "explicabilidad": f1_narr["explicabilidad"],
        }
    )

    # --- Figure 2: Phase 2 Nested CV (5x3) Outer Folds & Learning Curves ---
    fig2, axes2 = plt.subplots(1, 2, figsize=(10.5, 3.8))
    models_dict = training_payload["models"]
    m_names = list(models_dict.keys())
    colors_m = ["#1d4ed8", "#059669", "#b45309"]

    folds_x = np.arange(1, 6)
    for idx, m_name in enumerate(m_names):
        f1_vals = models_dict[m_name]["outer_cv_aggregated"]["f1_macro"]["fold_values"]
        axes2[0].plot(
            folds_x,
            f1_vals,
            marker="o",
            linewidth=2,
            color=colors_m[idx % len(colors_m)],
            label=f"{m_name} (Media={np.mean(f1_vals):.3f})",
        )
    axes2[0].set_xticks(folds_x)
    axes2[0].set_xticklabels([f"Fold {k}" for k in folds_x])
    axes2[0].set_ylim(0.65, 1.03)
    axes2[0].set_title("A) F1-Macro en los 5 Folds Externos (Nested CV 5x3)")
    axes2[0].set_ylabel("F1-Macro (Evaluación Única en outer_val)")
    axes2[0].legend(fontsize=7.2)
    axes2[0].grid(True, linestyle="--", alpha=0.35)

    best_m = training_payload["best_model_name"]
    curve = models_dict[best_m]["final_learning_curve"]
    ep_x = [c["epoch"] for c in curve]
    axes2[1].plot(ep_x, [c["train_loss"] for c in curve], "--", color="#dc2626", label="Pérdida Train")
    axes2[1].plot(ep_x, [c["val_loss"] for c in curve], "-", color="#991b1b", label="Pérdida Val/Test")
    ax2_twin = axes2[1].twinx()
    ax2_twin.plot(ep_x, [c["train_f1"] for c in curve], "--", color="#2563eb", label="F1 Train")
    ax2_twin.plot(ep_x, [c["val_f1"] for c in curve], "-", color="#1e40af", linewidth=2, label="F1 Val/Test")
    axes2[1].set_title(f"B) Curvas de Convergencia ({best_m})")
    axes2[1].set_xlabel("Época")
    axes2[1].set_ylabel("Cross-Entropy Loss")
    ax2_twin.set_ylabel("F1-Macro")
    axes2[1].grid(True, linestyle="--", alpha=0.35)

    fig2.suptitle("Figura 2. Desempeño en Validación Cruzada Anidada (5 Outer × 3 Inner Folds) y Convergencia (600 DPI)", fontweight="bold")
    fig2.tight_layout()
    f2_path = _save_figure_600dpi(fig2, FIGURES_600DPI_DIR / "fig02_nested_cv_learning_curves_600dpi.png")
    f2_narr = harness.generate_interpretation_and_explanation(
        "phase2_nested_cv",
        "Figura 2: Validación Cruzada Anidada 5x3 y Curvas de Aprendizaje",
        {
            "best_model": best_m,
            "best_outer_f1_mean": models_dict[best_m]["outer_cv_aggregated"]["f1_macro"]["mean"],
            "best_outer_f1_std": models_dict[best_m]["outer_cv_aggregated"]["f1_macro"]["std"],
        },
    )
    figures_catalog.append(
        {
            "figure_id": "FIG-02",
            "phase": "Fase 2: Módulo de Entrenamiento",
            "title": "Figura 2. Resultados de los 5 Folds Externos (Nested CV 5x3) y Curvas de Aprendizaje",
            "path": str(f2_path),
            "dpi": 600,
            "interpretabilidad": f2_narr["interpretabilidad"],
            "explicabilidad": f2_narr["explicabilidad"],
        }
    )

    # --- Figure 3: Phase 3 Confusion Matrix, ROC Curves, and PR Curves ---
    fig3, axes3 = plt.subplots(1, 3, figsize=(11.8, 3.7))
    cm_norm = np.array(models_dict[best_m]["test_metrics"]["confusion_matrix_normalized"])
    im = axes3[0].imshow(cm_norm, cmap="Blues", vmin=0.0, vmax=1.0)
    short_cls = ["Benigno", "F.Bruta", "Malware", "APT"]
    axes3[0].set_xticks(range(4))
    axes3[0].set_yticks(range(4))
    axes3[0].set_xticklabels(short_cls, rotation=25)
    axes3[0].set_yticklabels(short_cls)
    for r in range(4):
        for c in range(4):
            val_txt = f"{cm_norm[r, c] * 100:.1f}%"
            axes3[0].text(
                c,
                r,
                val_txt,
                ha="center",
                va="center",
                color="white" if cm_norm[r, c] > 0.5 else "black",
                fontsize=7.5,
                fontweight="bold",
            )
    axes3[0].set_title(f"A) Matriz de Confusión ({best_m})")
    axes3[0].set_xlabel("Clase Predicha")
    axes3[0].set_ylabel("Clase Real")
    fig3.colorbar(im, ax=axes3[0], fraction=0.046, pad=0.04)

    curves_best = evaluation_payload["curves_by_model"][best_m]
    for idx, c_name in enumerate(CLASS_NAMES):
        rc = curves_best["roc_per_class"][c_name]
        axes3[1].plot(
            rc["fpr"],
            rc["tpr"],
            color=palette[idx],
            linewidth=1.8,
            label=f"{short_cls[idx]} (AUC={rc['auc']:.3f})",
        )
    axes3[1].plot([0, 1], [0, 1], "k--", alpha=0.4)
    axes3[1].set_title("B) Curvas ROC Multiclase (One-vs-Rest)")
    axes3[1].set_xlabel("Tasa de Falsos Positivos (FPR)")
    axes3[1].set_ylabel("Tasa de Verdaderos Positivos (TPR)")
    axes3[1].legend(fontsize=7, loc="lower right")
    axes3[1].grid(True, linestyle="--", alpha=0.35)

    for idx, c_name in enumerate(CLASS_NAMES):
        prc = curves_best["pr_per_class"][c_name]
        axes3[2].plot(
            prc["recall"],
            prc["precision"],
            color=palette[idx],
            linewidth=1.8,
            label=short_cls[idx],
        )
    axes3[2].set_title("C) Curvas Precision-Recall por Clase")
    axes3[2].set_xlabel("Recall (Sensibilidad)")
    axes3[2].set_ylabel("Precision (Valor Predictivo Positivo)")
    axes3[2].legend(fontsize=7, loc="lower left")
    axes3[2].grid(True, linestyle="--", alpha=0.35)

    fig3.suptitle("Figura 3. Matriz de Confusión Normalizada, Curvas ROC y Precision-Recall (600 DPI)", fontweight="bold")
    fig3.tight_layout()
    f3_path = _save_figure_600dpi(fig3, FIGURES_600DPI_DIR / "fig03_confusion_matrices_roc_pr_600dpi.png")
    f3_narr = harness.generate_interpretation_and_explanation(
        "phase3_metrics",
        "Figura 3: Matrices de Confusión y Curvas ROC/PR",
        {
            "best_model": best_m,
            "test_f1_macro": models_dict[best_m]["test_metrics"]["f1_macro"],
            "test_roc_auc": models_dict[best_m]["test_metrics"]["roc_auc_ovr"],
            "test_mcc": models_dict[best_m]["test_metrics"]["mcc"],
        },
    )
    figures_catalog.append(
        {
            "figure_id": "FIG-03",
            "phase": "Fase 3: Módulo de Evaluación",
            "title": "Figura 3. Matriz de Confusión Normalizada y Curvas ROC / Precision-Recall",
            "path": str(f3_path),
            "dpi": 600,
            "interpretabilidad": f3_narr["interpretabilidad"],
            "explicabilidad": f3_narr["explicabilidad"],
        }
    )

    # --- Figure 4: Phase 3 Parametric & Non-Parametric Statistical Tests + Bootstrap CI ---
    fig4, axes4 = plt.subplots(1, 2, figsize=(10.5, 3.6))
    y_pos = np.arange(len(m_names))
    means = [models_dict[m]["outer_cv_aggregated"]["f1_macro"]["mean"] for m in m_names]
    lows = [models_dict[m]["outer_cv_aggregated"]["f1_macro"]["ci95_low"] for m in m_names]
    highs = [models_dict[m]["outer_cv_aggregated"]["f1_macro"]["ci95_high"] for m in m_names]
    err_low = np.maximum(0.0, np.array(means) - np.array(lows))
    err_high = np.maximum(0.0, np.array(highs) - np.array(means))

    axes4[0].errorbar(
        means,
        y_pos,
        xerr=[err_low, err_high],
        fmt="o",
        color="#1d4ed8",
        ecolor="#60a5fa",
        elinewidth=3,
        capsize=5,
    )
    axes4[0].set_yticks(y_pos)
    axes4[0].set_yticklabels(m_names)
    axes4[0].set_xlim(0.70, 1.02)
    axes4[0].set_xlabel("F1-Macro (Media ± IC 95 % en 5 Outer Folds)")
    axes4[0].set_title("A) Intervalos de Confianza al 95 % por Arquitectura")
    axes4[0].grid(True, linestyle="--", alpha=0.35)

    pw_table = evaluation_payload["pairwise_tests_table"]
    labels_pw = [r["Comparación de Modelos"].replace("_Attention", "").replace("_PatchAttention", "") for r in pw_table]
    p_ttest = [r["t-Student p-valor"] for r in pw_table]
    p_wilcox = [r["Wilcoxon p-valor"] for r in pw_table]
    p_mcnemar = [r["McNemar p-valor"] for r in pw_table]

    x_pw = np.arange(len(labels_pw))
    bw = 0.24
    axes4[1].bar(x_pw - bw, p_ttest, width=bw, label="t-Student Pareada", color="#2563eb")
    axes4[1].bar(x_pw, p_wilcox, width=bw, label="Wilcoxon Sign-Rank", color="#059669")
    axes4[1].bar(x_pw + bw, p_mcnemar, width=bw, label="McNemar Exacto", color="#d97706")
    axes4[1].axhline(0.05, color="#dc2626", linestyle="--", linewidth=1.3, label="Umbral alfa = 0.05")
    axes4[1].set_xticks(x_pw)
    axes4[1].set_xticklabels(labels_pw, rotation=12, fontsize=7.5)
    axes4[1].set_ylabel("p-valor")
    axes4[1].set_title("B) Contrastes Estadísticos Pareados (Paramétricos y No Param.)")
    axes4[1].legend(fontsize=7)
    axes4[1].grid(axis="y", linestyle="--", alpha=0.35)

    fig4.suptitle("Figura 4. Intervalos de Confianza y Pruebas Estadísticas Paramétricas/No Paramétricas (600 DPI)", fontweight="bold")
    fig4.tight_layout()
    f4_path = _save_figure_600dpi(fig4, FIGURES_600DPI_DIR / "fig04_statistical_tests_ci_600dpi.png")
    f4_narr = harness.generate_interpretation_and_explanation(
        "phase3_stat_tests",
        "Figura 4: Pruebas Estadísticas e Intervalos de Confianza",
        {
            "friedman_pvalue": evaluation_payload["friedman_test"]["p_value"],
            "shapiro_min_pvalue": min(
                [r["p-valor"] for r in evaluation_payload["shapiro_normality_table"]]
            ),
        },
    )
    figures_catalog.append(
        {
            "figure_id": "FIG-04",
            "phase": "Fase 3: Pruebas Estadísticas",
            "title": "Figura 4. Intervalos de Confianza 95 % y Contrastes de Hipótesis (t-test, Wilcoxon, McNemar)",
            "path": str(f4_path),
            "dpi": 600,
            "interpretabilidad": f4_narr["interpretabilidad"],
            "explicabilidad": f4_narr["explicabilidad"],
        }
    )

    # --- Figure 5: Phase 4 Explainability (Grad-CAM++, Attention Maps, Ground-Truth & Predicted Masks) ---
    fig5, axes5 = plt.subplots(2, 5, figsize=(12.2, 4.8))
    best_model_obj, _ = load_trained_model(best_m)
    test_sub = df[df["split"] == SPLIT_TEST_LABEL]

    # Pick 2 threat classes (Malware_EDR_Byteplot and Exfiltracion_APT_Multifuente) to display 5 columns each
    showcase_classes = ["Malware_EDR_Byteplot", "Exfiltracion_APT_Multifuente"]
    for row_idx, cls_name in enumerate(showcase_classes):
        sample_row = test_sub[test_sub["class_name"] == cls_name].iloc[0]
        img_rgb, gt_mask = load_sample_arrays(sample_row)
        xai_res = compute_gradcam_plusplus_and_attention(
            best_model_obj, img_rgb, target_class=int(sample_row["class_id"])
        )

        axes5[row_idx, 0].imshow(img_rgb)
        axes5[row_idx, 0].set_title(f"{cls_name.split('_')[0]}: Original")
        axes5[row_idx, 0].axis("off")

        axes5[row_idx, 1].imshow(gt_mask, cmap="gray")
        axes5[row_idx, 1].set_title("Máscara Ground-Truth")
        axes5[row_idx, 1].axis("off")

        axes5[row_idx, 2].imshow(img_rgb)
        axes5[row_idx, 2].imshow(xai_res["gradcam_pp"], cmap="jet", alpha=0.55)
        axes5[row_idx, 2].set_title("Grad-CAM++")
        axes5[row_idx, 2].axis("off")

        axes5[row_idx, 3].imshow(img_rgb)
        axes5[row_idx, 3].imshow(xai_res["attention_map"], cmap="magma", alpha=0.55)
        axes5[row_idx, 3].set_title("Mapa de Atención 2D")
        axes5[row_idx, 3].axis("off")

        overlay = img_rgb.copy()
        pm = xai_res["predicted_mask"] > 0.5
        overlay[pm, 0] = np.clip(overlay[pm, 0] * 0.4 + 0.6, 0, 1)
        axes5[row_idx, 4].imshow(overlay)
        axes5[row_idx, 4].contour(gt_mask, levels=[0.5], colors=["#22c55e"], linewidths=1.2)
        axes5[row_idx, 4].contour(xai_res["predicted_mask"], levels=[0.5], colors=["#ef4444"], linewidths=1.2)
        axes5[row_idx, 4].set_title("Superposición Máscaras")
        axes5[row_idx, 4].axis("off")

    fig5.suptitle(
        f"Figura 5. Explicabilidad Visual (Grad-CAM++, Atención Espacial y Máscaras IoU/Dice — {best_m}, 600 DPI)",
        fontweight="bold",
    )
    fig5.tight_layout()
    f5_path = _save_figure_600dpi(
        fig5, FIGURES_600DPI_DIR / "fig05_explainability_gradcam_attention_masks_600dpi.png"
    )
    xai_mod_row = explainability_payload["per_model_summary"][0]
    f5_narr = harness.generate_interpretation_and_explanation(
        "phase4_xai",
        "Figura 5: Explicabilidad Espacial Grad-CAM++, Mapas de Atención y Máscaras",
        {
            "mean_iou": xai_mod_row["IoU (Jaccard) Media"],
            "mean_dice": xai_mod_row["Dice (F1 Espacial) Media"],
            "pointing_game_accuracy": xai_mod_row["Pointing Game (%)"] / 100.0,
        },
    )
    figures_catalog.append(
        {
            "figure_id": "FIG-05",
            "phase": "Fase 4: Módulo de Explicabilidad",
            "title": "Figura 5. Comparativa Visual Grad-CAM++, Mapas de Atención y Máscaras de Anomalía",
            "path": str(f5_path),
            "dpi": 600,
            "interpretabilidad": f5_narr["interpretabilidad"],
            "explicabilidad": f5_narr["explicabilidad"],
        }
    )

    # --- Figure 6: Phase 6 Robust Individual Inference (MC-Dropout CI, Conformal p-values & Severity) ---
    apt_sample = test_sub[test_sub["class_name"] == "Exfiltracion_APT_Multifuente"].iloc[0]
    apt_img, apt_gt = load_sample_arrays(apt_sample)
    inf_res = run_robust_individual_inference(best_m, apt_img, gt_mask=apt_gt)

    fig6, axes6 = plt.subplots(1, 3, figsize=(11.5, 3.6))
    dist_df = inf_res["class_distribution_df"]
    x_c = np.arange(len(CLASS_NAMES))
    probs_mc = dist_df["Media MC-Dropout (T=30)"].to_numpy()
    ci_l = probs_mc - dist_df["IC 95 % Inferior"].to_numpy()
    ci_h = dist_df["IC 95 % Superior"].to_numpy() - probs_mc
    axes6[0].bar(
        x_c,
        probs_mc,
        yerr=[ np.maximum(0, ci_l), np.maximum(0, ci_h) ],
        capsize=4,
        color=palette,
        alpha=0.85,
    )
    axes6[0].set_xticks(x_c)
    axes6[0].set_xticklabels(short_cls)
    axes6[0].set_ylim(0, 1.08)
    axes6[0].set_title("A) Probabilidad MC-Dropout ± IC 95 %")
    axes6[0].set_ylabel("Probabilidad Calibrada")
    axes6[0].grid(axis="y", linestyle="--", alpha=0.35)

    pvals_conf = dist_df["p-valor Conformal"].to_numpy()
    axes6[1].bar(x_c, pvals_conf, color="#0284c7", alpha=0.85)
    axes6[1].axhline(0.05, color="#dc2626", linestyle="--", label="Umbral Conformal alfa = 0.05")
    axes6[1].set_xticks(x_c)
    axes6[1].set_xticklabels(short_cls)
    axes6[1].set_ylim(0, 1.05)
    axes6[1].set_title("B) p-valores de Predicción Conformal")
    axes6[1].set_ylabel("p-valor Empírico")
    axes6[1].legend(fontsize=7)
    axes6[1].grid(axis="y", linestyle="--", alpha=0.35)

    components = [
        inf_res["malicious_probability"] * 100.0,
        min(100.0, inf_res["mask_metrics"]["active_area_ratio"] * 220.0 + inf_res["mask_metrics"]["peak_intensity"] * 45.0),
        96.0,
        inf_res["severity_score"],
    ]
    comp_labels = ["Prob. Amenaza\n(50%)", "Energía XAI\n(25%)", "Base MITRE\n(25%)", "Severidad Final\n(0-100)"]
    comp_colors = ["#2563eb", "#7c3aed", "#d97706", "#dc2626"]
    axes6[2].barh(comp_labels, components, color=comp_colors, alpha=0.85)
    axes6[2].set_xlim(0, 105)
    axes6[2].set_title(f"C) Descomposición de Severidad ({inf_res['severity_score']}/100)")
    axes6[2].set_xlabel("Puntaje [0 - 100]")
    axes6[2].grid(axis="x", linestyle="--", alpha=0.35)

    fig6.suptitle("Figura 6. Inferencia Individual Robusta: MC-Dropout, Conformal Prediction y Severidad (600 DPI)", fontweight="bold")
    fig6.tight_layout()
    f6_path = _save_figure_600dpi(
        fig6, FIGURES_600DPI_DIR / "fig06_inference_conformal_severity_600dpi.png"
    )
    f6_narr = harness.generate_interpretation_and_explanation(
        "phase6_inference",
        "Figura 6: Inferencia Estadística Robusta y Severidad",
        {
            "predicted_class": inf_res["predicted_class_name"],
            "predicted_probability": inf_res["predicted_probability"],
            "severity_score": inf_res["severity_score"],
            "conformal_pvalue": inf_res["conformal_pvalue"],
            "shannon_entropy_bits": inf_res["shannon_entropy_bits"],
        },
    )
    figures_catalog.append(
        {
            "figure_id": "FIG-06",
            "phase": "Fase 6: Módulo de Inferencia",
            "title": "Figura 6. Cuantificación de Incertidumbre (MC-Dropout y Conformal) y Severidad",
            "path": str(f6_path),
            "dpi": 600,
            "interpretabilidad": f6_narr["interpretabilidad"],
            "explicabilidad": f6_narr["explicabilidad"],
        }
    )

    # --- Figure 7: Phase 7 Optuna Optimization History, Importance & Pareto Front ---
    trials_df = pd.read_csv(OPTUNA_TRIALS_CSV)
    fig7, axes7 = plt.subplots(1, 3, figsize=(11.8, 3.6))

    for idx, m_name in enumerate(m_names):
        sub_t = trials_df[trials_df["model_name"] == m_name].reset_index(drop=True)
        t_idx = np.arange(1, len(sub_t) + 1)
        vals = sub_t["inner_cv_f1_mean"].to_numpy()
        best_so_far = np.maximum.accumulate(vals)
        axes7[0].scatter(t_idx, vals, s=14, alpha=0.55, color=colors_m[idx % len(colors_m)])
        axes7[0].plot(
            t_idx,
            best_so_far,
            linewidth=2,
            color=colors_m[idx % len(colors_m)],
            label=m_name,
        )
    axes7[0].set_title("A) Historia de Optimización Optuna")
    axes7[0].set_xlabel("Trial por Modelo")
    axes7[0].set_ylabel("F1-Macro Interno (3 Inner Folds)")
    axes7[0].legend(fontsize=7)
    axes7[0].grid(True, linestyle="--", alpha=0.35)

    # Compute hyperparameter importance via absolute rank correlation with inner_cv_f1_mean
    hp_cols = ["lr", "weight_decay", "dropout", "hidden_dim", "batch_size"]
    imp_scores: List[float] = []
    for hc in hp_cols:
        corr_v = abs(float(trials_df[hc].corr(trials_df["inner_cv_f1_mean"], method="spearman")))
        imp_scores.append(0.05 if np.isnan(corr_v) else corr_v + 0.05)
    imp_norm = np.array(imp_scores) / float(np.sum(imp_scores))
    order = np.argsort(imp_norm)
    axes7[1].barh(
        [hp_cols[i] for i in order],
        imp_norm[order],
        color="#4f46e5",
        alpha=0.85,
    )
    axes7[1].set_title("B) Importancia Relativa de Hiperparámetros")
    axes7[1].set_xlabel("Importancia Normalizada")
    axes7[1].grid(axis="x", linestyle="--", alpha=0.35)

    # Pareto Front: Duration (ms) vs Inner CV F1
    sc = axes7[2].scatter(
        trials_df["duration_ms"],
        trials_df["inner_cv_f1_mean"],
        c=np.log10(trials_df["lr"]),
        cmap="viridis",
        s=28,
        alpha=0.85,
    )
    axes7[2].set_title("C) Frente de Pareto: Tiempo vs. F1-Macro")
    axes7[2].set_xlabel("Duración del Trial (ms)")
    axes7[2].set_ylabel("F1-Macro (Inner CV)")
    axes7[2].grid(True, linestyle="--", alpha=0.35)
    cbar = fig7.colorbar(sc, ax=axes7[2], fraction=0.046, pad=0.04)
    cbar.set_label("log10(lr)", fontsize=7)

    fig7.suptitle("Figura 7. Análisis de Optimización Bayesiana con Optuna TPE (600 DPI)", fontweight="bold")
    fig7.tight_layout()
    f7_path = _save_figure_600dpi(
        fig7, FIGURES_600DPI_DIR / "fig07_optuna_optimization_analysis_600dpi.png"
    )
    top_hp = hp_cols[int(order[-1])]
    f7_narr = harness.generate_interpretation_and_explanation(
        "phase7_optuna",
        "Figura 7: Optimización de Hiperparámetros Optuna",
        {
            "total_trials": len(trials_df),
            "best_inner_f1": float(trials_df["inner_cv_f1_mean"].max()),
            "most_important_param": top_hp,
        },
    )
    figures_catalog.append(
        {
            "figure_id": "FIG-07",
            "phase": "Fase 7: Optimización Optuna UI",
            "title": "Figura 7. Historia de Optimización, Importancia de Hiperparámetros y Frente de Pareto",
            "path": str(f7_path),
            "dpi": 600,
            "interpretabilidad": f7_narr["interpretabilidad"],
            "explicabilidad": f7_narr["explicabilidad"],
        }
    )

    return figures_catalog


def build_report_tables_with_narratives(
    df: pd.DataFrame,
    training_payload: Dict[str, Any],
    evaluation_payload: Dict[str, Any],
    explainability_payload: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Assemble all master tables with automated Interpretability and Explainability for Phase 5."""
    harness = get_default_harness()
    grp_info = validate_group_integrity(df)
    desc_info = compute_descriptive_statistics(df)

    t1_narr = harness.generate_interpretation_and_explanation(
        "phase2_split",
        "Tabla 1: Partición Estratificada del Dataset (70 % / 15 % / 15 %)",
        grp_info,
    )
    t2_narr = harness.generate_interpretation_and_explanation(
        "phase1_descriptive",
        "Tabla 2: Pruebas Ómnibus y Estadística Descriptiva del Dataset",
        desc_info["summary_metrics"],
    )
    best_m = training_payload["best_model_name"]
    t3_narr = harness.generate_interpretation_and_explanation(
        "phase2_nested_cv",
        "Tabla 3: Resultados de Validación Cruzada Anidada (5 Outer × 3 Inner Folds)",
        {
            "best_model": best_m,
            "best_outer_f1_mean": training_payload["models"][best_m]["outer_cv_aggregated"]["f1_macro"]["mean"],
            "best_outer_f1_std": training_payload["models"][best_m]["outer_cv_aggregated"]["f1_macro"]["std"],
        },
    )
    t4_narr = harness.generate_interpretation_and_explanation(
        "phase3_metrics",
        "Tabla 4: Evaluación Comparativa Multiclase de Arquitecturas PyTorch",
        {
            "best_model": best_m,
            "test_f1_macro": training_payload["models"][best_m]["test_metrics"]["f1_macro"],
            "test_roc_auc": training_payload["models"][best_m]["test_metrics"]["roc_auc_ovr"],
            "test_mcc": training_payload["models"][best_m]["test_metrics"]["mcc"],
        },
    )
    t5_narr = harness.generate_interpretation_and_explanation(
        "phase3_stat_tests",
        "Tabla 5: Contrastes Estadísticos Pareados (t-Student, Wilcoxon y McNemar)",
        {
            "friedman_pvalue": evaluation_payload["friedman_test"]["p_value"],
            "shapiro_min_pvalue": min(
                [r["p-valor"] for r in evaluation_payload["shapiro_normality_table"]]
            ),
        },
    )
    t6_narr = harness.generate_interpretation_and_explanation(
        "phase4_xai",
        "Tabla 6: Métricas Cuantitativas de Explicabilidad Espacial (Grad-CAM++ y Máscaras)",
        {
            "mean_iou": explainability_payload["per_model_summary"][0]["IoU (Jaccard) Media"],
            "mean_dice": explainability_payload["per_model_summary"][0]["Dice (F1 Espacial) Media"],
            "pointing_game_accuracy": explainability_payload["per_model_summary"][0]["Pointing Game (%)"] / 100.0,
        },
    )

    # Build Nested CV fold summary dataframe
    nested_rows: List[Dict[str, Any]] = []
    for m_name, m_obj in training_payload["models"].items():
        for f_rec in m_obj["outer_folds"]:
            nested_rows.append(
                {
                    "Modelo": m_name,
                    "Fold Externo": f"Fold {f_rec['outer_fold']}",
                    "F1 Inner Optuna": f_rec["best_inner_cv_f1"],
                    "Outer Val Accuracy": f_rec["metrics"]["accuracy"],
                    "Outer Val F1-Macro": f_rec["metrics"]["f1_macro"],
                    "Outer Val ROC-AUC": f_rec["metrics"]["roc_auc_ovr"],
                    "lr Óptimo": f_rec["best_params"]["lr"],
                    "dropout": f_rec["best_params"]["dropout"],
                    "Optimizador": f_rec["best_params"]["optimizer_name"],
                }
            )

    return [
        {
            "table_id": "TAB-01",
            "title": "Tabla 1. Partición Oficial del Dataset por Clase (Desarrollo 70 %, Validación 15 %, Prueba 15 %)",
            "dataframe": build_split_table_dataframe(df),
            "interpretabilidad": t1_narr["interpretabilidad"],
            "explicabilidad": t1_narr["explicabilidad"],
        },
        {
            "table_id": "TAB-02",
            "title": "Tabla 2. Pruebas Estadísticas Ómnibus (ANOVA y Kruskal-Wallis) sobre Variables del Dataset",
            "dataframe": desc_info["omnibus_df"],
            "interpretabilidad": t2_narr["interpretabilidad"],
            "explicabilidad": t2_narr["explicabilidad"],
        },
        {
            "table_id": "TAB-03",
            "title": "Tabla 3. Resultados por Pliegue Externo en Validación Cruzada Anidada (5 Outer × 3 Inner + Optuna)",
            "dataframe": pd.DataFrame(nested_rows),
            "interpretabilidad": t3_narr["interpretabilidad"],
            "explicabilidad": t3_narr["explicabilidad"],
        },
        {
            "table_id": "TAB-04",
            "title": "Tabla 4. Evaluación Comparativa Integral de Modelos en Validación Cruzada y Conjunto de Prueba",
            "dataframe": pd.DataFrame(evaluation_payload["comparative_table"]),
            "interpretabilidad": t4_narr["interpretabilidad"],
            "explicabilidad": t4_narr["explicabilidad"],
        },
        {
            "table_id": "TAB-05",
            "title": "Tabla 5. Pruebas Estadísticas Paramétricas (t-Student) y No Paramétricas (Wilcoxon, McNemar)",
            "dataframe": pd.DataFrame(evaluation_payload["pairwise_tests_table"]),
            "interpretabilidad": t5_narr["interpretabilidad"],
            "explicabilidad": t5_narr["explicabilidad"],
        },
        {
            "table_id": "TAB-06",
            "title": "Tabla 6. Evaluación Cuantitativa de Explicabilidad (IoU, Coeficiente Dice y Pointing Game)",
            "dataframe": pd.DataFrame(explainability_payload["per_model_summary"]),
            "interpretabilidad": t6_narr["interpretabilidad"],
            "explicabilidad": t6_narr["explicabilidad"],
        },
    ]


def _set_cell_background(cell: Any, hex_color: str) -> None:
    """Apply background shading to a python-docx table cell."""
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def _strip_markdown_tokens(text: str) -> str:
    """Remove raw markdown symbols (**, `, ###) for clean Word/PDF text."""
    cleaned = text.replace("**", "").replace("`", "")
    cleaned = re.sub(r"\$([^$]+)\$", r"\1", cleaned)
    return cleaned.strip()


def export_report_to_docx(
    tables_bundle: List[Dict[str, Any]],
    figures_bundle: List[Dict[str, Any]],
    out_path: Path = REPORT_DOCX_PATH,
) -> Path:
    """Export full scientific AI Engine report to Word (.docx) with zero raw markdown symbols."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()

    style_normal = doc.styles["Normal"]
    style_normal.font.name = "Calibri"
    style_normal.font.size = Pt(10.5)

    title_p = doc.add_heading(
        "SentinelX — Reporte Científico y Forense del Motor de IA Explicable (Fases 1 a 7)",
        level=0,
    )
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    meta_p = doc.add_paragraph(
        f"Fecha de generación: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | "
        "Protocolo: Validación Cruzada Anidada (5 Outer Folds × 3 Inner Folds + Optuna TPE) | "
        "Resolución Gráfica: 600 DPI | Control ISO/IEC 27001 A.8.16"
    )
    meta_p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_heading("1. Tablas Maestras con Interpretabilidad y Explicabilidad", level=1)

    for tab in tables_bundle:
        doc.add_heading(_strip_markdown_tokens(tab["title"]), level=2)
        df_t: pd.DataFrame = tab["dataframe"]

        word_table = doc.add_table(rows=1, cols=len(df_t.columns))
        word_table.style = "Table Grid"
        word_table.alignment = WD_TABLE_ALIGNMENT.CENTER

        hdr_cells = word_table.rows[0].cells
        for c_idx, col_name in enumerate(df_t.columns):
            hdr_cells[c_idx].text = _strip_markdown_tokens(str(col_name))
            _set_cell_background(hdr_cells[c_idx], "1E3A8A")
            for run in hdr_cells[c_idx].paragraphs[0].runs:
                run.font.bold = True
                run.font.size = Pt(8.5)
                run.font.color.rgb = RGBColor(255, 255, 255)

        for _, row in df_t.iterrows():
            r_cells = word_table.add_row().cells
            for c_idx, col_name in enumerate(df_t.columns):
                r_cells[c_idx].text = _strip_markdown_tokens(str(row[col_name]))
                for run in r_cells[c_idx].paragraphs[0].runs:
                    run.font.size = Pt(8.5)

        p_int = doc.add_paragraph()
        r1 = p_int.add_run("Interpretabilidad Matemática y Estadística: ")
        r1.bold = True
        p_int.add_run(_strip_markdown_tokens(tab["interpretabilidad"]))

        p_exp = doc.add_paragraph()
        r2 = p_exp.add_run("Explicabilidad de Dominio y Operación SOC: ")
        r2.bold = True
        p_exp.add_run(_strip_markdown_tokens(tab["explicabilidad"]))

    doc.add_page_break()
    doc.add_heading("2. Figuras Científicas a 600 DPI con Interpretabilidad y Explicabilidad", level=1)

    for fig_item in figures_bundle:
        doc.add_heading(_strip_markdown_tokens(fig_item["title"]), level=2)
        img_p = Path(fig_item["path"])
        if img_p.exists():
            pic_para = doc.add_paragraph()
            pic_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pic_para.add_run().add_picture(str(img_p), width=Inches(6.1))

        p_int = doc.add_paragraph()
        r1 = p_int.add_run("Interpretabilidad de la Figura (600 DPI): ")
        r1.bold = True
        p_int.add_run(_strip_markdown_tokens(fig_item["interpretabilidad"]))

        p_exp = doc.add_paragraph()
        r2 = p_exp.add_run("Explicabilidad Forense y Algorítmica: ")
        r2.bold = True
        p_exp.add_run(_strip_markdown_tokens(fig_item["explicabilidad"]))

    doc.save(str(out_path))
    return out_path


def export_report_to_pdf(
    tables_bundle: List[Dict[str, Any]],
    figures_bundle: List[Dict[str, Any]],
    out_path: Path = REPORT_PDF_PATH,
) -> Path:
    """Export full scientific AI Engine report to PDF using ReportLab."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SentinelTitle",
        parent=styles["Heading1"],
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#1e3a8a"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "SentinelH2",
        parent=styles["Heading2"],
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#0f172a"),
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "SentinelBody",
        parent=styles["BodyText"],
        fontSize=8.5,
        leading=12,
        spaceAfter=5,
    )
    cell_style = ParagraphStyle(
        "SentinelCell",
        parent=styles["BodyText"],
        fontSize=6.8,
        leading=8.5,
    )
    hdr_cell_style = ParagraphStyle(
        "SentinelHdrCell",
        parent=styles["BodyText"],
        fontSize=7.0,
        leading=9.0,
        textColor=colors.white,
    )

    story: List[Any] = []
    story.append(
        Paragraph(
            "SentinelX — Reporte Científico y Forense del Motor de IA Explicable (Fases 1 a 7)",
            title_style,
        )
    )
    story.append(
        Paragraph(
            f"Generado: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | "
            "Validación Cruzada Anidada (5 Outer × 3 Inner Folds + Optuna) | Figuras a 600 DPI",
            body_style,
        )
    )
    story.append(Spacer(1, 8))

    for tab in tables_bundle:
        story.append(Paragraph(_strip_markdown_tokens(tab["title"]), h2_style))
        df_t: pd.DataFrame = tab["dataframe"]

        # Limit wide tables to first 8 columns in PDF layout so cells remain legible
        cols = list(df_t.columns)[:8]
        data_matrix: List[List[Any]] = [
            [Paragraph(_strip_markdown_tokens(str(c)), hdr_cell_style) for c in cols]
        ]
        for _, row in df_t.iterrows():
            data_matrix.append(
                [Paragraph(_strip_markdown_tokens(str(row[c])), cell_style) for c in cols]
            )

        rl_tab = RLTable(data_matrix, repeatRows=1)
        rl_tab.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(rl_tab)
        story.append(Spacer(1, 5))
        story.append(
            Paragraph(
                f"<b>Interpretabilidad:</b> {_strip_markdown_tokens(tab['interpretabilidad'])}",
                body_style,
            )
        )
        story.append(
            Paragraph(
                f"<b>Explicabilidad:</b> {_strip_markdown_tokens(tab['explicabilidad'])}",
                body_style,
            )
        )
        story.append(Spacer(1, 8))

    story.append(PageBreak())
    story.append(Paragraph("Figuras Científicas a 600 DPI con Interpretabilidad y Explicabilidad", title_style))

    for fig_item in figures_bundle:
        story.append(Paragraph(_strip_markdown_tokens(fig_item["title"]), h2_style))
        img_p = Path(fig_item["path"])
        if img_p.exists():
            with Image.open(img_p) as pil_im:
                w_px, h_px = pil_im.size
            target_w = 6.6 * inch
            target_h = target_w * (h_px / max(w_px, 1))
            story.append(RLImage(str(img_p), width=target_w, height=min(target_h, 3.2 * inch)))
            story.append(Spacer(1, 4))
        story.append(
            Paragraph(
                f"<b>Interpretabilidad (600 DPI):</b> {_strip_markdown_tokens(fig_item['interpretabilidad'])}",
                body_style,
            )
        )
        story.append(
            Paragraph(
                f"<b>Explicabilidad:</b> {_strip_markdown_tokens(fig_item['explicabilidad'])}",
                body_style,
            )
        )
        story.append(Spacer(1, 8))

    doc.build(story)
    return out_path


def export_report_to_xlsx(
    df: pd.DataFrame,
    tables_bundle: List[Dict[str, Any]],
    figures_bundle: List[Dict[str, Any]],
    out_path: Path = REPORT_XLSX_PATH,
) -> Path:
    """Export multi-sheet formatted Excel workbook (.xlsx) with all tables and narratives."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    wb.remove(wb.active)

    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    def _write_df_sheet(sheet_title: str, data_df: pd.DataFrame, interp: str = "", explic: str = "") -> None:
        ws = wb.create_sheet(title=sheet_title[:31])
        cols = list(data_df.columns)
        ws.append(cols)
        for col_idx in range(1, len(cols) + 1):
            c = ws.cell(row=1, column=col_idx)
            c.fill = header_fill
            c.font = header_font
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        for r_idx, (_, row) in enumerate(data_df.iterrows(), start=2):
            for c_idx, col_name in enumerate(cols, start=1):
                val = row[col_name]
                cell = ws.cell(row=r_idx, column=c_idx, value=val)
                cell.border = thin_border

        if interp or explic:
            next_r = len(data_df) + 3
            ws.cell(row=next_r, column=1, value="Interpretabilidad:").font = Font(bold=True)
            ws.cell(row=next_r, column=2, value=interp)
            ws.cell(row=next_r + 1, column=1, value="Explicabilidad:").font = Font(bold=True)
            ws.cell(row=next_r + 1, column=2, value=explic)

        for col_idx in range(1, len(cols) + 1):
            col_letter = get_column_letter(col_idx)
            ws.column_dimensions[col_letter].width = 22

    for idx, tab in enumerate(tables_bundle, start=1):
        _write_df_sheet(
            f"T{idx}_{tab['table_id']}",
            tab["dataframe"],
            interp=tab["interpretabilidad"],
            explic=tab["explicabilidad"],
        )

    _write_df_sheet("Metadata_Dataset_240", df)
    if OPTUNA_TRIALS_CSV.exists():
        _write_df_sheet("Optuna_Trials", pd.read_csv(OPTUNA_TRIALS_CSV))

    narr_rows = []
    for tab in tables_bundle:
        narr_rows.append(
            {
                "Elemento": tab["title"],
                "Tipo": "Tabla",
                "Interpretabilidad": tab["interpretabilidad"],
                "Explicabilidad": tab["explicabilidad"],
            }
        )
    for fig in figures_bundle:
        narr_rows.append(
            {
                "Elemento": fig["title"],
                "Tipo": f"Figura ({fig['dpi']} DPI)",
                "Interpretabilidad": fig["interpretabilidad"],
                "Explicabilidad": fig["explicabilidad"],
            }
        )
    _write_df_sheet("Narrativas_XAI", pd.DataFrame(narr_rows))

    wb.save(str(out_path))
    return out_path


def convert_prompts_markdown_to_docx(
    md_path: Path = PROMPTS_MD_PATH,
    docx_path: Path = PROMPTS_DOCX_PATH,
) -> Path:
    """Convert `Prompts_Mejorados_Motor_IA_Streamlit_Fases_1_a_7.md` into clean `.docx` without raw markdown."""
    raw_lines = md_path.read_text(encoding="utf-8").splitlines()
    doc = Document()

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10.5)

    in_code_block = False
    code_buffer: List[str] = []
    table_buffer: List[List[str]] = []

    def _flush_table() -> None:
        nonlocal table_buffer
        if not table_buffer:
            return
        rows_clean = [
            r for r in table_buffer if not all(set(cell.strip()) <= {"-", ":"} for cell in r)
        ]
        if not rows_clean:
            table_buffer = []
            return
        n_cols = max(len(r) for r in rows_clean)
        tbl = doc.add_table(rows=len(rows_clean), cols=n_cols)
        tbl.style = "Table Grid"
        for r_i, row_vals in enumerate(rows_clean):
            for c_i in range(n_cols):
                txt = _strip_markdown_tokens(row_vals[c_i]) if c_i < len(row_vals) else ""
                cell = tbl.cell(r_i, c_i)
                cell.text = txt
                if r_i == 0:
                    _set_cell_background(cell, "1E3A8A")
                    for run in cell.paragraphs[0].runs:
                        run.font.bold = True
                        run.font.color.rgb = RGBColor(255, 255, 255)
                        run.font.size = Pt(9)
                else:
                    for run in cell.paragraphs[0].runs:
                        run.font.size = Pt(9)
        table_buffer = []

    def _flush_code() -> None:
        nonlocal code_buffer
        if not code_buffer:
            return
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.25)
        run = p.add_run("\n".join(_strip_markdown_tokens(line) for line in code_buffer))
        run.font.name = "Consolas"
        run.font.size = Pt(9.0)
        code_buffer = []

    for line in raw_lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            _flush_table()
            if in_code_block:
                _flush_code()
                in_code_block = False
            else:
                in_code_block = True
            continue

        if in_code_block:
            code_buffer.append(line)
            continue

        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            table_buffer.append(cells)
            continue
        else:
            _flush_table()

        if not stripped or stripped == "---":
            continue

        if stripped.startswith("# "):
            doc.add_heading(_strip_markdown_tokens(stripped[2:]), level=0)
        elif stripped.startswith("## "):
            doc.add_heading(_strip_markdown_tokens(stripped[3:]), level=1)
        elif stripped.startswith("### "):
            doc.add_heading(_strip_markdown_tokens(stripped[4:]), level=2)
        elif stripped.startswith("- ") or stripped.startswith("* "):
            doc.add_paragraph(_strip_markdown_tokens(stripped[2:]), style="List Bullet")
        else:
            doc.add_paragraph(_strip_markdown_tokens(stripped))

    _flush_table()
    _flush_code()
    doc.save(str(docx_path))
    return docx_path
