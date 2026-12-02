"""ReportLab Platypus PDF builder for operational and executive SOC reports."""

from __future__ import annotations

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services.reports.charts import render_chart_png
from app.services.reports.data import ReportDataset


def _esc(value: object) -> str:
    return escape(str(value if value is not None else "—"))


def build_pdf(dataset: ReportDataset) -> bytes:
    """Render ``dataset`` into a formatted PDF document."""
    page_size = landscape(A4) if len(dataset.columns) >= 7 else A4
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=page_size,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title=f"{dataset.platform_name} - {dataset.title}",
        author=dataset.platform_name,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SxTitle",
        parent=styles["Heading1"],
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "SxSubtitle",
        parent=styles["Normal"],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "SxSection",
        parent=styles["Heading2"],
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#0369a1"),
        spaceBefore=10,
        spaceAfter=6,
    )
    cell_style = ParagraphStyle(
        "SxCell",
        parent=styles["Normal"],
        fontSize=7.8,
        leading=10,
        textColor=colors.HexColor("#1e293b"),
    )
    header_cell_style = ParagraphStyle(
        "SxHeaderCell",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        textColor=colors.white,
    )

    avail_width = page_size[0] - 3.0 * cm
    story = []

    cat_label = "Reporte gerencial" if dataset.category == "executive" else "Reporte operacional"
    story.append(Paragraph(_esc(f"{dataset.platform_name} — {dataset.title}"), title_style))
    story.append(Paragraph(_esc(f"{dataset.organization} · {cat_label} · {dataset.description}"), sub_style))

    filters_txt = "; ".join(f"{k}: {v}" for k, v in dataset.applied_filters.items())
    meta_rows = [
        [
            Paragraph("<b>Periodo analizado:</b>", cell_style),
            Paragraph(
                _esc(f"{dataset.date_from:%Y-%m-%d %H:%M UTC} a {dataset.date_to:%Y-%m-%d %H:%M UTC}"),
                cell_style,
            ),
            Paragraph("<b>Generado por:</b>", cell_style),
            Paragraph(_esc(dataset.generated_by), cell_style),
        ],
        [
            Paragraph("<b>Fecha de generación:</b>", cell_style),
            Paragraph(_esc(f"{dataset.generated_at:%Y-%m-%d %H:%M:%S UTC}"), cell_style),
            Paragraph("<b>Filtros aplicados:</b>", cell_style),
            Paragraph(_esc(filters_txt), cell_style),
        ],
    ]
    meta_table = Table(
        meta_rows,
        colWidths=[avail_width * 0.18, avail_width * 0.32, avail_width * 0.18, avail_width * 0.32],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f1f5f9")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#e2e8f0")),
                ("PADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 0.35 * cm))

    if dataset.summary_metrics:
        story.append(Paragraph("Indicadores de síntesis", section_style))
        kpi_headers = [Paragraph(f"<b>{_esc(k)}</b>", header_cell_style) for k, _ in dataset.summary_metrics]
        kpi_vals = [Paragraph(f"<b>{_esc(v)}</b>", cell_style) for _, v in dataset.summary_metrics]
        col_w = avail_width / len(dataset.summary_metrics)
        kpi_tbl = Table([kpi_headers, kpi_vals], colWidths=[col_w] * len(dataset.summary_metrics))
        kpi_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#f8fafc")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#94a3b8")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(kpi_tbl)
        story.append(Spacer(1, 0.35 * cm))

    png_bytes = render_chart_png(dataset.chart_title, dataset.chart_kind, dataset.chart_series)
    img_w = min(avail_width * 0.85, 15.5 * cm)
    img_h = img_w * (2.9 / 6.8)
    story.append(Image(BytesIO(png_bytes), width=img_w, height=img_h))
    story.append(Spacer(1, 0.35 * cm))

    story.append(Paragraph("Detalle de registros", section_style))
    ncols = max(1, len(dataset.columns))
    col_width = avail_width / ncols
    tbl_data = [[Paragraph(f"<b>{_esc(col)}</b>", header_cell_style) for col in dataset.columns]]
    for row in dataset.rows[:200]:
        tbl_data.append([Paragraph(_esc(val)[:280], cell_style) for val in row])

    data_table = Table(tbl_data, colWidths=[col_width] * ncols, repeatRows=1)
    data_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0284c7")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e2e8f0")),
                ("PADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(data_table)

    if dataset.recommendations:
        story.append(Spacer(1, 0.35 * cm))
        story.append(Paragraph("Recomendaciones ejecutivas", section_style))
        for idx, rec in enumerate(dataset.recommendations, start=1):
            story.append(Paragraph(_esc(f"{idx}. {rec}"), cell_style))
            story.append(Spacer(1, 0.12 * cm))

    doc.build(story)
    return buf.getvalue()
