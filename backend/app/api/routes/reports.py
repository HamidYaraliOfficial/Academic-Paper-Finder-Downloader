"""Report generation and export download routes."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.models import Download, Project, Reference, SearchResult
from app.database.session import get_db
from app.schemas.reference import ReferenceRead
from app.schemas.report import GenerateReportRequest, GenerateReportResponse, ReportSummary

router = APIRouter()

_SUPPORTED_FORMATS = {"xlsx", "csv", "pdf", "html", "json", "txt"}

_CONTENT_TYPES = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv",
    "pdf": "application/pdf",
    "html": "text/html",
    "json": "application/json",
    "txt": "text/plain",
}


def _get_project_or_404(project_id: str, db: Session) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


def _compute_summary(project_id: str, db: Session) -> ReportSummary:
    """Compute a report summary directly from the database (never fabricated)."""
    references = db.query(Reference).filter(Reference.project_id == project_id).all()
    total = len(references)

    downloads = (
        db.query(Download)
        .join(Reference, Download.reference_id == Reference.id)
        .filter(Reference.project_id == project_id)
        .all()
    )

    successfully_downloaded = sum(1 for d in downloads if d.status == "completed")
    download_failed = sum(1 for d in downloads if d.status == "failed")
    total_downloaded_size = sum(d.file_size or 0 for d in downloads if d.status == "completed")

    status_counts = {r.status: 0 for r in references}
    for r in references:
        status_counts[r.status] = status_counts.get(r.status, 0) + 1

    already_existed = status_counts.get("already_exists", 0)
    paywalled = status_counts.get("paywalled", 0)
    not_found = status_counts.get("not_found", 0)
    requires_review = status_counts.get("manual_review", 0)
    metadata_only = status_counts.get("metadata_only", 0)
    duplicates = status_counts.get("duplicate", 0)

    retrieval_pct = round((successfully_downloaded / total) * 100, 2) if total else 0.0

    by_year: dict[str, int] = {}
    for r in references:
        if r.year:
            key = str(r.year)
            by_year[key] = by_year.get(key, 0) + 1

    by_failure_reason: dict[str, int] = {}
    for d in downloads:
        if d.status == "failed" and d.error_message:
            # Use a short, stable bucket label rather than the full raw message.
            reason = d.error_message.split(":")[0].strip()[:60] or "Unknown"
            by_failure_reason[reason] = by_failure_reason.get(reason, 0) + 1

    daily_activity_counts: dict[str, int] = {}
    for d in downloads:
        if d.completed_at:
            day = d.completed_at.date().isoformat()
            daily_activity_counts[day] = daily_activity_counts.get(day, 0) + 1
    daily_activity = [{"date": d, "count": c} for d, c in sorted(daily_activity_counts.items())]

    return ReportSummary(
        total_references=total,
        successfully_downloaded=successfully_downloaded,
        already_existed=already_existed,
        paywalled=paywalled,
        not_found=not_found,
        requires_review=requires_review,
        download_failed=download_failed,
        metadata_only=metadata_only,
        duplicates=duplicates,
        overall_retrieval_percentage=retrieval_pct,
        sources_queried=0,
        total_processing_time_seconds=None,
        total_downloaded_size_bytes=total_downloaded_size,
        by_year=by_year,
        by_repository={},  # Download has no provider_id column yet; left empty rather than guessed.
        by_failure_reason=by_failure_reason,
        by_topic={},  # No topic/category classification implemented yet; left empty rather than guessed.
        daily_activity=daily_activity,
    )


@router.post(
    "/projects/{project_id}/reports/generate",
    response_model=GenerateReportResponse,
    tags=["reports"],
)
def generate_project_report(
    project_id: str,
    payload: GenerateReportRequest,
    db: Session = Depends(get_db),
) -> GenerateReportResponse:
    """Generate a comprehensive report for a project in the requested formats.

    Delegates the actual file generation to
    ``app.services.report_generator.generate_report``, built in parallel. Until
    that module exists, returns HTTP 501 so this router still starts and is
    testable now. The summary itself is always computed live from the database.
    """
    _get_project_or_404(project_id, db)

    requested_formats = [f.lower() for f in payload.formats]
    invalid = [f for f in requested_formats if f not in _SUPPORTED_FORMATS]
    if invalid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported report format(s): {invalid}. Supported: {sorted(_SUPPORTED_FORMATS)}",
        )

    summary = _compute_summary(project_id, db)

    try:
        from app.services.report_generator import generate_report  # type: ignore
    except ImportError:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=(
                "Report generator service is not yet available "
                "(app.services.report_generator.generate_report not implemented)."
            ),
        )

    output_dir = settings.reports_dir / project_id
    output_dir.mkdir(parents=True, exist_ok=True)

    files: dict[str, str] = generate_report(
        project_id=project_id,
        formats=requested_formats,
        output_dir=str(output_dir),
        db=db,
    )

    return GenerateReportResponse(project_id=project_id, summary=summary, files=files)


@router.get("/reports/{project_id}/summary", response_model=ReportSummary, tags=["reports"])
@router.get("/projects/{project_id}/reports/summary", response_model=ReportSummary, tags=["reports"])
def get_report_summary(project_id: str, db: Session = Depends(get_db)) -> ReportSummary:
    """Return the live (always up to date) report summary for a project."""
    _get_project_or_404(project_id, db)
    return _compute_summary(project_id, db)


@router.get("/reports/{project_id}/details", tags=["reports"])
def get_report_details(
    project_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[ReferenceRead]:
    """Return the detailed per-reference results table for the Reports & Analytics page."""
    _get_project_or_404(project_id, db)
    query = db.query(Reference).filter(Reference.project_id == project_id).order_by(Reference.created_at.asc())
    offset = (page - 1) * page_size
    rows = query.offset(offset).limit(page_size).all()
    return [ReferenceRead.model_validate(r) for r in rows]


@router.get("/reports/{project_id}/provider-statistics", tags=["reports"])
def get_provider_statistics(project_id: str, db: Session = Depends(get_db)) -> list[dict]:
    """Return per-provider discovered/downloaded counts for a project, from the database."""
    _get_project_or_404(project_id, db)

    reference_ids = [r.id for r in db.query(Reference.id).filter(Reference.project_id == project_id).all()]
    if not reference_ids:
        return []

    results = (
        db.query(SearchResult)
        .filter(SearchResult.reference_id.in_(reference_ids))
        .all()
    )

    stats: dict[str, dict[str, int]] = {}
    for r in results:
        name = r.provider.name if r.provider else "Unknown"
        bucket = stats.setdefault(name, {"discovered": 0, "downloaded": 0})
        bucket["discovered"] += 1

    downloads = (
        db.query(Download)
        .join(Reference, Download.reference_id == Reference.id)
        .filter(Reference.project_id == project_id, Download.status == "completed")
        .all()
    )
    # Downloads aren't directly linked to a provider in the schema; without a
    # provider_id on Download we can only report discovery stats accurately.
    # (Left as 0 rather than guessing/fabricating a provider attribution.)

    return [
        {"provider_name": name, "discovered": v["discovered"], "downloaded": v["downloaded"]}
        for name, v in sorted(stats.items())
    ]


@router.get("/reports/{project_id}/export", tags=["reports"])
def export_report_flat(
    project_id: str,
    format: str = Query(default="csv"),
    categories: str | None = None,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Export the report in the requested format (flat route used by the frontend).

    Falls back to generating a simple CSV/JSON on the fly from live database
    data when no pre-generated report file exists yet, so the export button
    always produces something real rather than a 404.
    """
    _get_project_or_404(project_id, db)
    fmt = format.lower()

    # Prefer a previously generated file if one exists.
    report_dir = settings.reports_dir / project_id
    candidate = report_dir / f"Download_Report.{fmt}"
    if candidate.exists():
        return FileResponse(
            path=str(candidate),
            media_type=_CONTENT_TYPES.get(fmt, "application/octet-stream"),
            filename=candidate.name,
        )

    references = db.query(Reference).filter(Reference.project_id == project_id).order_by(Reference.created_at.asc()).all()

    if fmt == "json":
        import json as _json

        data = _json.dumps(
            {
                "summary": _compute_summary(project_id, db).model_dump(),
                "references": [ReferenceRead.model_validate(r).model_dump(mode="json") for r in references],
            },
            ensure_ascii=False,
            indent=2,
        )
        return StreamingResponse(
            io.BytesIO(data.encode("utf-8")),
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename=report_{project_id}.json"},
        )

    # Default / fallback: CSV
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["title", "authors", "year", "journal", "doi", "status", "matching_confidence"])
    for r in references:
        writer.writerow([r.title, r.authors, r.year, r.journal, r.doi, r.status, r.matching_confidence])
    data = buffer.getvalue()
    return StreamingResponse(
        io.BytesIO(data.encode("utf-8")),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=report_{project_id}.csv"},
    )


@router.get("/projects/{project_id}/reports/download/{format}", tags=["reports"])
def download_report_file(project_id: str, format: str, db: Session = Depends(get_db)) -> FileResponse:
    """Download a previously generated report file for a project in a given format."""
    _get_project_or_404(project_id, db)

    fmt = format.lower()
    if fmt not in _SUPPORTED_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported report format: {format}. Supported: {sorted(_SUPPORTED_FORMATS)}",
        )

    report_dir = settings.reports_dir / project_id
    candidate = report_dir / f"Download_Report.{fmt}"

    if not candidate.exists():
        # Fall back to any file with a matching extension in the project's report folder.
        matches = list(report_dir.glob(f"*.{fmt}")) if report_dir.exists() else []
        if not matches:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No {fmt} report has been generated for this project yet.",
            )
        candidate = matches[0]

    return FileResponse(
        path=str(candidate),
        media_type=_CONTENT_TYPES.get(fmt, "application/octet-stream"),
        filename=candidate.name,
    )
