"""Comprehensive pytest suite for SentinelX AI Engine in Streamlit (Phases 0 to 7)."""

from __future__ import annotations

from pathlib import Path
import sys

from docx import Document
import numpy as np
from openpyxl import load_workbook
import pandas as pd
from PIL import Image
import torch

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_engine.config import (
    CLASS_NAMES,
    FIGURES_600DPI_DIR,
    IMAGE_SIZE,
    MODEL_NAMES,
    MODELS_DIR,
    OPTUNA_TRIALS_CSV,
    PROMPTS_DOCX_PATH,
    PROMPTS_MD_PATH,
    RAW_IMAGES_DIR,
    RAW_MASKS_DIR,
    REPORT_DOCX_PATH,
    REPORT_PDF_PATH,
    REPORT_XLSX_PATH,
    SPLIT_DEV_LABEL,
    SPLIT_TEST_LABEL,
    SPLIT_VAL_LABEL,
)
from ai_engine.data.dataset_builder import (
    build_or_load_dataset,
    compute_descriptive_statistics,
    load_sample_arrays,
    validate_group_integrity,
)
from ai_engine.engine.explainability import (
    compute_gradcam_plusplus_and_attention,
    evaluate_mask_alignment,
    load_explainability_results,
)
from ai_engine.engine.nested_cv_trainer import (
    build_split_table_dataframe,
    load_trained_model,
    load_training_results,
)
from ai_engine.engine.stats_and_inference import (
    load_evaluation_results,
    run_robust_individual_inference,
)
from ai_engine.harness.deepseek_harness import get_default_harness
from ai_engine.models.architectures import create_model


def test_phase0_prompts_and_deepseek_harness() -> None:
    """Verify Improved Prompts (.md and .docx) and DeepSeek/Ollama/Deterministic Harness."""
    assert PROMPTS_MD_PATH.exists(), "Prompts Mejorados Markdown file must exist"
    assert PROMPTS_DOCX_PATH.exists(), "Prompts Mejorados Word (.docx) file must exist"

    md_text = PROMPTS_MD_PATH.read_text(encoding="utf-8")
    for phase_num in range(1, 8):
        assert f"Fase {phase_num}" in md_text

    doc = Document(str(PROMPTS_DOCX_PATH))
    full_docx_text = "\n".join(p.text for p in doc.paragraphs)
    assert "**" not in full_docx_text, "Word document must not contain raw ** markdown tokens"
    assert "`" not in full_docx_text, "Word document must not contain raw backtick tokens"

    harness = get_default_harness()
    status = harness.check_status()
    assert status["deterministic_fallback_ready"] is True

    narrative = harness.generate_interpretation_and_explanation(
        "phase2_nested_cv",
        "Tabla de Prueba",
        {"best_model": "CyberCNN_Attention", "best_outer_f1_mean": 0.95, "best_outer_f1_std": 0.02},
    )
    assert len(narrative["interpretabilidad"]) > 40
    assert len(narrative["explicabilidad"]) > 40


def test_phase1_dataset_splits_and_zero_group_leakage() -> None:
    """Verify 240 images, 240 masks, 40 groups, 70/15/15 split, and 0 group leakage."""
    df = build_or_load_dataset(force_rebuild=False)
    assert len(df) == 240
    assert df["class_name"].nunique() == 4
    assert df["group_id"].nunique() == 40
    assert len(list(RAW_IMAGES_DIR.glob("*.png"))) == 240
    assert len(list(RAW_MASKS_DIR.glob("*.png"))) == 240

    split_tbl = build_split_table_dataframe(df)
    total_row = split_tbl[split_tbl["Clase"] == "Total Global"].iloc[0]
    assert int(total_row[SPLIT_DEV_LABEL]) == 168
    assert int(total_row[SPLIT_VAL_LABEL]) == 36
    assert int(total_row[SPLIT_TEST_LABEL]) == 36

    grp_val = validate_group_integrity(df)
    assert grp_val["is_valid"] is True
    assert grp_val["group_overlap_count"] == 0
    assert grp_val["cv_group_leakage_count"] == 0

    desc = compute_descriptive_statistics(df)
    assert len(desc["descriptive_df"]) == 20  # 5 metrics x 4 classes
    assert len(desc["omnibus_df"]) == 5
    assert desc["summary_metrics"]["kruskal_entropy_pvalue"] < 0.001


def test_phase2_architectures_and_nested_cv_5x3_artifacts() -> None:
    """Verify all 3 PyTorch models and the 5 outer x 3 inner Nested CV + Optuna results."""
    x_dummy = torch.randn(2, 3, IMAGE_SIZE, IMAGE_SIZE)
    for m_name in MODEL_NAMES:
        net = create_model(m_name)
        logits = net(x_dummy)
        assert logits.shape == (2, 4)
        assert net.last_attention_map is not None
        assert net.last_embedding is not None
        assert (MODELS_DIR / f"{m_name}.pt").exists()

    tr_res = load_training_results()
    assert tr_res is not None
    assert tr_res["best_model_name"] in MODEL_NAMES

    for m_name in MODEL_NAMES:
        m_obj = tr_res["models"][m_name]
        assert len(m_obj["outer_folds"]) == 5
        f1_mean = m_obj["outer_cv_aggregated"]["f1_macro"]["mean"]
        assert 0.70 <= f1_mean <= 1.00
        assert len(m_obj["outer_cv_aggregated"]["f1_macro"]["fold_values"]) == 5


def test_phase3_statistical_evaluation_suite() -> None:
    """Verify parametric and non-parametric statistical evaluation metrics and tests."""
    ev_res = load_evaluation_results()
    assert ev_res is not None
    assert len(ev_res["comparative_table"]) == 3
    assert len(ev_res["shapiro_normality_table"]) == 9
    assert len(ev_res["pairwise_tests_table"]) == 3
    assert len(ev_res["bootstrap_and_mwu_table"]) == 3
    assert not np.isnan(ev_res["friedman_test"]["statistic_chi2_f"])
    assert not np.isnan(ev_res["friedman_test"]["p_value"])


def test_phase4_gradcam_plusplus_attention_and_masks() -> None:
    """Verify real PyTorch Grad-CAM++, 2D Attention Map, and Mask IoU/Dice/Pointing Game."""
    df = build_or_load_dataset(force_rebuild=False)
    sample_row = df[df["class_name"] == "Malware_EDR_Byteplot"].iloc[0]
    img_rgb, gt_mask = load_sample_arrays(sample_row)

    model, _ = load_trained_model("CyberCNN_Attention")
    xai = compute_gradcam_plusplus_and_attention(
        model=model,
        image_rgb=img_rgb,
        target_class=int(sample_row["class_id"]),
    )
    assert xai["gradcam_pp"].shape == (IMAGE_SIZE, IMAGE_SIZE)
    assert xai["attention_map"].shape == (IMAGE_SIZE, IMAGE_SIZE)
    assert xai["predicted_mask"].shape == (IMAGE_SIZE, IMAGE_SIZE)
    assert xai["grad_norm"] >= 0.0

    m_align = evaluate_mask_alignment(
        pred_mask=xai["predicted_mask"],
        gt_mask=gt_mask,
        gradcam_pp=xai["gradcam_pp"],
    )
    assert m_align["iou_jaccard"] > 0.35
    assert m_align["dice_score"] > 0.50

    xai_summary = load_explainability_results()
    assert xai_summary is not None
    assert xai_summary["per_model_summary"][0]["IoU (Jaccard) Media"] > 0.45
    assert xai_summary["per_model_summary"][0]["Pointing Game (%)"] >= 75.0


def test_phase5_600dpi_figures_and_pdf_docx_xlsx_reports() -> None:
    """Verify all 7 figures are saved at 600 DPI and PDF, DOCX, and XLSX reports exist and are valid."""
    png_files = sorted(FIGURES_600DPI_DIR.glob("*_600dpi.png"))
    assert len(png_files) == 7

    for p in png_files:
        with Image.open(p) as im:
            dpi = im.info.get("dpi", (0, 0))
            assert round(dpi[0]) == 600 and round(dpi[1]) == 600, f"{p.name} DPI is {dpi}, expected 600x600"
            assert im.size[0] > 2000 and im.size[1] > 1200

    assert REPORT_PDF_PATH.exists() and REPORT_PDF_PATH.stat().st_size > 50_000
    assert REPORT_DOCX_PATH.exists() and REPORT_DOCX_PATH.stat().st_size > 50_000
    assert REPORT_XLSX_PATH.exists() and REPORT_XLSX_PATH.stat().st_size > 10_000

    rep_doc = Document(str(REPORT_DOCX_PATH))
    rep_text = "\n".join(p.text for p in rep_doc.paragraphs)
    assert "**" not in rep_text

    wb = load_workbook(str(REPORT_XLSX_PATH))
    assert len(wb.sheetnames) >= 7


def test_phase6_robust_individual_inference_and_phase7_optuna() -> None:
    """Verify Phase 6 Conformal Prediction, MC-Dropout, Severity 0-100, and Phase 7 Optuna trials."""
    df = build_or_load_dataset(force_rebuild=False)
    apt_row = df[df["class_name"] == "Exfiltracion_APT_Multifuente"].iloc[0]
    img_rgb, gt_mask = load_sample_arrays(apt_row)

    inf = run_robust_individual_inference(
        model_name="CyberCNN_Attention",
        image_rgb=img_rgb,
        gt_mask=gt_mask,
        mc_dropout_passes=30,
        alpha=0.05,
    )
    assert inf["predicted_class_name"] in CLASS_NAMES
    assert 0.0 <= inf["conformal_pvalue"] <= 1.0
    assert len(inf["prediction_set_95"]) >= 1
    assert 0.0 <= inf["severity_score"] <= 100.0
    assert inf["severity_level"] in ("Baja", "Media", "Alta", "Crítica")
    assert len(inf["robust_tests_df"]) == 4

    assert OPTUNA_TRIALS_CSV.exists()
    trials_df = pd.read_csv(OPTUNA_TRIALS_CSV)
    assert len(trials_df) >= 45
    assert set(trials_df["model_name"].unique()) == set(MODEL_NAMES)


def test_streamlit_app_phases_smoke() -> None:
    """Smoke test Streamlit app execution using streamlit.testing.v1.AppTest."""
    from streamlit.testing.v1 import AppTest

    app_path = REPO_ROOT / "ai_engine" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    assert not at.exception, f"Streamlit app raised exception: {at.exception}"

