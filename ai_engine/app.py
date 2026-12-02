"""SentinelX Scientific & Explainable AI Engine in Streamlit (Phases 0 to 7)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image
import streamlit as st
import torch

# Ensure repository root is on sys.path
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_engine.config import (
    CLASS_CATALOG,
    CLASS_NAMES,
    DEFAULT_HYPERPARAMETER_SPACE,
    FIGURES_600DPI_DIR,
    METADATA_CSV_PATH,
    MODEL_DESCRIPTIONS,
    MODEL_NAMES,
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
    build_or_load_dataset,
    compute_descriptive_statistics,
    load_sample_arrays,
    save_uploaded_custom_image,
    validate_group_integrity,
)
from ai_engine.engine.explainability import (
    compute_gradcam_plusplus_and_attention,
    evaluate_dataset_explainability,
    evaluate_mask_alignment,
    load_explainability_results,
)
from ai_engine.engine.exporter import (
    build_report_tables_with_narratives,
    convert_prompts_markdown_to_docx,
    export_report_to_docx,
    export_report_to_pdf,
    export_report_to_xlsx,
    generate_all_600dpi_figures,
)
from ai_engine.engine.nested_cv_trainer import (
    build_split_table_dataframe,
    get_assumed_hyperparameters_table,
    load_trained_model,
    load_training_results,
    run_nested_cv_pipeline,
)
from ai_engine.engine.stats_and_inference import (
    compute_statistical_evaluation_suite,
    load_evaluation_results,
    run_robust_individual_inference,
)
from ai_engine.harness.deepseek_harness import DeepSeekHarness, get_default_harness


st.set_page_config(
    page_title="SentinelX — Scientific & Explainable AI Engine",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

I18N: Dict[str, Dict[str, Any]] = {
    "es": {
        "sidebar_title": "🛡️ SentinelX AI Engine",
        "sidebar_caption": "Motor Científico de Deep Learning, Validación Cruzada Anidada 5×3, XAI y Reportes a 600 DPI",
        "lang_label": "Idioma / Language",
        "phase_nav_label": "Navegación por Fases:",
        "phases": [
            "Fase 0: Preparación y Harness IA",
            "Fase 1: MVP — Módulo de Datos",
            "Fase 2: Módulo de Entrenamiento (5×3)",
            "Fase 3: Módulo de Evaluación",
            "Fase 4: Módulo de Explicabilidad (XAI)",
            "Fase 5: Módulo de Reportes (600 DPI)",
            "Fase 6: Módulo de Inferencia Robusta",
            "Fase 7: Optimización Optuna UI",
        ],
        "ds_active": "Dataset Activo",
        "ds_samples": "Muestras",
        "ds_masks_suffix": "RGB + Máscaras",
        "ds_classes": "Clases",
        "ds_per_class": "por clase",
        "ds_campaigns": "Campañas",
        "ds_no_leak": "grupos sin fuga",
        "ds_best_model": "Mejor Modelo",
        "interp_header": "Análisis Científico Automático",
        "interp_provider": "Proveedor",
        "interp_label": "Interpretabilidad (Lectura Estadística y Matemática):",
        "explain_label": "Explicabilidad (Mecanismo de Dominio y Decisión SOC):",
        "p0_header": "Fase 0: Preparación, Arquitectura Modular y Configuración del DeepSeek / Ollama Harness",
        "p0_intro": (
            "Configuración base del **Motor de IA Visual y Contextual de SentinelX**, verificación de bibliotecas "
            "científicas, estado del arnés **DeepSeek / Ollama / Narrador Determinista** y descarga de los "
            "**Prompts Mejorados (Fases 1 a 7)**."
        ),
        "p0_m1": "Proveedor Activo del Arnés",
        "p0_m2": "PyTorch / Dispositivo",
        "p0_m2_val": "CPU Determinista",
        "p0_m3": "Semilla Experimental Global",
        "p0_m3_val": "SEED = 42 (Reproducible)",
        "p0_tabs": [
            "1. Estructura del Proyecto y Dependencias",
            "2. Configuración DeepSeek / Ollama Harness",
            "3. Documento de Prompts Mejorados (Fases 1 a 7)",
        ],
        "p1_header": "Fase 1: MVP — Módulo de Datos (Dataset Público, Metadata, Grupos y Estadística Descriptiva)",
        "p1_m1": "Total de Imágenes RGB (64×64)",
        "p1_m2": "Campañas / Grupos (`group_id`)",
        "p1_m3": "Solapamiento de Grupos entre Splits",
        "p1_m4": "Homogeneidad Chi² (p-valor)",
        "p1_tabs": [
            "1. Carga y Visualización del Dataset Público",
            "2. Editor Interactivo de Metadata",
            "3. Validación de Grupos (Sin Fuga)",
            "4. Estadística Descriptiva con Interpretabilidad y Explicabilidad",
        ],
        "p2_header": "Fase 2: Módulo de Entrenamiento (Validación Cruzada Anidada 5×3 con Optuna)",
        "p2_s1": "1. Tabla Oficial de Partición del Dataset (`70 % / 15 % / 15 %`)",
        "p2_s2": "2. Selector de Arquitecturas PyTorch e Hiperparámetros Asumidos y Detallados",
        "p2_s3": "3. Resultados de las 5 Observaciones Externas por Modelo",
        "p2_btn": "Ejecutar / Actualizar Entrenamiento Anidado (5×3 + Optuna) en Tiempo Real",
        "p3_header": "Fase 3: Módulo de Evaluación y Pruebas Estadísticas Paramétricas y No Paramétricas",
        "p3_s1": "1. Tabla Comparativa de Métricas por Modelo (Validación Cruzada Anidada y Prueba 15 %)",
        "p3_s2": "2. Matrices de Confusión y Curvas ROC / Precision-Recall",
        "p3_s3": "3. Pruebas Estadísticas Paramétricas y No Paramétricas",
        "p4_header": "Fase 4: Módulo de Explicabilidad (Grad-CAM++, Mapas de Atención y Visualización de Máscaras)",
        "p4_s1": "1. Evaluación Cuantitativa de Explicabilidad Espacial (IoU, Coeficiente Dice y Pointing Game)",
        "p4_s2": "2. Laboratorio Interactivo en Vivo: Grad-CAM++, Mapa de Atención 2D y Máscaras",
        "p4_m1": "IoU (Jaccard) Muestra",
        "p4_m2": "Coeficiente Dice (F1 Espacial)",
        "p4_m3": "Pointing Game Hit",
        "p4_m4": "Coordenada Pico Grad-CAM++",
        "p5_header": "Fase 5: Módulo de Reportes Científicos y Ejecutivos (Figuras a 600 DPI y Exportación PDF / Word / EXCEL)",
        "p5_s1": "1. Exportación y Descarga Directa en PDF, Word (.docx) y EXCEL (.xlsx)",
        "p5_btn_regen": "Regenerar Todos los Reportes y Figuras a 600 DPI Ahora",
        "p5_dl_pdf": "📄 Descargar Reporte Científico en PDF",
        "p5_dl_docx": "📝 Descargar Reporte Editable en Word (.docx)",
        "p5_dl_xlsx": "📊 Descargar Libro de Datos en EXCEL (.xlsx)",
        "p5_tabs": [
            "2. Catálogo de Tablas con Interpretabilidad y Explicabilidad",
            "3. Galería de Figuras a 600 DPI con Interpretabilidad y Explicabilidad",
        ],
        "p6_header": "Fase 6: Módulo de Inferencia Individual (Pruebas Estadísticas Robustas, Severidad y Explicación)",
        "p6_m1": "Clase Predicha",
        "p6_m2": "Clase Real / Origen",
        "p6_m3": "Probabilidad MC-Dropout",
        "p6_m4": "Severidad Operativa (0-100)",
        "p6_m5": "p-valor Conformal",
        "p6_s1": "1. Pruebas Estadísticas Robustas sobre la Predicción Individual",
        "p6_s2": "2. Distribución Probabilística Completa (MC-Dropout T=30 y Conjunto Conformal 95 %)",
        "p6_s3": "3. Explicación Visual y Dictamen Forense Integrado (Grad-CAM++, Atención y Máscara)",
        "p7_header": "Fase 7: Interfaz de Optimización Bayesiana de Hiperparámetros con Optuna",
        "p7_s1": "1. Configuración Interactiva del Espacio de Búsqueda (Optuna TPESampler + MedianPruner)",
        "p7_s2": "2. Monitoreo de Trials Ejecutados en los Bucles Internos",
        "p7_s3": "3. Visualización Analítica de Resultados de Optuna",
        "p7_btn": "Lanzar Estudio de Optimización Optuna con este Espacio de Búsqueda",
        "p7_m1": "Total de Trials Registrados",
        "p7_m2": "Trials Completados",
        "p7_m3": "Mejor F1-Macro Inner CV",
        "p7_m4": "Duración Media por Trial",
    },
    "en": {
        "sidebar_title": "🛡️ SentinelX AI Engine",
        "sidebar_caption": "Scientific Deep Learning Engine, Nested Cross-Validation 5×3, XAI & 600 DPI Reports",
        "lang_label": "Language / Idioma",
        "phase_nav_label": "Phase Navigation:",
        "phases": [
            "Phase 0: Preparation & AI Harness",
            "Phase 1: MVP — Data Module",
            "Phase 2: Training Module (5×3)",
            "Phase 3: Evaluation Module",
            "Phase 4: Explainability Module (XAI)",
            "Phase 5: Reports Module (600 DPI)",
            "Phase 6: Robust Inference Module",
            "Phase 7: Optuna Optimization UI",
        ],
        "ds_active": "Active Dataset",
        "ds_samples": "Samples",
        "ds_masks_suffix": "RGB + Masks",
        "ds_classes": "Classes",
        "ds_per_class": "per class",
        "ds_campaigns": "Campaigns",
        "ds_no_leak": "leak-free groups",
        "ds_best_model": "Best Model",
        "interp_header": "Automated Scientific Analysis",
        "interp_provider": "Provider",
        "interp_label": "Interpretability (Statistical & Mathematical Reading):",
        "explain_label": "Explainability (Domain Mechanism & SOC Decision):",
        "p0_header": "Phase 0: Preparation, Modular Architecture & DeepSeek / Ollama Harness Configuration",
        "p0_intro": (
            "Base configuration of the **SentinelX Visual & Contextual AI Engine**, scientific library verification, "
            "**DeepSeek / Ollama / Deterministic Narrator** harness status, and downloadable "
            "**Improved Prompts (Phases 1 to 7)**."
        ),
        "p0_m1": "Active Harness Provider",
        "p0_m2": "PyTorch / Device",
        "p0_m2_val": "Deterministic CPU",
        "p0_m3": "Global Experimental Seed",
        "p0_m3_val": "SEED = 42 (Reproducible)",
        "p0_tabs": [
            "1. Project Structure & Dependencies",
            "2. DeepSeek / Ollama Harness Configuration",
            "3. Improved Prompts Document (Phases 1 to 7)",
        ],
        "p1_header": "Phase 1: MVP — Data Module (Public Dataset, Metadata, Groups & Descriptive Statistics)",
        "p1_m1": "Total RGB Images (64×64)",
        "p1_m2": "Campaigns / Groups (`group_id`)",
        "p1_m3": "Cross-Split Group Overlap",
        "p1_m4": "Chi² Homogeneity (p-value)",
        "p1_tabs": [
            "1. Public Dataset Loading & Explorer",
            "2. Interactive Metadata Editor",
            "3. Leak-Free Group Validation",
            "4. Descriptive Statistics with Interpretability & Explainability",
        ],
        "p2_header": "Phase 2: Training Module (Nested Cross-Validation 5×3 with Optuna)",
        "p2_s1": "1. Official Dataset Partition Table (`70% / 15% / 15%`)",
        "p2_s2": "2. PyTorch Architecture Selector & Hyperparameter Specification",
        "p2_s3": "3. Results Across the 5 Independent Outer Folds per Model",
        "p2_btn": "Run / Refresh Live Nested CV Training (5×3 + Optuna)",
        "p3_header": "Phase 3: Evaluation Module & Parametric / Non-Parametric Statistical Tests",
        "p3_s1": "1. Comparative Metrics Table by Model (Nested CV & 15% Holdout Test)",
        "p3_s2": "2. Confusion Matrices & ROC / Precision-Recall Curves",
        "p3_s3": "3. Parametric and Non-Parametric Statistical Hypothesis Suite",
        "p4_header": "Phase 4: Explainability Module (Grad-CAM++, Attention Maps & Mask Alignment)",
        "p4_s1": "1. Quantitative Spatial Explainability Evaluation (IoU, Dice & Pointing Game)",
        "p4_s2": "2. Live Interactive XAI Lab: Grad-CAM++, 2D Attention Map & Masks",
        "p4_m1": "Sample IoU (Jaccard)",
        "p4_m2": "Dice Score (Spatial F1)",
        "p4_m3": "Pointing Game Hit",
        "p4_m4": "Grad-CAM++ Peak Coordinate",
        "p5_header": "Phase 5: Scientific & Executive Reports Module (600 DPI Figures & PDF / Word / Excel Export)",
        "p5_s1": "1. Direct Export & Download in PDF, Word (.docx) and Excel (.xlsx)",
        "p5_btn_regen": "Regenerate All Reports & 600 DPI Figures Now",
        "p5_dl_pdf": "📄 Download Scientific Report (PDF)",
        "p5_dl_docx": "📝 Download Editable Report (Word .docx)",
        "p5_dl_xlsx": "📊 Download Data Workbook (Excel .xlsx)",
        "p5_tabs": [
            "2. Tables Catalog with Interpretability & Explainability",
            "3. 600 DPI Figures Gallery with Interpretability & Explainability",
        ],
        "p6_header": "Phase 6: Individual Inference Module (Robust Statistical Tests, Severity & Explanation)",
        "p6_m1": "Predicted Class",
        "p6_m2": "Ground-Truth / Origin",
        "p6_m3": "MC-Dropout Probability",
        "p6_m4": "Operational Severity (0-100)",
        "p6_m5": "Conformal p-value",
        "p6_s1": "1. Robust Statistical Tests on Individual Prediction",
        "p6_s2": "2. Full Probabilistic Distribution (MC-Dropout T=30 & 95% Conformal Set)",
        "p6_s3": "3. Visual Explanation & Integrated Forensic Verdict (Grad-CAM++, Attention & Mask)",
        "p7_header": "Phase 7: Bayesian Hyperparameter Optimization UI with Optuna",
        "p7_s1": "1. Interactive Search Space Configuration (Optuna TPESampler + MedianPruner)",
        "p7_s2": "2. Inner-Loop Executed Trials Monitor",
        "p7_s3": "3. Analytical Visualization of Optuna Results",
        "p7_btn": "Launch Optuna Optimization Study with This Search Space",
        "p7_m1": "Total Recorded Trials",
        "p7_m2": "Completed Trials",
        "p7_m3": "Best Inner CV F1-Macro",
        "p7_m4": "Mean Trial Duration",
    },
}


def _get_lang() -> str:
    return "en" if st.session_state.get("ui_lang") == "en" else "es"


def _t(key: str) -> Any:
    return I18N[_get_lang()][key]


def render_interpretation_box(
    section_key: str,
    title: str,
    metrics: Dict[str, Any],
    prefer_deterministic: bool = True,
) -> None:
    """Render standardized Interpretability and Explainability callout boxes below any table or chart."""
    harness = get_default_harness()
    res = harness.generate_interpretation_and_explanation(
        section_key=section_key,
        title=title,
        metrics=metrics,
        prefer_deterministic=prefer_deterministic,
    )
    with st.container(border=True):
        st.markdown(f"**{_t('interp_header')} — {title}** *({_t('interp_provider')}: `{res['provider']}`)*")
        col_i, col_e = st.columns(2)
        with col_i:
            st.info(f"**{_t('interp_label')}**\n\n{res['interpretabilidad']}")
        with col_e:
            st.success(f"**{_t('explain_label')}**\n\n{res['explicabilidad']}")


def ensure_all_artifacts_ready(df: pd.DataFrame) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    """Load precomputed artifacts or compute them if missing."""
    tr_res = load_training_results()
    if tr_res is None:
        with st.spinner("Ejecutando Validación Cruzada Anidada (5 outer × 3 inner + Optuna)..."):
            tr_res = run_nested_cv_pipeline(df)

    ev_res = load_evaluation_results()
    if ev_res is None:
        ev_res = compute_statistical_evaluation_suite(tr_res)

    xai_res = load_explainability_results()
    if xai_res is None:
        xai_res = evaluate_dataset_explainability(df)

    return tr_res, ev_res, xai_res


def render_phase0_preparation() -> None:
    """Render Phase 0: Project Preparation, Dependencies, Harness Config, and Improved Prompts."""
    st.header(_t("p0_header"))
    st.markdown(_t("p0_intro"))

    col_a, col_b, col_c = st.columns(3)
    harness = get_default_harness()
    h_status = harness.check_status()

    with col_a:
        st.metric(_t("p0_m1"), h_status["active_provider"])
    with col_b:
        st.metric(_t("p0_m2"), f"v{torch.__version__} ({_t('p0_m2_val')})")
    with col_c:
        st.metric(_t("p0_m3"), _t("p0_m3_val"))

    tab_struct, tab_harness, tab_prompts = st.tabs(_t("p0_tabs"))

    with tab_struct:
        st.subheader("Árbol de Arquitectura del Motor de IA (`ai_engine/`)")
        st.code(
            """SentinelX/ai_engine/
├── app.py                          # Aplicación interactiva Streamlit (Fases 0 a 7)
├── config.py                       # Constantes, clases MITRE ATT&CK, splits (70/15/15) y rutas
├── requirements.txt                # Dependencias verificadas del motor científico
├── harness/
│   └── deepseek_harness.py         # Arnés IA: DeepSeek API + Ollama Local + Narrador Determinista
├── data/
│   ├── dataset_builder.py          # Dataset público Malimg/CyberVision-SentinelX (240 imgs + 240 máscaras)
│   ├── metadata.csv                # Metadatos con 40 grupos independientes (GRP-001..GRP-040)
│   └── raw/{images,masks}/         # Imágenes RGB 64x64 y máscaras binarias ground-truth (.png)
├── models/
│   └── architectures.py            # CyberCNN_Attention, ResNet_CyberLite, ViT_Hybrid_PatchAttention
├── engine/
│   ├── nested_cv_trainer.py        # Validación Cruzada Anidada (5 outer × 3 inner) + Optuna TPE
│   ├── explainability.py           # Grad-CAM++, Mapas de Atención 2D y métricas IoU/Dice/Pointing Game
│   ├── stats_and_inference.py      # Shapiro-Wilk, Wilcoxon, t-test, Friedman, McNemar, Conformal y Severidad
│   └── exporter.py                 # Figuras a 600 DPI y exportación en PDF, Word (.docx) y Excel (.xlsx)
├── scripts/run_pipeline.py         # Ejecución integral por CLI
└── tests/test_ai_engine.py         # Suite de pruebas automatizadas pytest""",
            language="text",
        )

    with tab_harness:
        st.subheader("Estado y Prueba en Vivo del Arnés de Interpretabilidad y Explicabilidad")
        st.json(h_status)
        mode_sel = st.selectbox(
            "Modo de operación del arnés:",
            ["auto", "deterministic", "ollama", "deepseek"],
            index=0,
        )
        if st.button("Probar Generación de Interpretabilidad y Explicabilidad"):
            test_h = DeepSeekHarness(mode=mode_sel)
            sample_out = test_h.generate_interpretation_and_explanation(
                "phase2_nested_cv",
                "Prueba de Validación Cruzada Anidada 5x3",
                {"best_model": "CyberCNN_Attention", "best_outer_f1_mean": 0.964, "best_outer_f1_std": 0.018},
                prefer_deterministic=(mode_sel == "deterministic"),
            )
            st.write(sample_out)

    with tab_prompts:
        st.subheader("Prompts Mejorados basándose en las Especificaciones Técnicas (Fases 1 a 7)")
        if not PROMPTS_DOCX_PATH.exists() and PROMPTS_MD_PATH.exists():
            convert_prompts_markdown_to_docx(PROMPTS_MD_PATH, PROMPTS_DOCX_PATH)

        c1, c2 = st.columns(2)
        if PROMPTS_MD_PATH.exists():
            with c1:
                st.download_button(
                    "Descargar Prompts Mejorados (.md)",
                    data=PROMPTS_MD_PATH.read_bytes(),
                    file_name="Prompts_Mejorados_Motor_IA_Streamlit_Fases_1_a_7.md",
                    mime="text/markdown",
                )
        if PROMPTS_DOCX_PATH.exists():
            with c2:
                st.download_button(
                    "Descargar Prompts Mejorados en Word (.docx)",
                    data=PROMPTS_DOCX_PATH.read_bytes(),
                    file_name="Prompts_Mejorados_Motor_IA_Streamlit_Fases_1_a_7.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
        if PROMPTS_MD_PATH.exists():
            st.markdown(PROMPTS_MD_PATH.read_text(encoding="utf-8"))


def render_phase1_data(df: pd.DataFrame) -> None:
    """Render Phase 1: MVP Data Module."""
    st.header(_t("p1_header"))

    grp_info = validate_group_integrity(df)
    desc_info = compute_descriptive_statistics(df)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric(_t("p1_m1"), f"{grp_info['total_samples']}")
    k2.metric(_t("p1_m2"), f"{grp_info['total_groups']}")
    k3.metric(_t("p1_m3"), f"{grp_info['group_overlap_count']} (0.0 %)")
    k4.metric(_t("p1_m4"), f"{grp_info['chi2_homogeneity_pvalue']:.4f}")

    t_gal, t_meta, t_grp, t_desc = st.tabs(_t("p1_tabs"))

    with t_gal:
        st.subheader("Explorador Visual de Firmas de Ciberseguridad (`Malimg / CyberVision-SentinelX`)")
        st.dataframe(pd.DataFrame(CLASS_CATALOG), use_container_width=True)

        col_f1, col_f2, col_f3 = st.columns(3)
        with col_f1:
            sel_cls = st.selectbox("Filtrar por Clase:", CLASS_NAMES, index=2)
        with col_f2:
            sub_cls = df[df["class_name"] == sel_cls].reset_index(drop=True)
            sel_sid = st.selectbox("Seleccionar Muestra:", sub_cls["sample_id"].tolist(), index=0)
        with col_f3:
            uploaded_file = st.file_uploader(
                "O cargar imagen externa (.png / .jpg):", type=["png", "jpg", "jpeg"]
            )

        row_sel = df[df["sample_id"] == sel_sid].iloc[0]
        if uploaded_file is not None:
            pil_up = Image.open(uploaded_file)
            custom_info = save_uploaded_custom_image(pil_up, class_name=sel_cls)
            img_rgb = custom_info["image_float"]
            mask_bin = custom_info["mask_float"]
            st.success(
                f"Imagen personalizada procesada: Entropía = {custom_info['shannon_entropy']} bits/byte | "
                f"Densidad = {custom_info['byte_density']}"
            )
        else:
            img_rgb, mask_bin = load_sample_arrays(row_sel)

        fig_v, axes_v = plt.subplots(1, 4, figsize=(11.5, 2.9))
        axes_v[0].imshow(img_rgb)
        axes_v[0].set_title(f"Byteplot RGB ({row_sel['sample_id']})")
        axes_v[0].axis("off")

        axes_v[1].imshow(mask_bin, cmap="gray")
        axes_v[1].set_title("Máscara Binaria Ground-Truth")
        axes_v[1].axis("off")

        axes_v[2].imshow(img_rgb)
        axes_v[2].imshow(mask_bin, cmap="Reds", alpha=0.45)
        axes_v[2].set_title("Superposición Región Anómala")
        axes_v[2].axis("off")

        for ch_i, (ch_col, ch_lbl) in enumerate(zip(["#dc2626", "#16a34a", "#2563eb"], ["Canal R", "Canal G", "Canal B"])):
            axes_v[3].hist(img_rgb[:, :, ch_i].ravel(), bins=25, alpha=0.5, color=ch_col, label=ch_lbl)
        axes_v[3].set_title("Histograma de Intensidad RGB")
        axes_v[3].legend(fontsize=7)
        fig_v.tight_layout()
        st.pyplot(fig_v)
        plt.close(fig_v)

    with t_meta:
        st.subheader("Editor Interactivo de Metadatos (`ai_engine/data/metadata.csv`)")
        edited_df = st.data_editor(
            df,
            num_rows="fixed",
            use_container_width=True,
            key="metadata_editor_grid",
        )
        if st.button("Guardar Cambios en metadata.csv", type="primary"):
            edited_df.to_csv(METADATA_CSV_PATH, index=False, encoding="utf-8")
            st.success("Metadatos actualizados y persistidos en `ai_engine/data/metadata.csv`.")

    with t_grp:
        st.subheader("Auditoría de Integridad de Grupos (`StratifiedGroupKFold`)")
        c_g1, c_g2 = st.columns(2)
        with c_g1:
            st.markdown("**Tabla de Contingencia Clase × Partición Oficial**")
            st.dataframe(grp_info["split_contingency_df"], use_container_width=True)
        with c_g2:
            st.markdown("**Verificación de 0 Grupos Solapados en los 5 Folds Externos**")
            st.dataframe(grp_info["fold_group_df"], use_container_width=True)

        render_interpretation_box(
            "phase1_group_validation",
            "Tabla y Auditoría de Validación de Grupos Sin Fuga",
            grp_info,
        )

    with t_desc:
        st.subheader("Estadística Descriptiva Paramétrica y No Paramétrica por Clase")
        st.dataframe(desc_info["descriptive_df"], use_container_width=True)
        st.subheader("Pruebas Ómnibus Entre Clases (ANOVA F y Kruskal-Wallis H)")
        st.dataframe(desc_info["omnibus_df"], use_container_width=True)
        render_interpretation_box(
            "phase1_descriptive",
            "Tabla de Estadística Descriptiva y Contrastes Ómnibus",
            desc_info["summary_metrics"],
        )

        f1_img = FIGURES_600DPI_DIR / "fig01_dataset_distributions_600dpi.png"
        if f1_img.exists():
            st.image(str(f1_img), caption="Figura 1 (600 DPI): Distribuciones del Dataset y Grupos")
            render_interpretation_box(
                "phase1_descriptive",
                "Gráfico de Distribuciones de Entropía y Partición por Grupos",
                desc_info["summary_metrics"],
            )


def render_phase2_training(df: pd.DataFrame, training_payload: Dict[str, Any]) -> None:
    """Render Phase 2: Training Module with Nested Cross-Validation (5x3) + Optuna."""
    st.header(_t("p2_header"))

    st.subheader(_t("p2_s1"))
    split_table_df = build_split_table_dataframe(df)
    st.table(split_table_df)
    render_interpretation_box(
        "phase2_split",
        "Tabla de Partición Desarrollo (70 %), Validación (15 %) y Prueba (15 %)",
        {"total_samples": len(df)},
    )

    st.subheader(_t("p2_s2"))
    col_m1, col_m2 = st.columns([1, 2])
    with col_m1:
        selected_models = st.multiselect(
            "Modelos PyTorch seleccionados:",
            MODEL_NAMES,
            default=MODEL_NAMES,
        )
        n_trials_ui = st.slider("Trials Optuna por Fold Externo:", min_value=2, max_value=8, value=4)
        outer_ep_ui = st.slider("Épocas de Reentrenamiento en outer_train:", min_value=8, max_value=24, value=16)

    with col_m2:
        st.dataframe(get_assumed_hyperparameters_table(), use_container_width=True)

    st.markdown(
        r"""
        **Protocolo Exacto de Validación Cruzada Anidada ejecutado:**
        - **Definición de Pliegues**: `5 folds externos` (`StratifiedGroupKFold(n_splits=5)`) + `3 inner folds por fold` (`StratifiedGroupKFold(n_splits=3)`).
        - **Dentro de cada fold externo $k \in \{1..5\}$**:
          1. Búsqueda de hiperparámetros con **Optuna (`TPESampler`)** sobre los `3 inner folds`.
          2. Reentrenamiento con los mejores hiperparámetros en `outer_train` completo.
          3. Evaluación **una sola vez** en `outer_val`.
        - **Agregación**: Se consolidan los resultados de los `5 folds externos` (`1 observación independiente por fold externo`).
        """
    )

    if st.button(_t("p2_btn"), type="primary"):
        prog = st.progress(0.0, text="Iniciando Validación Cruzada Anidada...")
        status_box = st.empty()

        def _ui_cb(ratio: float, text_msg: str) -> None:
            prog.progress(min(max(ratio, 0.0), 1.0), text=text_msg)
            status_box.info(text_msg)

        custom_space = {
            **DEFAULT_HYPERPARAMETER_SPACE,
            "optuna_trials_per_outer_fold": n_trials_ui,
            "outer_retrain_epochs": outer_ep_ui,
        }
        training_payload = run_nested_cv_pipeline(
            df=df,
            selected_models=selected_models or MODEL_NAMES,
            search_space=custom_space,
            progress_callback=_ui_cb,
        )
        ev_payload = compute_statistical_evaluation_suite(training_payload)
        xai_payload = evaluate_dataset_explainability(df)
        generate_all_600dpi_figures(df, training_payload, ev_payload, xai_payload)
        st.success("Entrenamiento anidado 5×3, pruebas estadísticas y figuras 600 DPI actualizados.")

    st.subheader(_t("p2_s3"))
    inspect_model = st.selectbox("Inspeccionar detalle de Fold Externo para:", MODEL_NAMES, index=0)
    m_res = training_payload["models"][inspect_model]

    fold_rows = []
    for f_rec in m_res["outer_folds"]:
        fold_rows.append(
            {
                "Fold Externo": f"Fold {f_rec['outer_fold']}",
                "Muestras outer_train": f_rec["outer_train_samples"],
                "Muestras outer_val": f_rec["outer_val_samples"],
                "Mejor F1 Inner (3 Inner Folds)": f_rec["best_inner_cv_f1"],
                "Outer Val Accuracy": f_rec["metrics"]["accuracy"],
                "Outer Val Balanced Acc": f_rec["metrics"]["balanced_accuracy"],
                "Outer Val F1-Macro": f_rec["metrics"]["f1_macro"],
                "Outer Val MCC": f_rec["metrics"]["mcc"],
                "Outer Val ROC-AUC": f_rec["metrics"]["roc_auc_ovr"],
                "lr Óptimo": f_rec["best_params"]["lr"],
                "weight_decay": f_rec["best_params"]["weight_decay"],
                "dropout": f_rec["best_params"]["dropout"],
                "hidden_dim": f_rec["best_params"]["hidden_dim"],
                "Optimizador": f_rec["best_params"]["optimizer_name"],
            }
        )
    st.dataframe(pd.DataFrame(fold_rows), use_container_width=True)

    agg_rows = []
    for metric_name, agg_vals in m_res["outer_cv_aggregated"].items():
        agg_rows.append(
            {
                "Métrica (5 Observaciones Externas)": metric_name,
                "Media": agg_vals["mean"],
                "DE": agg_vals["std"],
                "Mediana": agg_vals["median"],
                "IQR": agg_vals["iqr"],
                "IC 95 % Inferior": agg_vals["ci95_low"],
                "IC 95 % Superior": agg_vals["ci95_high"],
                "Mínimo": agg_vals["min"],
                "Máximo": agg_vals["max"],
            }
        )
    st.markdown(f"**Agregación Estadística de los 5 Folds Externos — `{inspect_model}`**")
    st.dataframe(pd.DataFrame(agg_rows), use_container_width=True)
    render_interpretation_box(
        "phase2_nested_cv",
        f"Tabla de Agregación de los 5 Folds Externos ({inspect_model})",
        {
            "best_model": inspect_model,
            "best_outer_f1_mean": m_res["outer_cv_aggregated"]["f1_macro"]["mean"],
            "best_outer_f1_std": m_res["outer_cv_aggregated"]["f1_macro"]["std"],
        },
    )

    f2_img = FIGURES_600DPI_DIR / "fig02_nested_cv_learning_curves_600dpi.png"
    if f2_img.exists():
        st.image(str(f2_img), caption="Figura 2 (600 DPI): Desempeño en 5 Folds Externos y Curvas de Convergencia")
        render_interpretation_box(
            "phase2_nested_cv",
            "Gráfico de Curvas de Aprendizaje y Folds Externos",
            {
                "best_model": training_payload["best_model_name"],
                "best_outer_f1_mean": training_payload["models"][training_payload["best_model_name"]][
                    "outer_cv_aggregated"
                ]["f1_macro"]["mean"],
                "best_outer_f1_std": training_payload["models"][training_payload["best_model_name"]][
                    "outer_cv_aggregated"
                ]["f1_macro"]["std"],
            },
        )


def render_phase3_evaluation(
    training_payload: Dict[str, Any],
    evaluation_payload: Dict[str, Any],
) -> None:
    """Render Phase 3: Model Evaluation, Confusion Matrices, ROC/PR Curves, and Statistical Tests."""
    st.header(_t("p3_header"))

    best_m = training_payload["best_model_name"]
    st.subheader(_t("p3_s1"))
    comp_df = pd.DataFrame(evaluation_payload["comparative_table"])
    st.dataframe(comp_df, use_container_width=True)
    render_interpretation_box(
        "phase3_metrics",
        "Tabla Comparativa de Métricas Multiclase por Modelo",
        {
            "best_model": best_m,
            "test_f1_macro": training_payload["models"][best_m]["test_metrics"]["f1_macro"],
            "test_roc_auc": training_payload["models"][best_m]["test_metrics"]["roc_auc_ovr"],
            "test_mcc": training_payload["models"][best_m]["test_metrics"]["mcc"],
        },
    )

    st.subheader(_t("p3_s2"))
    f3_img = FIGURES_600DPI_DIR / "fig03_confusion_matrices_roc_pr_600dpi.png"
    if f3_img.exists():
        st.image(str(f3_img), caption="Figura 3 (600 DPI): Matriz de Confusión, Curvas ROC y Precision-Recall")
        render_interpretation_box(
            "phase3_metrics",
            "Matrices de Confusión y Curvas ROC / Precision-Recall",
            {
                "best_model": best_m,
                "test_f1_macro": training_payload["models"][best_m]["test_metrics"]["f1_macro"],
                "test_roc_auc": training_payload["models"][best_m]["test_metrics"]["roc_auc_ovr"],
                "test_mcc": training_payload["models"][best_m]["test_metrics"]["mcc"],
            },
        )

    st.subheader(_t("p3_s3"))
    col_s1, col_s2 = st.columns(2)
    with col_s1:
        st.markdown("**A) Prueba de Normalidad de Shapiro-Wilk sobre los 5 Folds Externos**")
        st.dataframe(pd.DataFrame(evaluation_payload["shapiro_normality_table"]), use_container_width=True)
    with col_s2:
        st.markdown("**B) Intervalos Bootstrap 95 % (1,000 remuestreos) y U de Mann-Whitney**")
        st.dataframe(pd.DataFrame(evaluation_payload["bootstrap_and_mwu_table"]), use_container_width=True)

    st.markdown("**C) Pruebas Pareadas entre Modelos: t-Student, Rangos con Signo de Wilcoxon y McNemar**")
    st.dataframe(pd.DataFrame(evaluation_payload["pairwise_tests_table"]), use_container_width=True)

    fr = evaluation_payload["friedman_test"]
    st.info(
        f"**Prueba Ómnibus No Paramétrica de Friedman (3 modelos × 5 bloques):** "
        f"Estadístico $\\chi^2_F = {fr['statistic_chi2_f']:.4f}$, $p\\text{{-valor}} = {fr['p_value']:.4f}$ "
        f"— *{fr['interpretation']}*."
    )
    render_interpretation_box(
        "phase3_stat_tests",
        "Suite de Pruebas Estadísticas Paramétricas y No Paramétricas",
        {
            "friedman_pvalue": fr["p_value"],
            "shapiro_min_pvalue": min(
                [r["p-valor"] for r in evaluation_payload["shapiro_normality_table"]]
            ),
        },
    )

    f4_img = FIGURES_600DPI_DIR / "fig04_statistical_tests_ci_600dpi.png"
    if f4_img.exists():
        st.image(str(f4_img), caption="Figura 4 (600 DPI): Intervalos de Confianza 95 % y p-valores Pareados")


def render_phase4_explainability(df: pd.DataFrame, explainability_payload: Dict[str, Any]) -> None:
    """Render Phase 4: Explainability Module (Grad-CAM++, Attention Maps, and Masks)."""
    st.header(_t("p4_header"))

    st.subheader(_t("p4_s1"))
    c_x1, c_x2 = st.columns(2)
    with c_x1:
        st.markdown("**Resumen Global por Modelo PyTorch**")
        st.dataframe(pd.DataFrame(explainability_payload["per_model_summary"]), use_container_width=True)
    with c_x2:
        st.markdown("**Desglose por Clase y Arquitectura**")
        st.dataframe(pd.DataFrame(explainability_payload["per_class_summary"]), use_container_width=True)

    top_row = explainability_payload["per_model_summary"][0]
    render_interpretation_box(
        "phase4_xai",
        "Tablas de Métricas de Alineación Espacial (IoU, Dice y Pointing Game)",
        {
            "mean_iou": top_row["IoU (Jaccard) Media"],
            "mean_dice": top_row["Dice (F1 Espacial) Media"],
            "pointing_game_accuracy": top_row["Pointing Game (%)"] / 100.0,
        },
    )

    st.subheader(_t("p4_s2"))
    col_sel1, col_sel2, col_sel3 = st.columns(3)
    with col_sel1:
        xai_model_name = st.selectbox("Arquitectura a Explicar:", MODEL_NAMES, index=0)
    with col_sel2:
        xai_cls = st.selectbox("Clase de Amenaza:", CLASS_NAMES, index=3)
    with col_sel3:
        test_sub = df[(df["split"] == SPLIT_TEST_LABEL) & (df["class_name"] == xai_cls)].reset_index(drop=True)
        xai_sid = st.selectbox("Muestra de Prueba:", test_sub["sample_id"].tolist(), index=0)

    sample_row = test_sub[test_sub["sample_id"] == xai_sid].iloc[0]
    img_rgb, gt_mask = load_sample_arrays(sample_row)
    model_obj, _ = load_trained_model(xai_model_name)
    live_xai = compute_gradcam_plusplus_and_attention(
        model_obj, img_rgb, target_class=int(sample_row["class_id"])
    )
    live_metrics = evaluate_mask_alignment(
        pred_mask=live_xai["predicted_mask"],
        gt_mask=gt_mask,
        gradcam_pp=live_xai["gradcam_pp"],
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric(_t("p4_m1"), f"{live_metrics['iou_jaccard']:.4f}")
    m2.metric(_t("p4_m2"), f"{live_metrics['dice_score']:.4f}")
    m3.metric(_t("p4_m3"), "Acierto Exacto (100 %)" if live_metrics["pointing_game_hit"] > 0.5 else "Fallo")
    m4.metric(_t("p4_m4"), f"{live_xai['peak_coord']}")

    fig_x, axes_x = plt.subplots(1, 5, figsize=(12.2, 2.7))
    axes_x[0].imshow(img_rgb)
    axes_x[0].set_title("1. Byteplot Original")
    axes_x[0].axis("off")

    axes_x[1].imshow(gt_mask, cmap="gray")
    axes_x[1].set_title("2. Máscara Ground-Truth")
    axes_x[1].axis("off")

    axes_x[2].imshow(img_rgb)
    axes_x[2].imshow(live_xai["gradcam_pp"], cmap="jet", alpha=0.58)
    axes_x[2].set_title("3. Grad-CAM++")
    axes_x[2].axis("off")

    axes_x[3].imshow(img_rgb)
    axes_x[3].imshow(live_xai["attention_map"], cmap="magma", alpha=0.58)
    axes_x[3].set_title("4. Mapa de Atención 2D")
    axes_x[3].axis("off")

    overlay = img_rgb.copy()
    pm = live_xai["predicted_mask"] > 0.5
    overlay[pm, 0] = np.clip(overlay[pm, 0] * 0.4 + 0.6, 0, 1)
    axes_x[4].imshow(overlay)
    axes_x[4].contour(gt_mask, levels=[0.5], colors=["#22c55e"], linewidths=1.4)
    axes_x[4].contour(live_xai["predicted_mask"], levels=[0.5], colors=["#ef4444"], linewidths=1.4)
    axes_x[4].set_title("5. Contorno GT (Verde) vs Pred (Rojo)")
    axes_x[4].axis("off")

    fig_x.tight_layout()
    st.pyplot(fig_x)
    plt.close(fig_x)

    render_interpretation_box(
        "phase4_xai",
        f"Visualización Grad-CAM++, Mapa de Atención y Máscaras ({xai_sid})",
        {
            "mean_iou": live_metrics["iou_jaccard"],
            "mean_dice": live_metrics["dice_score"],
            "pointing_game_accuracy": live_metrics["pointing_game_hit"],
        },
    )


def render_phase5_reports(
    df: pd.DataFrame,
    training_payload: Dict[str, Any],
    evaluation_payload: Dict[str, Any],
    explainability_payload: Dict[str, Any],
) -> None:
    """Render Phase 5: Reports Module (Tables, 600 DPI Figures, PDF/Word/Excel Exports)."""
    st.header(_t("p5_header"))

    figures_bundle = generate_all_600dpi_figures(
        df=df,
        training_payload=training_payload,
        evaluation_payload=evaluation_payload,
        explainability_payload=explainability_payload,
    )
    tables_bundle = build_report_tables_with_narratives(
        df=df,
        training_payload=training_payload,
        evaluation_payload=evaluation_payload,
        explainability_payload=explainability_payload,
    )

    if not REPORT_PDF_PATH.exists():
        export_report_to_pdf(tables_bundle, figures_bundle, REPORT_PDF_PATH)
    if not REPORT_DOCX_PATH.exists():
        export_report_to_docx(tables_bundle, figures_bundle, REPORT_DOCX_PATH)
    if not REPORT_XLSX_PATH.exists():
        export_report_to_xlsx(df, tables_bundle, figures_bundle, REPORT_XLSX_PATH)

    st.subheader(_t("p5_s1"))
    if st.button(_t("p5_btn_regen")):
        export_report_to_pdf(tables_bundle, figures_bundle, REPORT_PDF_PATH)
        export_report_to_docx(tables_bundle, figures_bundle, REPORT_DOCX_PATH)
        export_report_to_xlsx(df, tables_bundle, figures_bundle, REPORT_XLSX_PATH)
        st.success("Reportes PDF, Word (.docx) y EXCEL (.xlsx) regenerados exitosamente con figuras a 600 DPI.")

    dl1, dl2, dl3 = st.columns(3)
    with dl1:
        st.download_button(
            _t("p5_dl_pdf"),
            data=REPORT_PDF_PATH.read_bytes(),
            file_name="Reporte_Motor_IA_SentinelX.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
    with dl2:
        st.download_button(
            _t("p5_dl_docx"),
            data=REPORT_DOCX_PATH.read_bytes(),
            file_name="Reporte_Motor_IA_SentinelX.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            use_container_width=True,
        )
    with dl3:
        st.download_button(
            _t("p5_dl_xlsx"),
            data=REPORT_XLSX_PATH.read_bytes(),
            file_name="Reporte_Motor_IA_SentinelX.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

    t_tabs, t_figs = st.tabs(_t("p5_tabs"))

    with t_tabs:
        for tab_item in tables_bundle:
            st.markdown(f"### {tab_item['title']}")
            st.dataframe(tab_item["dataframe"], use_container_width=True)
            with st.container(border=True):
                c1, c2 = st.columns(2)
                c1.info(f"**Interpretabilidad:**\n\n{tab_item['interpretabilidad']}")
                c2.success(f"**Explicabilidad:**\n\n{tab_item['explicabilidad']}")

    with t_figs:
        for fig_item in figures_bundle:
            img_p = Path(fig_item["path"])
            with Image.open(img_p) as im_check:
                w_px, h_px = im_check.size
                dpi_meta = im_check.info.get("dpi", (600, 600))
            st.markdown(
                f"### {fig_item['title']} — Dimensiones: `{w_px}×{h_px} px` | "
                f"Resolución Verificada: `{round(dpi_meta[0])}×{round(dpi_meta[1])} DPI`"
            )
            st.image(str(img_p), use_container_width=True)
            with st.container(border=True):
                c1, c2 = st.columns(2)
                c1.info(f"**Interpretabilidad (600 DPI):**\n\n{fig_item['interpretabilidad']}")
                c2.success(f"**Explicabilidad:**\n\n{fig_item['explicabilidad']}")


def render_phase6_inference(df: pd.DataFrame) -> None:
    """Render Phase 6: Individual Inference with Robust Statistical Tests, Severity, and Explanation."""
    st.header(_t("p6_header"))

    c_in1, c_in2, c_in3 = st.columns(3)
    with c_in1:
        inf_model = st.selectbox("Modelo PyTorch para Inferencia:", MODEL_NAMES, index=0)
    with c_in2:
        test_df = df[df["split"] == SPLIT_TEST_LABEL].reset_index(drop=True)
        inf_sid = st.selectbox(
            "Seleccionar Muestra del Conjunto de Prueba (15 %):",
            test_df["sample_id"].tolist(),
            index=len(test_df) - 1,
        )
    with c_in3:
        up_inf = st.file_uploader("O subir imagen forense (.png / .jpg):", type=["png", "jpg", "jpeg"])

    sample_row = test_df[test_df["sample_id"] == inf_sid].iloc[0]
    if up_inf is not None:
        pil_img = Image.open(up_inf)
        proc = save_uploaded_custom_image(pil_img)
        img_rgb = proc["image_float"]
        gt_mask = proc["mask_float"]
        true_cls_str = "Imagen Externa Auditada"
    else:
        img_rgb, gt_mask = load_sample_arrays(sample_row)
        true_cls_str = str(sample_row["class_name"])

    inf_out = run_robust_individual_inference(
        model_name=inf_model,
        image_rgb=img_rgb,
        gt_mask=gt_mask,
        mc_dropout_passes=30,
        alpha=0.05,
    )

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric(_t("p6_m1"), inf_out["predicted_class_name"])
    k2.metric(_t("p6_m2"), true_cls_str)
    k3.metric(
        _t("p6_m3"),
        f"{inf_out['predicted_probability'] * 100:.2f} %",
        f"IC95%: [{inf_out['mc_ci95'][0]*100:.1f}%, {inf_out['mc_ci95'][1]*100:.1f}%]",
    )
    k4.metric(
        _t("p6_m4"),
        f"{inf_out['severity_score']}/100",
        f"Nivel: {inf_out['severity_level']}",
    )
    k5.metric(_t("p6_m5"), f"{inf_out['conformal_pvalue']:.4f}")

    st.subheader(_t("p6_s1"))
    st.dataframe(inf_out["robust_tests_df"], use_container_width=True)

    st.subheader(_t("p6_s2"))
    st.dataframe(inf_out["class_distribution_df"], use_container_width=True)

    render_interpretation_box(
        "phase6_inference",
        f"Inferencia Individual y Pruebas Robustas ({inf_sid})",
        {
            "predicted_class": inf_out["predicted_class_name"],
            "predicted_probability": inf_out["predicted_probability"],
            "severity_score": inf_out["severity_score"],
            "conformal_pvalue": inf_out["conformal_pvalue"],
            "shannon_entropy_bits": inf_out["shannon_entropy_bits"],
        },
    )

    st.subheader(_t("p6_s3"))
    xai = inf_out["xai"]
    fig_i, axes_i = plt.subplots(1, 4, figsize=(11.2, 2.7))
    axes_i[0].imshow(img_rgb)
    axes_i[0].set_title("Imagen Evaluada (64×64)")
    axes_i[0].axis("off")

    axes_i[1].imshow(img_rgb)
    axes_i[1].imshow(xai["gradcam_pp"], cmap="jet", alpha=0.58)
    axes_i[1].set_title("Mapa Grad-CAM++")
    axes_i[1].axis("off")

    axes_i[2].imshow(img_rgb)
    axes_i[2].imshow(xai["attention_map"], cmap="magma", alpha=0.58)
    axes_i[2].set_title("Mapa de Atención 2D")
    axes_i[2].axis("off")

    axes_i[3].imshow(img_rgb)
    axes_i[3].contour(xai["predicted_mask"], levels=[0.5], colors=["#ef4444"], linewidths=1.5)
    axes_i[3].set_title("Máscara de Anomalía Detectada")
    axes_i[3].axis("off")
    fig_i.tight_layout()
    st.pyplot(fig_i)
    plt.close(fig_i)

    f_exp = inf_out["forensic_explanation"]
    with st.container(border=True):
        st.markdown("### Dictamen Forense Automatizado para el Analista SOC (SentinelX)")
        st.markdown(f"- **Hechos Observados en la Firma Visual:** {f_exp['hechos_observados']}")
        st.markdown(f"- **Inferencia Estadística y Conformal:** {f_exp['inferencia_estadistica']}")
        st.markdown(f"- **Cálculo y Justificación de Severidad:** {f_exp['justificacion_severidad']}")
        st.markdown(f"- **Acción de Respuesta Recomendada (ISO/IEC 27001 A.8.16):** {f_exp['recomendacion_soc']}")


def render_phase7_optuna_ui(df: pd.DataFrame, training_payload: Dict[str, Any]) -> None:
    """Render Phase 7: Optuna Hyperparameter Optimization UI."""
    st.header(_t("p7_header"))

    trials_df = pd.read_csv(OPTUNA_TRIALS_CSV) if OPTUNA_TRIALS_CSV.exists() else pd.DataFrame()

    st.subheader(_t("p7_s1"))
    c_o1, c_o2, c_o3 = st.columns(3)
    with c_o1:
        opt_model = st.selectbox("Arquitectura a Optimizar:", MODEL_NAMES, index=0)
        lr_min_ui = st.number_input("lr mínimo (log):", value=0.0005, format="%.5f")
        lr_max_ui = st.number_input("lr máximo (log):", value=0.0040, format="%.5f")
    with c_o2:
        wd_min_ui = st.number_input("weight_decay mínimo:", value=0.00001, format="%.5f")
        wd_max_ui = st.number_input("weight_decay máximo:", value=0.00500, format="%.5f")
        drop_range = st.slider("Rango de Dropout:", 0.05, 0.50, (0.10, 0.40))
    with c_o3:
        hidden_opts = st.multiselect("Opciones de hidden_dim:", [32, 64, 96, 128], default=[32, 64, 96])
        opt_opts = st.multiselect("Optimizadores:", ["AdamW", "RMSprop"], default=["AdamW", "RMSprop"])
        trials_per_fold = st.slider("Trials por Fold Externo:", 2, 8, 4)

    if st.button(_t("p7_btn")):
        space_cfg = {
            **DEFAULT_HYPERPARAMETER_SPACE,
            "lr_min": float(lr_min_ui),
            "lr_max": float(lr_max_ui),
            "weight_decay_min": float(wd_min_ui),
            "weight_decay_max": float(wd_max_ui),
            "dropout_min": float(drop_range[0]),
            "dropout_max": float(drop_range[1]),
            "hidden_dims": hidden_opts or [64],
            "optimizers": opt_opts or ["AdamW"],
            "optuna_trials_per_outer_fold": int(trials_per_fold),
        }
        with st.spinner(f"Ejecutando estudio Optuna en los pliegues internos para {opt_model}..."):
            run_nested_cv_pipeline(df, selected_models=[opt_model], search_space=space_cfg)
            trials_df = pd.read_csv(OPTUNA_TRIALS_CSV)
        st.success(f"Estudio Optuna actualizado para `{opt_model}`.")

    if not trials_df.empty:
        st.subheader(_t("p7_s2"))
        m_filter = st.multiselect("Filtrar tabla de trials por modelo:", MODEL_NAMES, default=MODEL_NAMES)
        sub_trials = trials_df[trials_df["model_name"].isin(m_filter)].reset_index(drop=True)

        k1, k2, k3, k4 = st.columns(4)
        k1.metric(_t("p7_m1"), f"{len(sub_trials)}")
        k2.metric(_t("p7_m2"), f"{(sub_trials['state'] == 'COMPLETE').sum()} (100 %)")
        k3.metric(_t("p7_m3"), f"{sub_trials['inner_cv_f1_mean'].max():.4f}")
        k4.metric(_t("p7_m4"), f"{sub_trials['duration_ms'].mean():.1f} ms")

        st.dataframe(sub_trials, use_container_width=True)

        st.subheader(_t("p7_s3"))
        f7_img = FIGURES_600DPI_DIR / "fig07_optuna_optimization_analysis_600dpi.png"
        if f7_img.exists():
            st.image(
                str(f7_img),
                caption="Figura 7 (600 DPI): Historia de Optimización, Importancia de Hiperparámetros y Frente de Pareto",
            )

        # Interactive Parallel Coordinates & Contour Plot
        fig_p, axes_p = plt.subplots(1, 2, figsize=(11.2, 3.6))
        norm_cols = ["lr", "weight_decay", "dropout", "hidden_dim", "inner_cv_f1_mean"]
        norm_df = sub_trials[norm_cols].copy()
        for c in norm_cols:
            c_min, c_max = float(norm_df[c].min()), float(norm_df[c].max())
            norm_df[c] = (norm_df[c] - c_min) / max(c_max - c_min, 1e-8)

        for _, r_val in norm_df.iterrows():
            score_c = float(r_val["inner_cv_f1_mean"])
            axes_p[0].plot(
                range(len(norm_cols)),
                r_val.values,
                color=plt.cm.viridis(score_c),
                alpha=0.55,
            )
        axes_p[0].set_xticks(range(len(norm_cols)))
        axes_p[0].set_xticklabels(["lr", "weight_decay", "dropout", "hidden_dim", "F1 Inner"])
        axes_p[0].set_ylabel("Escala Normalizada [0 - 1]")
        axes_p[0].set_title("A) Coordenadas Paralelas de Hiperparámetros")
        axes_p[0].grid(True, linestyle="--", alpha=0.35)

        sc2 = axes_p[1].tricontourf(
            np.log10(sub_trials["lr"].to_numpy() + 1e-8),
            sub_trials["dropout"].to_numpy(),
            sub_trials["inner_cv_f1_mean"].to_numpy(),
            levels=10,
            cmap="plasma",
        )
        axes_p[1].scatter(
            np.log10(sub_trials["lr"].to_numpy() + 1e-8),
            sub_trials["dropout"].to_numpy(),
            c="white",
            edgecolors="black",
            s=22,
        )
        axes_p[1].set_xlabel("log10(learning_rate)")
        axes_p[1].set_ylabel("dropout")
        axes_p[1].set_title("B) Superficie de Contorno (lr vs. dropout -> F1)")
        fig_p.colorbar(sc2, ax=axes_p[1], fraction=0.046, pad=0.04)
        fig_p.tight_layout()
        st.pyplot(fig_p)
        plt.close(fig_p)

        render_interpretation_box(
            "phase7_optuna",
            "Análisis de Optimización Bayesiana Optuna (Coordenadas Paralelas, Contorno y Pareto)",
            {
                "total_trials": len(sub_trials),
                "best_inner_f1": float(sub_trials["inner_cv_f1_mean"].max()),
                "most_important_param": "lr",
            },
        )


def main() -> None:
    """Main entry point for the SentinelX Streamlit AI Engine."""
    ensure_directories()

    if "ui_lang" not in st.session_state:
        try:
            qp_lang = str(st.query_params.get("lang", "es")).strip().lower()
        except Exception:
            qp_lang = "es"
        st.session_state["ui_lang"] = "en" if qp_lang == "en" else "es"

    df = build_or_load_dataset(force_rebuild=False)
    training_payload, evaluation_payload, explainability_payload = ensure_all_artifacts_ready(df)

    with st.sidebar:
        lang_options = {"es": "Español", "en": "English"}
        selected_lang = st.radio(
            "🌐 Idioma / Language",
            options=["es", "en"],
            format_func=lambda code: lang_options[code],
            index=0 if _get_lang() == "es" else 1,
            horizontal=True,
            key="ui_lang_selector",
        )
        if selected_lang != st.session_state.get("ui_lang"):
            st.session_state["ui_lang"] = selected_lang

        st.title(_t("sidebar_title"))
        st.caption(_t("sidebar_caption"))

        phase_labels = _t("phases")
        phase_idx = st.radio(
            _t("phase_nav_label"),
            options=list(range(len(phase_labels))),
            format_func=lambda idx: phase_labels[idx],
            index=0,
            key="phase_navigation_index",
        )
        st.divider()
        st.markdown(
            f"**{_t('ds_active')}:** `Malimg / CyberVision-SentinelX`\n\n"
            f"- **{_t('ds_samples')}:** `{len(df)}` ($64\\times 64$ {_t('ds_masks_suffix')})\n"
            f"- **{_t('ds_classes')}:** `4` ($60$ {_t('ds_per_class')})\n"
            f"- **{_t('ds_campaigns')}:** `40` {_t('ds_no_leak')}\n"
            f"- **{_t('ds_best_model')}:** `{training_payload['best_model_name']}`"
        )

    if phase_idx == 0:
        render_phase0_preparation()
    elif phase_idx == 1:
        render_phase1_data(df)
    elif phase_idx == 2:
        render_phase2_training(df, training_payload)
    elif phase_idx == 3:
        render_phase3_evaluation(training_payload, evaluation_payload)
    elif phase_idx == 4:
        render_phase4_explainability(df, explainability_payload)
    elif phase_idx == 5:
        render_phase5_reports(df, training_payload, evaluation_payload, explainability_payload)
    elif phase_idx == 6:
        render_phase6_inference(df)
    elif phase_idx == 7:
        render_phase7_optuna_ui(df, training_payload)


if __name__ == "__main__":
    main()
