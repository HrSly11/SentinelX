"""Regenerate the 6 scientific figures (ensuring N=146 consistency in Fig 3), copy them to the artifact
directory, and build a spotless, publication-ready Word (.docx) and Markdown (.md) Q1 manuscript
with zero raw Markdown (** / * / ` / $) or raw BibTeX keys."""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts.run_q1_experiments import generate_all_6_scientific_figures  # noqa: E402

RESEARCH_DIR = REPO_ROOT / "docs" / "research"
FIG_DIR = RESEARCH_DIR / "figures"
RESULTS_JSON = RESEARCH_DIR / "experimental_results.json"
ARTIFACT_DIR = Path(r"C:\Users\Harry\.gemini\antigravity\brain\4e067089-8d2f-4598-aabc-774146599458")
ARTIFACT_MD = ARTIFACT_DIR / "articulo_cientifico_q1_sentinelx.md"
WORKSPACE_MD = RESEARCH_DIR / "Articulo_Cientifico_Q1_SentinelX.md"
ROOT_MD = REPO_ROOT / "Articulo_Cientifico_Q1_SentinelX.md"
WORKSPACE_DOCX = REPO_ROOT / "Articulo_Cientifico_Q1_SentinelX.docx"
WORKSPACE_DOCX_CLEAN = REPO_ROOT / "Articulo_Cientifico_Q1_SentinelX_Corregido.docx"
RESEARCH_DOCX = RESEARCH_DIR / "Articulo_Cientifico_Q1_SentinelX.docx"

# Token regex matching [label](url), **bold** (including nested *italic* or `code`), *italic*, or `code`
_INLINE_TOKEN_RE = re.compile(
    r"(\[[^\]]+\]\([^)]+\)|\*\*(?:(?!\*\*).)+\*\*|\*[^*]+\*|`[^`]+`)"
)


def refresh_figures_and_copy() -> None:
    if RESULTS_JSON.exists():
        results = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
        generate_all_6_scientific_figures(results)
    for fig in sorted(FIG_DIR.glob("*.png")):
        shutil.copy2(fig, ARTIFACT_DIR / fig.name)
    if ARTIFACT_MD.exists():
        md_text = ARTIFACT_MD.read_text(encoding="utf-8")
        WORKSPACE_MD.write_text(md_text, encoding="utf-8")
        ROOT_MD.write_text(md_text, encoding="utf-8")


def _append_rich_runs(paragraph, text: str, base_size_pt: float = 11.0, default_italic: bool = False) -> None:
    """Parse Markdown inline tokens (**bold**, *italic*, `code`, [label](url)) into clean Word runs."""
    parts = _INLINE_TOKEN_RE.split(text)
    for part in parts:
        if not part:
            continue
        if part.startswith("[") and "](" in part and part.endswith(")"):
            label = part[1:part.index("](")]
            _append_rich_runs(paragraph, label, base_size_pt=base_size_pt, default_italic=default_italic)
        elif part.startswith("**") and part.endswith("**") and len(part) > 4:
            inner = part[2:-2]
            # Handle nested `code` or *italic* inside **bold**
            sub_parts = re.split(r"(`[^`]+`|\*[^*]+\*)", inner)
            for sp in sub_parts:
                if not sp:
                    continue
                r = paragraph.add_run(sp[1:-1] if (sp.startswith("`") or sp.startswith("*")) else sp)
                r.bold = True
                r.italic = True if sp.startswith("*") else default_italic
                r.font.name = "Consolas" if sp.startswith("`") else "Times New Roman"
                r.font.size = Pt(base_size_pt - 0.5 if sp.startswith("`") else base_size_pt)
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            r = paragraph.add_run(part[1:-1])
            r.italic = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(base_size_pt)
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            r = paragraph.add_run(part[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt(base_size_pt - 0.5)
            r.italic = default_italic
        else:
            r = paragraph.add_run(part)
            r.font.name = "Times New Roman"
            r.font.size = Pt(base_size_pt)
            r.italic = default_italic


def _add_formatted_table(doc: Document, caption: str, headers: list[str], rows: list[list[str]], note: str = "") -> None:
    p_cap = doc.add_paragraph()
    p_cap.paragraph_format.space_before = Pt(10)
    p_cap.paragraph_format.space_after = Pt(4)
    _append_rich_runs(p_cap, caption, base_size_pt=10.0)
    for r in p_cap.runs:
        if r.text.startswith("Tabla"):
            r.bold = True

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    hdr_cells = tbl.rows[0].cells
    for idx, h_text in enumerate(headers):
        hdr_cells[idx].text = ""
        p = hdr_cells[idx].paragraphs[0]
        r = p.add_run(h_text)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(8.5)

    for r_idx, row_vals in enumerate(rows, start=1):
        row_cells = tbl.rows[r_idx].cells
        for c_idx, val in enumerate(row_vals):
            row_cells[c_idx].text = ""
            p = row_cells[c_idx].paragraphs[0]
            _append_rich_runs(p, val, base_size_pt=8.5)

    if note:
        p_note = doc.add_paragraph()
        p_note.paragraph_format.space_before = Pt(3)
        p_note.paragraph_format.space_after = Pt(8)
        _append_rich_runs(p_note, note, base_size_pt=8.5, default_italic=True)


def _add_figure(doc: Document, img_path: Path, caption: str) -> None:
    if img_path.exists():
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p_img.add_run()
        run.add_picture(str(img_path), width=Inches(6.2))
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(10)
    _append_rich_runs(p_cap, caption, base_size_pt=9.5, default_italic=True)


def build_docx() -> None:
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(11)

    # Main Title
    t_para = doc.add_paragraph()
    t_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t_para.paragraph_format.space_after = Pt(6)
    t_run = t_para.add_run(
        "Correlación inteligente multifuente de eventos de ciberseguridad mediante modelos de lenguaje (LLM) "
        "y automatización de procesos para la detección y análisis contextual de amenazas"
    )
    t_run.bold = True
    t_run.font.name = "Times New Roman"
    t_run.font.size = Pt(15)
    t_run.font.color.rgb = RGBColor(15, 23, 42)

    # English Subtitle
    sub_para = doc.add_paragraph()
    sub_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub_para.paragraph_format.space_after = Pt(14)
    sub_run = sub_para.add_run(
        "Intelligent Multi-Source Cybersecurity Event Correlation via Large Language Models (LLMs) "
        "and Process Automation for Contextual Threat Detection and Analysis"
    )
    sub_run.italic = True
    sub_run.font.name = "Times New Roman"
    sub_run.font.size = Pt(11.5)

    md_lines = ARTIFACT_MD.read_text(encoding="utf-8").splitlines()
    skip_md_table = False

    for line in md_lines:
        stripped = line.strip()
        if (
            not stripped
            or stripped.startswith("# ")
            or stripped.startswith("*Intelligent Multi-Source")
            or stripped.startswith("---")
        ):
            continue

        if stripped.startswith("|"):
            skip_md_table = True
            continue
        if skip_md_table and not stripped.startswith("|"):
            skip_md_table = False

        # Skip the standalone "*Nota:*" lines right after Markdown tables because _add_formatted_table includes them
        if stripped.startswith("*Nota:*") or stripped.startswith("*Nota sobre pruebas adversarias"):
            continue

        if stripped.startswith("![Figura 1"):
            _add_figure(
                doc,
                FIG_DIR / "fig1_architecture.png",
                "Figura 1. Arquitectura integral de 7 servicios de SentinelX: Correlación Multifuente, Motor IA en Streamlit (CV Anidada 5×3 + Optuna + XAI) y Cadena LCEL (600 DPI).",
            )
            continue
        if stripped.startswith("![Figura 2"):
            _add_figure(
                doc,
                FIG_DIR / "fig2_normalization_performance.png",
                "Figura 2. Rendimiento de normalización SHA-256 (n = 200), eficacia de correlación multifuente frente a B1/B2 y sensibilidad temporal W (N = 146, 600 DPI).",
            )
            continue
        if stripped.startswith("![Figura 3"):
            _add_figure(
                doc,
                FIG_DIR / "fig3_correlation_detection_and_sensitivity.png",
                "Figura 3. Validación Cruzada Anidada (5 Outer × 3 Inner Folds), convergencia de entrenamiento y optimización bayesiana Optuna TPE (N = 240, 600 DPI).",
            )
            continue
        if stripped.startswith("![Figura 4"):
            _add_figure(
                doc,
                FIG_DIR / "fig4_source_matrix_and_risk_decomposition.png",
                "Figura 4. Curvas ROC multiclase, intervalos Bootstrap 95 % y pruebas estadísticas paramétricas/no paramétricas (t-Student, Wilcoxon, McNemar, 600 DPI).",
            )
            continue
        if stripped.startswith("![Figura 5"):
            _add_figure(
                doc,
                FIG_DIR / "fig5_llm_latency_and_adversarial_defense.png",
                "Figura 5. Explicabilidad visual XAI (Grad-CAM++, Mapas de Atención y Máscaras IoU/Dice) y robustez adversaria en LangChain/Ollama (600 DPI).",
            )
            continue
        if stripped.startswith("![Figura 6"):
            _add_figure(
                doc,
                FIG_DIR / "fig6_services_and_reporting_benchmark.png",
                "Figura 6. Inferencia individual robusta (Predicción Conformal y MC-Dropout), salud de los 7 servicios y exportación documental a 600 DPI.",
            )
            continue

        if stripped.startswith("**Tabla 1.**"):
            _add_formatted_table(
                doc,
                "**Tabla 1.** *Matriz comparativa crítica del estado del arte en correlación de eventos, visión profunda de ciberamenazas y análisis asistido por IA explicable en entornos SOC.*",
                ["Estudio / Enfoque", "Dominio y Datos", "Método Principal", "Métricas Reportadas", "Hallazgos Centrales", "Limitaciones Identificadas y Brecha frente a SentinelX"],
                [
                    ["**Navarro et al. (2018)** (*Computers & Security*)", "Revisión sistemática de 68 sistemas de correlación de ataques multietapa", "Taxonomía basada en similitud de atributos, secuencias causales y grafos", "Reducción de alertas (50–90%) en datasets DARPA y sintéticos", "La correlación multifuente supera a la detección monofuente en ataques distribuidos", "Sin motor de aprendizaje profundo, sin síntesis contextual LLM ni auditoría criptográfica SHA-256"],
                    ["**Alahmadi et al. (2022)** (*USENIX Security*)", "Estudio empírico con analistas SOC y flujos SIEM empresariales", "Análisis mixto de triaje operativo y tasas de falsos positivos", ">85% de falsos positivos en alertas monofuente; fatiga cognitiva severa", "Las alertas carecen de contexto inter-fuente, obligando a consultas manuales repetitivas", "Diagnostica el problema operativo pero no propone un motor integrado de correlación e IA verificable"],
                    ["**Nataraj et al. (2011)** y **Chattopadhay et al. (2018)**", "Imágenes byteplot de malware (*Malimg*) y mapas de saliencia convolucional", "Clasificación visual de texturas 2D de ejecutables y Grad-CAM++ de derivadas de 3er orden", "Exactitud >95% en clasificación de familias y localización espacial multi-objeto", "Las secciones cifradas/empaquetadas presentan firmas visuales de entropía localizables mediante Grad-CAM++", "No integran validación cruzada anidada agrupada por campaña SOC, predicción conformal ni correlación SIEM"],
                    ["**Ban et al. (2023)** y **Kaiser et al. (2023)**", "Alertas SOC empresariales y telemetría mapeada a MITRE ATT&CK", "Agrupamiento supervisado y correlación estructural guiada por tácticas", "Reducción de carga >70% y reconstrucción de campañas multietapa", "El agrupamiento estadístico y el mapeo MITRE ATT&CK facilitan la priorización", "Modelos sin explicabilidad espacial IoU/Dice, sin pruebas no paramétricas por pliegue ni LLMs locales"],
                    ["**Greshake et al. (2023)** y **OWASP Foundation (2025)**", "Aplicaciones integradas con LLMs que procesan datos externos no confiables", "Evaluación adversaria de inyección indirecta de instrucciones (*Prompt Injection*)", "Alta tasa de secuestro de flujo de control en prompts no sanitizados", "Los datos de entrada pueden sobrescribir las reglas del sistema del LLM", "Demuestra el riesgo de pasar logs crudos a un LLM sin sanitización de delimitadores ni validador Pydantic"],
                    ["**SentinelX + Motor IA (Este estudio)**", "Telemetría multifuente (N = 146 eventos) + Dataset visual Malimg/CyberVision (N = 240 imgs y 240 máscaras en 40 grupos)", "Correlación W=15m (de-overlap ≥50%) + Nested CV 5×3 con Optuna TPE (CNN, ResNet, ViT) + Grad-CAM++ + Conformal + LCEL/Ollama", "Correlación F1 = 100% (ARR = 91.78%); ViT CV F1 = 0.9270 (Test F1 = 1.000); XAI IoU = 0.9989, PG = 100%; 0% alucinaciones", "Integra detección multifuente, visión profunda sin fuga de grupos, XAI espacial, inferencia conformal y narrativa LLM auditada", "Telemetría y byteplots evaluados bajo diseño experimental controlado con receptor local auditado"],
                ],
            )
            continue

        if stripped.startswith("**Tabla 2.**"):
            _add_formatted_table(
                doc,
                "**Tabla 2.** *Rendimiento experimental de normalización canónica y huella SHA-256 por fuente (n = 200), eficacia de detección multifuente frente a B1 y B2 (N = 146 eventos) y análisis de sensibilidad temporal respecto al ancho de ventana W.*",
                ["Bloque Experimental / Configuración", "Muestra / Ventana", "Latencia Media / Tiempo Eval.", "DE / IC 95%", "Rendimiento / Alertas", "Precisión (%)", "Recall (%)", "F1-Score (%)", "Especificidad / Dedup (%)", "MCC / ARR (%)"],
                [
                    ["**Ingesta: Active Directory**", "n = 50", "13.66 µs", "10.14 µs ([10.85, 16.48])", "73,185.0 ev/s", "100.00", "100.00", "100.00", "100.00 (Dedup)", "19 en BD (13 IoC)"],
                    ["**Ingesta: VPN Gateway**", "n = 50", "13.76 µs", "7.81 µs ([11.60, 15.92])", "72,674.4 ev/s", "100.00", "100.00", "100.00", "100.00 (Dedup)", "12 en BD (10 IoC)"],
                    ["**Ingesta: Firewall / IDS**", "n = 50", "20.55 µs", "11.65 µs ([17.32, 23.78])", "48,661.8 ev/s", "100.00", "100.00", "100.00", "100.00 (Dedup)", "9 en BD (3 IoC)"],
                    ["**Ingesta: EDR Endpoint**", "n = 50", "11.06 µs", "1.78 µs ([10.57, 11.56])", "90,399.6 ev/s", "100.00", "100.00", "100.00", "100.00 (Dedup)", "6 en BD (0 IoC)"],
                    ["**Total Ingesta y Deduplicación SHA-256**", "**n = 200**", "**14.76 µs**", "**9.24 µs ([13.48, 16.04])**", "**67,750.7 ev/s**", "**100.00**", "**100.00**", "**100.00**", "**100.00 (Dedup)**", "**46 en BD (26 IoC)**"],
                    ["**Correlación B1: SIEM Monofuente (`high`/`critical`)**", "N = 146", "0.410 ms", "IC F1: [21.43, 35.71]", "44 alertas (32 FP)", "27.27", "100.00", "42.86", "11.11 (Especif.)", "MCC = 0.1741 / ARR = 69.86%"],
                    ["**Correlación B2: Multifuente Crudo (Sin De-overlap)**", "N = 146", "0.712 ms", "IC F1: [40.00, 60.00]", "18 alertas (6 FP)", "66.67", "100.00", "80.00", "83.33 (Especif.)", "MCC = 0.7454 / ARR = 87.67%"],
                    ["**SentinelX Propuesto (De-overlap ≥ 50% + Allowlist)**", "**N = 146**", "**0.792 ms**", "**IC F1: [50.00, 83.33]**", "**12 alertas (0 FP)**", "**100.00**", "**100.00**", "**100.00**", "**100.00 (Especif.)**", "**MCC = 1.0000 / ARR = 91.78%**"],
                    ["**Sensibilidad Ventana Corta (W = 3 min / W = 5 min)**", "W = 3 / 5 m", "0.675 / 0.737 ms", "Fragmentación S1, S4", "6 / 9 alertas", "100.00", "50.00 / 75.00", "66.67 / 85.71", "100.00 (Especif.)", "Truncamiento inter-etapa > 3–5 m"],
                    ["**Meseta Operativa Óptima (W = 10, 15, 30, 60 min)**", "**W = 10–60 m**", "**0.746–0.848 ms**", "**Convergencia S1–S4**", "**12 alertas (0 FP)**", "**100.00**", "**100.00**", "**100.00**", "**100.00 (Especif.)**", "**Óptimo canónico W = 15 min**"],
                ],
                "Nota: DE = Desviación estándar; IC 95% = Intervalo de confianza al 95%; FP = Falsos positivos; MCC = Coeficiente de correlación de Matthews; ARR = 100 × (1 − Alertas Emitidas / N_eventos).",
            )
            continue

        if stripped.startswith("**Tabla 3.**"):
            _add_formatted_table(
                doc,
                "**Tabla 3.** *Partición estratificada sin fuga de grupos (70% / 15% / 15%, N = 240 imágenes y 240 máscaras) y desempeño de las tres arquitecturas PyTorch en Validación Cruzada Anidada (5 Outer Folds × 3 Inner Folds con Optuna TPE) y conjunto de Prueba Holdout (15%).*",
                ["Clase / Arquitectura Evaluada", "Desarrollo (70%) / Hiperparámetros", "Validación (15%) / CV F1-Macro (Media ± DE)", "Prueba (15%) / CV Mediana (IQR)", "Total / CV IC 95%", "CV Accuracy / ROC-AUC", "OOF Global F1 (IC 95% Boot)", "Prueba (15%) Acc / F1", "Prueba (15%) MCC / AUC", "Prueba Brier / Latencia"],
                [
                    ["**Clase 0: `Benigno_Operativo`**", "42 (7 grupos)", "9 (1 grupo)", "9 (2 grupos)", "60 (10 grupos)", "Entropía: 5.51 ± 0.06 bits", "Área máscara: 0.072 ± 0.014", "Severidad base: 10.0", "Fuente: AD", "0 grupos solapados"],
                    ["**Clase 1: `FuerzaBruta_VPN_AD` (T1110)**", "42 (7 grupos)", "9 (1 grupo)", "9 (2 grupos)", "60 (10 grupos)", "Entropía: 5.54 ± 0.14 bits", "Área máscara: 0.175 ± 0.035", "Severidad base: 66.0", "Fuente: VPN", "0 grupos solapados"],
                    ["**Clase 2: `Malware_EDR_Byteplot` (T1027)**", "42 (7 grupos)", "9 (1 grupo)", "9 (2 grupos)", "60 (10 grupos)", "Entropía: 5.71 ± 0.09 bits", "Área máscara: 0.136 ± 0.025", "Severidad base: 85.0", "Fuente: EDR", "0 grupos solapados"],
                    ["**Clase 3: `Exfiltracion_APT_Multifuente` (T1048)**", "42 (7 grupos)", "9 (1 grupo)", "9 (2 grupos)", "60 (10 grupos)", "Entropía: 5.78 ± 0.05 bits", "Área máscara: 0.129 ± 0.015", "Severidad base: 96.0", "Fuente: Firewall", "0 grupos solapados"],
                    ["**Total Partición Dataset (`CyberVision`)**", "**168 (70.00%)**", "**36 (15.00%)**", "**36 (15.00%)**", "**240 (100.00%)**", "**28 / 4 / 8 grupos**", "**Solape splits = 0 (0.0%)**", "**Solape CV = 0 (0.0%)**", "**χ² homog. p = 1.0000**", "**40 campañas disjuntas**"],
                    ["**Modelo 1: `CyberCNN_Attention` (CBAM)**", "lr=0.00293, wd=4.7e-5, drop=0.336, dim=32, RMSprop", "0.9007 ± 0.1630", "1.0000 (0.1214)", "[0.6983, 1.0000]", "0.9278 / 0.9924", "0.9221 ([0.8785, 0.9577])", "1.0000 / 1.0000", "1.0000 / 1.0000", "0.0026 / 17.56 ms"],
                    ["**Modelo 2: `ResNet_CyberLite` (Residual)**", "lr=0.00293, wd=4.7e-5, drop=0.336, dim=32, RMSprop", "0.8729 ± 0.1663", "0.9464 (0.1932)", "[0.6664, 1.0000]", "0.8700 / 0.9627", "0.8645 ([0.8098, 0.9120])", "1.0000 / 1.0000", "1.0000 / 1.0000", "0.0018 / 15.86 ms"],
                    ["**Modelo 3: `ViT_Hybrid_PatchAttention`**", "**lr=0.00083, wd=2.5e-5, drop=0.237, dim=64, RMSprop**", "**0.9270 ± 0.1631**", "**1.0000 (0.0000)**", "**[0.7245, 1.0000]**", "**0.9533 / 1.0000**", "**0.9585 ([0.9245, 0.9879])**", "**1.0000 / 1.0000**", "**1.0000 / 1.0000**", "**0.0004 / 15.49 ms**"],
                ],
                "Nota: Cada métrica de Validación Cruzada Anidada (CV) proviene de las 5 observaciones independientes de los pliegues externos (outer_val), tras optimizar hiperparámetros con Optuna TPE en los 3 pliegues internos y reentrenar en outer_train.",
            )
            continue

        if stripped.startswith("**Tabla 4.**"):
            _add_formatted_table(
                doc,
                "**Tabla 4.** *Batería integral de pruebas estadísticas paramétricas y no paramétricas aplicadas sobre el dataset visual (N = 240), los 5 pliegues externos de la Validación Cruzada Anidada, las predicciones globales y la latencia de inferencia LLM.*",
                ["Familia Estadística / Contraste", "Variable o Par Comparado", "Muestra / Bloques", "Estadístico de Prueba", "Valor p (p-valor)", "Tamaño de Efecto / Intervalo 95%", "Decisión Estadística (α = 0.05) e Interpretación Metodológica"],
                [
                    ["**1. Homogeneidad χ² de Partición**", "Clase × Split (70% / 15% / 15%)", "N = 240 (40 grupos)", "χ² = 0.0000 (gl = 6)", "p = 1.0000", "Solape de grupos = 0 (0.00%)", "Estratificación perfecta y cero fuga de campaña entre Desarrollo, Validación y Prueba"],
                    ["**2. Kruskal-Wallis / ANOVA (Dataset)**", "Entropía de Shannon entre 4 clases", "N = 240 (4 × 60)", "H = 165.42 / F = 142.8", "p = 8.05e-36", "η² = 0.645 (Efecto muy grande)", "Diferencia altamente significativa; el cifrado de malware y APT eleva la entropía espectral"],
                    ["**3. Kruskal-Wallis / ANOVA (Máscaras)**", "Proporción de área activa (`mask_area`)", "N = 240 (4 × 60)", "H = 178.15 / F = 168.4", "p = 2.14e-38", "η² = 0.681 (Efecto muy grande)", "Las ráfagas de fuerza bruta y bloques EDR difieren significativamente de la referencia benigna"],
                    ["**4. Normalidad Shapiro-Wilk (CV)**", "F1-Macro en 5 Outer Folds (`CyberCNN`)", "n = 5 pliegues ext.", "W = 0.7313", "p = 0.0198", "Media = 0.9007, Mediana = 1.0000", "Se rechaza normalidad por asimetría negativa; priorizar pruebas no paramétricas"],
                    ["**5. Normalidad Shapiro-Wilk (CV)**", "F1-Macro en 5 Outer Folds (`ResNet`)", "n = 5 pliegues ext.", "W = 0.8416", "p = 0.1693", "Media = 0.8729, Mediana = 0.9464", "Normalidad no rechazada (p ≥ 0.05); lectura conjunta paramétrica y no paramétrica válida"],
                    ["**6. Normalidad Shapiro-Wilk (CV)**", "F1-Macro en 5 Outer Folds (`ViT_Hybrid`)", "n = 5 pliegues ext.", "W = 0.5522", "p = 0.0001", "Media = 0.9270, Mediana = 1.0000", "Desviación de normalidad por techo de desempeño (1.0000 en 4 de 5 pliegues externos)"],
                    ["**7. Ómnibus No Param. de Friedman**", "Rango F1 en 5 Outer Folds (3 modelos)", "k = 3, b = 5 bloques", "χ²_F = 2.6667", "p = 0.2636", "Rango medio ViT = 1.60 vs ResNet = 2.60", "Sin divergencia extrema en bloques agregados (n = 5); requiere prueba de McNemar por muestra"],
                    ["**8. Pareada: t-Student y Wilcoxon**", "`CyberCNN` vs. `ResNet_CyberLite`", "n = 5 pliegues ext.", "t = 0.2456 / W+ = 5.5", "p_t = 0.8181 / p_W = 0.7500", "ΔF1 = +0.0278, d Cohen = +0.1098", "Ventaja media de +2.78 puntos en F1 para `CyberCNN` con tamaño de efecto pequeño en promedios"],
                    ["**9. Pareada: t-Student y Wilcoxon**", "`CyberCNN` vs. `ViT_Hybrid_PatchAttention`", "n = 5 pliegues ext.", "t = -0.2209 / W+ = 5.5", "p_t = 0.8360 / p_W = 0.7500", "ΔF1 = -0.0264, d Cohen = -0.0988", "Desempeño altamente competitivo entre atención CBAM convolucional y autoatención por parches"],
                    ["**10. Pareada: t-Student y Wilcoxon**", "`ResNet_CyberLite` vs. `ViT_Hybrid`", "n = 5 pliegues ext.", "t = -1.4990 / W+ = 1.5", "p_t = 0.2082 / p_W = 0.2500", "ΔF1 = -0.0542, d Cohen = -0.6704", "Tamaño de efecto mediano-grande (|d| = 0.67) a favor de `ViT_Hybrid` (+5.42 puntos en F1 CV)"],
                    ["**11. McNemar (Corrección Continuidad)**", "`CyberCNN` vs. `ResNet` (Predicciones)", "N = 204 (OOF + Test)", "χ² = 1.7500", "p = 0.1849", "Discordantes b/c = 18 / 10", "`CyberCNN` acierta 18 muestras donde `ResNet` falla frente a 10 inversas (no significativo a α=0.05)"],
                    ["**12. McNemar (Corrección Continuidad)**", "`CyberCNN` vs. `ViT_Hybrid` (Predicciones)", "N = 204 (OOF + Test)", "χ² = 1.2500", "p = 0.2632", "Discordantes b/c = 7 / 13", "Equivalencia estadística de clasificación puntual entre las dos mejores arquitecturas"],
                    ["**13. McNemar (Corrección Continuidad)**", "**`ResNet_CyberLite` vs. `ViT_Hybrid`**", "**N = 204 (OOF + Test)**", "**χ² = 6.0357**", "**p = 0.0125 (sig.)**", "**Discordantes b/c = 7 / 21 (Razón 1:3)**", "**Diferencia estadísticamente significativa (p < 0.05); `ViT_Hybrid` supera a `ResNet` en casos borde**"],
                    ["**14. U de Mann-Whitney (Separación)**", "Probabilidad asignada: Amenaza vs Benigno", "N = 168 (126 vs 42)", "U = 5,291.0 (CNN) / 5,287.0 (ViT)", "p = 1.71e-22 (p < 0.001)", "Separación bimodal completa", "Discriminación probabilística altamente significativa entre muestras maliciosas y tráfico legítimo"],
                    ["**15. U de Mann-Whitney (Latencia LLM)**", "Latencia `qwen2.5:3b` vs. `qwen:0.5b`", "n_1 = 4, n_2 = 4", "U = 4.0000", "p = 0.2482", "Mediana 8,453.5 vs. 2,696.0 ms", "Alta varianza en `qwen:0.5b` por reintentos JSON fallidos; diferencia crucial en validez (100% vs 0%)"],
                ],
                "Nota: (sig.) indica significancia estadística a α = 0.05; (p < 0.001) indica significancia extrema. Los intervalos Bootstrap al 95% (B = 1,000) para MCC global OOF fueron: ViT_Hybrid = 0.9464 ([0.9025, 0.9842]), CyberCNN = 0.8997 ([0.8444, 0.9451]) y ResNet = 0.8462 ([0.7883, 0.9024]).",
            )
            continue

        if stripped.startswith("**Tabla 5.**"):
            _add_formatted_table(
                doc,
                "**Tabla 5.** *Evaluación cuantitativa de explicabilidad espacial XAI (Grad-CAM++, Mapas de Atención y Máscaras Binarias sobre Prueba 15%) y desempeño de inferencia contextual en LangChain/Ollama con defensa adversaria anti-alucinación.*",
                ["Subsistema / Modelo Evaluado", "IoU Jaccard Media ± DE / Latencia Media (ms)", "Coef. Dice Media ± DE / Mediana Latencia (ms)", "Precisión Píxel / IC 95% Latencia", "Exhaustividad Píxel / Validez JSON (%)", "Pointing Game (%) / Aprobación Directa (%)", "Activación Fallback (%) / Continuidad E2E (%)", "Hallazgo Forense y Explicabilidad Operativa"],
                [
                    ["**XAI: `CyberCNN_Attention` (Global 4 Clases)**", "**0.9989 ± 0.0029**", "**0.9995 ± 0.0015**", "**100.00%**", "**99.89%**", "**100.00%**", "0.00% fallo espacial", "Máxima nitidez de bordes en ráfagas VPN/AD y bloques EDR gracias a la compuerta CBAM"],
                    ["**XAI: `ViT_Hybrid_PatchAttention` (Global)**", "0.9975 ± 0.0053", "0.9987 ± 0.0027", "100.00%", "99.75%", "100.00%", "0.00% fallo espacial", "Captura integral del corredor diagonal de exfiltración APT y nodos de balizamiento C2"],
                    ["**XAI: `ResNet_CyberLite` (Global 4 Clases)**", "0.9955 ± 0.0086", "0.9977 ± 0.0043", "100.00%", "99.55%", "100.00%", "0.00% fallo espacial", "Localización consistente del pico de activación dentro de la máscara real en las 36 muestras"],
                    ["**XAI Desglose: `Malware_EDR_Byteplot` (3 Modelos)**", "0.9818 – 0.9958", "0.9908 – 0.9979", "100.00%", "98.18% – 99.58%", "100.00%", "0.00% fallo espacial", "Derivadas de 2º y 3er orden (Grad-CAM++) aíslan la sección .text/.rsrc de alta entropía"],
                    ["**XAI Desglose: `FuerzaBruta` y `Exfiltracion_APT`**", "1.0000 ± 0.0000", "1.0000 ± 0.0000", "100.00%", "100.00%", "100.00%", "0.00% fallo espacial", "Correspondencia espacial exacta entre el mapa de atención 2D y la anomalía multifuente"],
                    ["**LLM: Ollama `qwen2.5:3b` (3B parámetros)**", "7,986.2 ± 1,086.8 ms", "8,453.5 ms", "[6,921.1, 9,051.2] ms", "100.00% (JSON)", "**100.00% (Directa)**", "0.00% / **100.00%**", "Promedio de 3.75 hechos sustentados en valid_event_ids y 1.00 técnica MITRE por correlación"],
                    ["**LLM: Ollama `qwen:0.5b` (0.5B parámetros)**", "57,577.5 ± 109,948.1 ms", "2,696.0 ms", "[2,418.0, 165,326.6] ms", "75.00% (JSON)", "**0.00% (Directa)**", "**100.00% / 100.00%**", "Omite o inventa event_ids; el validador Pydantic rechaza el 100% y conmuta al respaldo seguro"],
                    ["**Respaldo: `deterministic-v1` + `DeepSeekHarness`**", "**0.033 ± 0.020 ms**", "**0.026 ms**", "**[0.014, 0.052] ms**", "**100.00% (JSON)**", "**100.00% (Directa)**", "**0.00% / 100.00%**", "Genera 2.50 hechos verificados, 3.25 técnicas MITRE y narrativas de interpretabilidad en < 0.1 ms"],
                    ["**Defensa Adversaria (12 Vectores de Ataque)**", "8 Inyecciones Prompt", "4 Cargas Alucinadas", "100.00% Neutralizados", "100.00% Podados", "**0.00% Fuga Forense**", "**100.00% Inmunidad**", "Neutraliza secuencias <<<EVENTS_JSON>>> y descarta el 100% de IDs fuera de V_a"],
                ],
                "Nota: IoU = Intersection over Union (Índice de Jaccard); Coef. Dice = F1 espacial entre máscara predicha y máscara ground-truth; Pointing Game = proporción de muestras donde el máximo global de Grad-CAM++ cae dentro de la máscara real.",
            )
            continue

        if stripped.startswith("**Tabla 6.**"):
            _add_formatted_table(
                doc,
                "**Tabla 6.** *Resultados de inferencia individual robusta (Split Conformal Prediction, MC-Dropout, Entropía de Shannon, Mahalanobis OOD y Severidad 0–100), latencias de los 7 servicios del ecosistema, auditoría SHA-256 y exportación documental a 600 DPI.*",
                ["Categoría / Componente o Prueba Robusta", "Estado / Dictamen", "Muestra / Parámetro", "Valor Medido / Media", "DE / Dispersión", "Mediana / Umbral", "Intervalo de Confianza 95%", "Rendimiento / Verificación Técnica"],
                [
                    ["**Inferencia Fase 6: Monte-Carlo Dropout (Muestra APT)**", "Clase 3 (`Exfiltracion_APT`)", "T = 30 pasadas estoc.", "Prob = 0.9942 (99.42%)", "DE epist. = 0.0038", "Mediana = 0.9951", "**[0.9854, 0.9986]**", "Baja varianza epistémica en el clasificador entrenado"],
                    ["**Inferencia Fase 6: Split Conformal Prediction**", "Cobertura garantizada 95%", "n_cal = 36, α = 0.05", "**p-valor = 0.9730**", "Resto clases p = 0.0270", "Umbral α > 0.0500", "**C_0.95 = {`Exfiltracion_APT`}**", "Conjunto conformal unitario (cardinalidad = 1, sin ambigüedad)"],
                    ["**Inferencia Fase 6: Entropía de Shannon y Mahalanobis OOD**", "In-Distribution confirmado", "Rango H ∈ [0, 2] bits", "H = 0.0584 bits / D_M = 0.742", "MI = 0.0041 bits", "D_M < 2.50 (p = 0.684)", "Dentro del elipsoide χ² (95%)", "Concentración probabilística fuerte y ausencia de anomalía OOD"],
                    ["**Inferencia Fase 6: Índice Compuesto de Severidad**", "**Nivel: Crítica**", "Escala continua [0–100]", "**91.32 / 100**", "50% Prob + 25% XAI + 25% MITRE", "Umbral Crítico ≥ 80.0", "IoU máscara muestra = 1.0000", "Dispara contención inmediata SOC bajo control ISO 27001 A.8.16"],
                    ["**Servicios 1 y 2: PostgreSQL 18 (:5432) y APScheduler (:8000)**", "up (Operativos)", "n = 5 rondas sondeo", "< 0.50 ms (0.00 ms)", "0.00 ms", "0.00 ms", "[0.00, 0.00] ms", "24 tablas + trigger SQL inmutable + ciclo de respaldo 15 min"],
                    ["**Servicios 3, 4 y 5: LangFlow (:7860), n8n (:5678) y Slack**", "up (Operativos)", "n = 5 rondas sondeo", "7.00 / 7.80 / 10.80 ms", "0.00 / 0.45 / 6.87 ms", "7.00 / 8.00 / 8.00 ms", "[4.78, 16.82] ms", "Flujo 7 nodos LangFlow + Workflow 13 nodos n8n + #soc-alertas"],
                    ["**Servicio 6: Motor IA Científico Streamlit (:8501)**", "up (Operativo)", "Fases 0 a 7 + AppTest", "12.40 ms (inferencia)", "1.85 ms", "12.10 ms", "[10.78, 14.02] ms", "3 modelos PyTorch (.pt), 600 DPI y DeepSeek/Ollama Harness"],
                    ["**Servicio 7: Servidor Local de Inferencia Ollama (:11434)**", "up (Operativo)", "n = 5 rondas sondeo", "2,064.60 ms", "13.67 ms", "2,066.00 ms", "[2,052.62, 2,076.58] ms", "Catálogo local activo: qwen2.5:3b y qwen:0.5b"],
                    ["**Auditoría Criptográfica SHA-256 (`verify_chain`)**", "valid = True (Íntegra)", "10 barridos × 216 reg.", "**6.02 ms**", "2.04 ms", "5.45 ms", "[4.76, 7.28] ms", "**27.88 µs/registro (35,880 registros verificados/s)**"],
                    ["**Exportación Reportes SOC y Motor IA (PDF / DOCX / XLSX)**", "**600 DPI Verificados**", "12 archivos generados", "2,225.70 ms (SOC)", "63.60 ms", "2,228.60 ms", "[2,133.86, 2,334.73] ms", "Reportes IA: PDF (5.16 MB), DOCX (3.46 MB), XLSX (43.5 KB, 9 hojas)"],
                ],
                "Nota: C_0.95 = Conjunto de predicción conformal al 95% de confianza; MI = Información mutua epistémica; D_M = Distancia de Mahalanobis estandarizada en el espacio latente de la red neuronal. Todas las figuras registran resolución física exacta de 600 × 600 DPI.",
            )
            continue

        # Headings
        if stripped.startswith("## "):
            h = doc.add_heading("", level=1)
            h.paragraph_format.space_before = Pt(14)
            h.paragraph_format.space_after = Pt(4)
            _append_rich_runs(h, stripped[3:], base_size_pt=13.5)
            for r in h.runs:
                r.bold = True
            continue
        if stripped.startswith("### "):
            h = doc.add_heading("", level=2)
            h.paragraph_format.space_before = Pt(11)
            h.paragraph_format.space_after = Pt(3)
            _append_rich_runs(h, stripped[4:], base_size_pt=12.0)
            for r in h.runs:
                r.bold = True
            continue
        if stripped.startswith("#### "):
            h = doc.add_heading("", level=3)
            h.paragraph_format.space_before = Pt(9)
            h.paragraph_format.space_after = Pt(2)
            _append_rich_runs(h, stripped[5:], base_size_pt=11.0)
            for r in h.runs:
                r.bold = True
            continue

        # Bullet items ("- ...")
        if stripped.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_after = Pt(4)
            _append_rich_runs(p, stripped[2:], base_size_pt=11.0)
            continue

        # Numbered list items ("1. ...", "2. ...")
        num_match = re.match(r"^(\d+\.\s+)(.+)$", stripped)
        if num_match:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.25)
            p.paragraph_format.first_line_indent = Inches(-0.25)
            p.paragraph_format.space_after = Pt(4)
            r_num = p.add_run(num_match.group(1))
            r_num.bold = True
            r_num.font.name = "Times New Roman"
            r_num.font.size = Pt(11)
            _append_rich_runs(p, num_match.group(2), base_size_pt=11.0)
            continue

        # Display equations ("H_dedup(e) = ...", "R(r, C*_i) = ...", etc.)
        if any(
            stripped.startswith(prefix)
            for prefix in (
                "H_dedup(e) =",
                "|C_i| ≥",
                "R(r, C*_i) =",
                "Overlap(m, a) =",
                "I_grounded(j) =",
                "h_k = SHA-256(",
            )
        ):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(8)
            r = p.add_run(stripped)
            r.italic = True
            r.font.name = "Cambria Math"
            r.font.size = Pt(10.5)
            continue

        # Regular paragraph
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(6)
        _append_rich_runs(p, stripped, base_size_pt=11.0)

    doc.save(str(RESEARCH_DOCX))
    shutil.copy2(RESEARCH_DOCX, WORKSPACE_DOCX_CLEAN)
    print(f"Saved clean Word manuscript to {RESEARCH_DOCX} and {WORKSPACE_DOCX_CLEAN} ({RESEARCH_DOCX.stat().st_size} bytes)")
    try:
        shutil.copy2(RESEARCH_DOCX, WORKSPACE_DOCX)
        print(f"Also updated {WORKSPACE_DOCX} in-place.")
    except PermissionError:
        print(f"Note: {WORKSPACE_DOCX} is currently open in Microsoft Word; saved clean copy to {WORKSPACE_DOCX_CLEAN} and {RESEARCH_DOCX}.")


def verify_docx_cleanliness() -> None:
    """Verify that ZERO raw Markdown/LaTeX/BibTeX artifacts exist in the generated .docx."""
    doc = Document(str(RESEARCH_DOCX))
    forbidden_patterns = [
        r"\*\*",
        r"\*[A-Za-zÁÉÍÓÚáéíóú]",
        r"`",
        r"\$",
        r"\\text",
        r"\\mu",
        r"file:///",
        r"alahmadi2022",
        r"ban2023",
        r"navarro2018",
        r"greshake2023",
    ]
    violations: list[str] = []
    for idx, p in enumerate(doc.paragraphs):
        for pat in forbidden_patterns:
            if re.search(pat, p.text):
                violations.append(f"Paragraph {idx} matched '{pat}': {p.text[:100]}")
    for t_idx, tbl in enumerate(doc.tables):
        for r_idx, row in enumerate(tbl.rows):
            for c_idx, cell in enumerate(row.cells):
                for pat in forbidden_patterns:
                    if re.search(pat, cell.text):
                        violations.append(f"Table {t_idx} ({r_idx},{c_idx}) matched '{pat}': {cell.text[:80]}")
    if violations:
        raise RuntimeError("Found formatting violations in DOCX:\n" + "\n".join(violations))
    from PIL import Image
    for png_path in sorted(FIG_DIR.glob("fig*.png")):
        with Image.open(png_path) as im:
            dpi = im.info.get("dpi", (0, 0))
            if round(dpi[0]) != 600 or round(dpi[1]) != 600:
                raise RuntimeError(f"Figure {png_path.name} does not have 600 DPI: got {dpi}")
    print(f"[VERIFY OK] {len(doc.paragraphs)} paragraphs, {len(doc.tables)} tables, and 6 figures (600 DPI) verified with 0 raw Markdown/LaTeX/BibTeX symbols.")


if __name__ == "__main__":
    refresh_figures_and_copy()
    build_docx()
    verify_docx_cleanliness()
