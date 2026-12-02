"""End-to-end CLI pipeline runner for SentinelX AI Engine (Phases 0 to 7)."""

from __future__ import annotations

import sys
import time
from pathlib import Path

# Ensure repository root is on sys.path
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_engine.config import (
    PROMPTS_DOCX_PATH,
    PROMPTS_MD_PATH,
    REPORT_DOCX_PATH,
    REPORT_PDF_PATH,
    REPORT_XLSX_PATH,
    ensure_directories,
)
from ai_engine.data.dataset_builder import (
    build_or_load_dataset,
    compute_descriptive_statistics,
    validate_group_integrity,
)
from ai_engine.engine.explainability import evaluate_dataset_explainability
from ai_engine.engine.exporter import (
    build_report_tables_with_narratives,
    convert_prompts_markdown_to_docx,
    export_report_to_docx,
    export_report_to_pdf,
    export_report_to_xlsx,
    generate_all_600dpi_figures,
)
from ai_engine.engine.nested_cv_trainer import run_nested_cv_pipeline
from ai_engine.engine.stats_and_inference import compute_statistical_evaluation_suite


def main() -> None:
    """Execute complete dataset, training, evaluation, XAI, 600 DPI figures, and report generation."""
    t0 = time.perf_counter()
    ensure_directories()
    print("=" * 80)
    print("SentinelX AI Engine — Ejecución Integral del Pipeline Científico (Fases 0 a 7)")
    print("=" * 80)

    if PROMPTS_MD_PATH.exists():
        docx_prompts = convert_prompts_markdown_to_docx(PROMPTS_MD_PATH, PROMPTS_DOCX_PATH)
        print(f"[Fase 0] Documento Word de Prompts Mejorados generado: {docx_prompts}")

    print("[Fase 1] Construyendo/cargando dataset público Malimg/CyberVision-SentinelX (240 imágenes + máscaras)...")
    df = build_or_load_dataset(force_rebuild=True)
    grp_check = validate_group_integrity(df)
    desc_check = compute_descriptive_statistics(df)
    print(
        f"         Muestras={grp_check['total_samples']} | Grupos={grp_check['total_groups']} | "
        f"Solapamiento de grupos={grp_check['group_overlap_count']} | "
        f"Kruskal-Wallis Entropía p={desc_check['summary_metrics']['kruskal_entropy_pvalue']:.2e}"
    )

    def _progress(ratio: float, msg: str) -> None:
        print(f"[Fase 2 - {ratio * 100:5.1f}%] {msg}")

    print("[Fase 2] Ejecutando Validación Cruzada Anidada (5 outer folds x 3 inner folds + Optuna)...")
    training_payload = run_nested_cv_pipeline(df, progress_callback=_progress)
    best_model = training_payload["best_model_name"]
    best_f1 = training_payload["models"][best_model]["outer_cv_aggregated"]["f1_macro"]["mean"]
    print(f"         Modelo ganador en Nested CV: {best_model} (F1-Macro medio 5 outer folds = {best_f1:.4f})")

    print("[Fase 3] Calculando suite de pruebas estadísticas paramétricas y no paramétricas...")
    evaluation_payload = compute_statistical_evaluation_suite(training_payload)
    print(
        f"         Friedman Chi2_F = {evaluation_payload['friedman_test']['statistic_chi2_f']:.4f} "
        f"(p = {evaluation_payload['friedman_test']['p_value']:.4f})"
    )

    print("[Fase 4] Evaluando explicabilidad espacial Grad-CAM++, Mapas de Atención y Máscaras (IoU/Dice)...")
    explainability_payload = evaluate_dataset_explainability(df)
    top_xai = explainability_payload["per_model_summary"][0]
    print(
        f"         {top_xai['Modelo']} -> IoU Media={top_xai['IoU (Jaccard) Media']:.4f} | "
        f"Dice Media={top_xai['Dice (F1 Espacial) Media']:.4f} | "
        f"Pointing Game={top_xai['Pointing Game (%)']:.1f}%"
    )

    print("[Fase 5] Generando las 7 figuras científicas a 600 DPI y exportando reportes PDF, DOCX y XLSX...")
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

    pdf_path = export_report_to_pdf(tables_bundle, figures_bundle, REPORT_PDF_PATH)
    docx_path = export_report_to_docx(tables_bundle, figures_bundle, REPORT_DOCX_PATH)
    xlsx_path = export_report_to_xlsx(df, tables_bundle, figures_bundle, REPORT_XLSX_PATH)

    elapsed = time.perf_counter() - t0
    print(f"         PDF generado:  {pdf_path} ({pdf_path.stat().st_size:,} bytes)")
    print(f"         DOCX generado: {docx_path} ({docx_path.stat().st_size:,} bytes)")
    print(f"         XLSX generado: {xlsx_path} ({xlsx_path.stat().st_size:,} bytes)")
    print("=" * 80)
    print(f"Pipeline completado exitosamente en {elapsed:.2f} segundos.")
    print("=" * 80)


if __name__ == "__main__":
    main()
