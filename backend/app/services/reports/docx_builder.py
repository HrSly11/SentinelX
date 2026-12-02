"""python-docx builder with embedded Matplotlib charts and executive recommendations."""

from __future__ import annotations

from io import BytesIO

from docx import Document
from docx.shared import Inches, Pt, RGBColor

from app.services.reports.charts import render_chart_png
from app.services.reports.data import ReportDataset


def build_docx(dataset: ReportDataset) -> bytes:
    """Render ``dataset`` into a formatted Word (``.docx``) document."""
    doc = Document()

    heading = doc.add_heading(f"{dataset.platform_name} — {dataset.title}", level=1)
    for run in heading.runs:
        run.font.color.rgb = RGBColor(15, 23, 42)

    cat_label = "Reporte gerencial" if dataset.category == "executive" else "Reporte operacional"
    sub = doc.add_paragraph(f"{dataset.organization} · {cat_label} · {dataset.description}")
    sub.runs[0].font.size = Pt(10)
    sub.runs[0].font.color.rgb = RGBColor(71, 85, 105)

    meta_tbl = doc.add_table(rows=4, cols=2)
    meta_tbl.style = "Table Grid"
    filters_txt = "; ".join(f"{k}: {v}" for k, v in dataset.applied_filters.items())
    meta_entries = [
        ("Periodo analizado", f"{dataset.date_from:%Y-%m-%d %H:%M UTC} a {dataset.date_to:%Y-%m-%d %H:%M UTC}"),
        ("Fecha de generación", f"{dataset.generated_at:%Y-%m-%d %H:%M:%S UTC}"),
        ("Usuario solicitante", dataset.generated_by),
        ("Filtros aplicados", filters_txt),
    ]
    for idx, (label, val) in enumerate(meta_entries):
        row_cells = meta_tbl.rows[idx].cells
        r0 = row_cells[0].paragraphs[0].add_run(label)
        r0.bold = True
        r0.font.size = Pt(9)
        r1 = row_cells[1].paragraphs[0].add_run(str(val))
        r1.font.size = Pt(9)

    if dataset.summary_metrics:
        doc.add_heading("Indicadores de síntesis", level=2)
        kpi_tbl = doc.add_table(rows=2, cols=len(dataset.summary_metrics))
        kpi_tbl.style = "Table Grid"
        for col_idx, (k, v) in enumerate(dataset.summary_metrics):
            h_run = kpi_tbl.rows[0].cells[col_idx].paragraphs[0].add_run(str(k))
            h_run.bold = True
            h_run.font.size = Pt(8.5)
            v_run = kpi_tbl.rows[1].cells[col_idx].paragraphs[0].add_run(str(v))
            v_run.font.size = Pt(9.5)

    doc.add_heading("Visualización analítica", level=2)
    png_bytes = render_chart_png(dataset.chart_title, dataset.chart_kind, dataset.chart_series)
    doc.add_picture(BytesIO(png_bytes), width=Inches(6.0))

    doc.add_heading("Detalle de registros", level=2)
    ncols = max(1, len(dataset.columns))
    data_tbl = doc.add_table(rows=1, cols=ncols)
    data_tbl.style = "Table Grid"
    for c_idx, col_name in enumerate(dataset.columns):
        run = data_tbl.rows[0].cells[c_idx].paragraphs[0].add_run(str(col_name))
        run.bold = True
        run.font.size = Pt(8.5)

    for row in dataset.rows[:250]:
        cells = data_tbl.add_row().cells
        for c_idx in range(ncols):
            val = row[c_idx] if c_idx < len(row) else "—"
            r = cells[c_idx].paragraphs[0].add_run(str(val if val is not None else "—"))
            r.font.size = Pt(8)

    if dataset.recommendations:
        doc.add_heading("Recomendaciones ejecutivas", level=2)
        for rec in dataset.recommendations:
            p = doc.add_paragraph(style="List Bullet")
            r = p.add_run(rec)
            r.font.size = Pt(9.5)

    out = BytesIO()
    doc.save(out)
    return out.getvalue()
