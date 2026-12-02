"""Report orchestration service: generates binary files, persists metadata and audits."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import utcnow
from app.models import GeneratedReport
from app.repositories.base import paginate
from app.schemas.platform import GeneratedReportOut, ReportRequest, ReportTypeOut
from app.services import audit, serializers
from app.services.audit import Actor
from app.services.reports.data import REPORT_CATALOGUE, build_report_dataset
from app.services.reports.docx_builder import build_docx
from app.services.reports.pdf_builder import build_pdf
from app.services.reports.xlsx_builder import build_xlsx

MEDIA_TYPES: dict[str, str] = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def list_report_types() -> list[ReportTypeOut]:
    """Return the 13 operational and executive report definitions."""
    return list(REPORT_CATALOGUE)


def generate_report(db: Session, req: ReportRequest, generated_by_label: str, actor: Actor) -> tuple[bytes, str, str]:
    """Build the requested report file, record ``GeneratedReport`` and audit ``report_generated``.

    Returns ``(binary_content, file_name, media_type)``.
    """
    dataset = build_report_dataset(db, req, generated_by=generated_by_label)

    if req.format == "pdf":
        content = build_pdf(dataset)
    elif req.format == "docx":
        content = build_docx(dataset)
    else:
        content = build_xlsx(dataset)

    stamp = utcnow().strftime("%Y%m%d_%H%M%S")
    file_name = f"sentinelx_{req.report_type}_{stamp}.{req.format}"
    filters_json = req.filters.model_dump(exclude_none=True, mode="json") if req.filters else {}
    filters_json["date_from"] = dataset.date_from.isoformat()
    filters_json["date_to"] = dataset.date_to.isoformat()

    record = GeneratedReport(
        report_type=req.report_type,
        format=req.format,
        filters=filters_json,
        file_name=file_name,
        size_bytes=len(content),
        generated_by_id=actor.user_id,
    )
    db.add(record)
    db.flush()

    audit.record(
        db,
        module="reports",
        action="report_generated",
        actor=actor,
        entity_type="report",
        entity_id=record.id,
        details={
            "report_type": req.report_type,
            "format": req.format,
            "file_name": file_name,
            "size_bytes": len(content),
        },
    )
    return content, file_name, MEDIA_TYPES[req.format]


def list_history(db: Session, page: int, page_size: int) -> tuple[list[GeneratedReportOut], int]:
    """Paginated history of generated reports."""
    stmt = select(GeneratedReport).order_by(GeneratedReport.created_at.desc(), GeneratedReport.id.desc())
    rows, total = paginate(db, stmt, page, page_size)
    items = [
        GeneratedReportOut(
            id=r.id,
            report_type=r.report_type,
            format=r.format,
            filters=r.filters or {},
            file_name=r.file_name,
            size_bytes=r.size_bytes,
            generated_by=serializers.user_ref(r.generated_by),
            created_at=r.created_at,
        )
        for r in rows
    ]
    return items, total
