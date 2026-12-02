"""openpyxl workbook builder with styled tables and native Excel charts."""

from __future__ import annotations

from io import BytesIO
import re

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.services.reports.data import ReportDataset

_ILLEGAL_XLSX_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _clean_cell(val: object) -> object:
    if val is None:
        return "—"
    if isinstance(val, (int, float, bool)):
        return val
    return _ILLEGAL_XLSX_RE.sub("", str(val))[:32000]


def _autosize(ws) -> None:
    for idx, col_cells in enumerate(ws.columns, start=1):
        max_len = max((len(str(c.value or "")) for c in col_cells), default=10)
        ws.column_dimensions[get_column_letter(idx)].width = min(max(max_len + 3, 12), 48)


def build_xlsx(dataset: ReportDataset) -> bytes:
    """Render ``dataset`` into a styled multi-sheet Excel (``.xlsx``) workbook."""
    wb = Workbook()
    ws_sum = wb.active
    ws_sum.title = "Resumen"

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    accent_fill = PatternFill(start_color="0284C7", end_color="0284C7", fill_type="solid")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    title_font = Font(name="Calibri", size=14, bold=True, color="0F172A")
    sub_font = Font(name="Calibri", size=10, italic=True, color="475569")
    th_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    bold_font = Font(name="Calibri", size=10, bold=True, color="0F172A")
    cell_font = Font(name="Calibri", size=10, color="1E293B")

    cat_label = "Reporte gerencial" if dataset.category == "executive" else "Reporte operacional"
    ws_sum["A1"] = f"{dataset.platform_name} — {dataset.title}"
    ws_sum["A1"].font = title_font
    ws_sum["A2"] = f"{dataset.organization} · {cat_label} · {dataset.description}"
    ws_sum["A2"].font = sub_font

    filters_txt = "; ".join(f"{k}: {v}" for k, v in dataset.applied_filters.items())
    meta = [
        ("Periodo analizado", f"{dataset.date_from:%Y-%m-%d %H:%M UTC} a {dataset.date_to:%Y-%m-%d %H:%M UTC}"),
        ("Fecha de generación", f"{dataset.generated_at:%Y-%m-%d %H:%M:%S UTC}"),
        ("Generado por", dataset.generated_by),
        ("Filtros aplicados", filters_txt),
    ]
    row_cursor = 4
    for k, v in meta:
        c1 = ws_sum.cell(row=row_cursor, column=1, value=k)
        c2 = ws_sum.cell(row=row_cursor, column=2, value=_clean_cell(v))
        c1.font = bold_font
        c2.font = cell_font
        c1.fill = zebra_fill
        c1.border = border
        c2.border = border
        row_cursor += 1

    row_cursor += 1
    ws_sum.cell(row=row_cursor, column=1, value="Indicador").font = th_font
    ws_sum.cell(row=row_cursor, column=1).fill = header_fill
    ws_sum.cell(row=row_cursor, column=2, value="Valor").font = th_font
    ws_sum.cell(row=row_cursor, column=2).fill = header_fill
    row_cursor += 1
    for mk, mv in dataset.summary_metrics:
        c1 = ws_sum.cell(row=row_cursor, column=1, value=_clean_cell(mk))
        c2 = ws_sum.cell(row=row_cursor, column=2, value=_clean_cell(mv))
        c1.font = cell_font
        c2.font = bold_font
        c1.border = border
        c2.border = border
        row_cursor += 1

    # Chart series table on Summary sheet + native openpyxl chart
    row_cursor += 1
    chart_header_row = row_cursor
    ws_sum.cell(row=chart_header_row, column=1, value="Categoría").font = th_font
    ws_sum.cell(row=chart_header_row, column=1).fill = accent_fill
    ws_sum.cell(row=chart_header_row, column=2, value=dataset.chart_title[:40]).font = th_font
    ws_sum.cell(row=chart_header_row, column=2).fill = accent_fill

    series_rows = dataset.chart_series or [("Sin datos", 0.0)]
    for offset, (lbl, val) in enumerate(series_rows, start=1):
        r_idx = chart_header_row + offset
        ws_sum.cell(row=r_idx, column=1, value=_clean_cell(lbl)).border = border
        ws_sum.cell(row=r_idx, column=2, value=float(val)).border = border
    chart_end_row = chart_header_row + len(series_rows)

    data_ref = Reference(ws_sum, min_col=2, min_row=chart_header_row, max_row=chart_end_row)
    cats_ref = Reference(ws_sum, min_col=1, min_row=chart_header_row + 1, max_row=chart_end_row)

    if dataset.chart_kind == "pie" and sum(v for _, v in series_rows) > 0:
        chart = PieChart()
        chart.title = dataset.chart_title
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)
    elif dataset.chart_kind == "line":
        chart = LineChart()
        chart.title = dataset.chart_title
        chart.style = 10
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)
    else:
        chart = BarChart()
        chart.type = "col"
        chart.style = 10
        chart.title = dataset.chart_title
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)
    chart.width = 16
    chart.height = 9
    ws_sum.add_chart(chart, "D4")

    if dataset.recommendations:
        rec_row = chart_end_row + 2
        ws_sum.cell(row=rec_row, column=1, value="Recomendaciones ejecutivas").font = bold_font
        for idx, rec in enumerate(dataset.recommendations, start=1):
            c = ws_sum.cell(row=rec_row + idx, column=1, value=_clean_cell(f"{idx}. {rec}"))
            c.font = cell_font

    _autosize(ws_sum)

    # --- Second sheet: detailed records ---
    ws_data = wb.create_sheet(title="Datos")
    for c_idx, col_name in enumerate(dataset.columns, start=1):
        cell = ws_data.cell(row=1, column=c_idx, value=_clean_cell(col_name))
        cell.font = th_font
        cell.fill = accent_fill
        cell.alignment = Alignment(horizontal="left", vertical="center")
        cell.border = border

    for r_idx, row in enumerate(dataset.rows, start=2):
        for c_idx in range(1, len(dataset.columns) + 1):
            val = row[c_idx - 1] if (c_idx - 1) < len(row) else "—"
            cell = ws_data.cell(row=r_idx, column=c_idx, value=_clean_cell(val))
            cell.font = cell_font
            if r_idx % 2 == 1:
                cell.fill = zebra_fill
            cell.border = border

    ws_data.freeze_panes = "A2"
    _autosize(ws_data)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
