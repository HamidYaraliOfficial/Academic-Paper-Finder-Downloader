"""CRUD and bulk operations for References within a project, plus file/text import."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import sanitize_filename
from app.database.models import Project, Reference
from app.database.session import get_db
from app.schemas.reference import (
    BulkDeleteRequest,
    BulkStatusUpdateRequest,
    ImportReferencesResponse,
    ReferenceCreate,
    ReferenceRead,
    ReferenceUpdate,
)

router = APIRouter()


def _get_project_or_404(project_id: str, db: Session) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


def _extract_or_501(file_path: str, file_type: str) -> list[dict]:
    """Call the reference extractor service, or raise 501 if not yet available."""
    try:
        from app.services.reference_extractor import extract_references  # type: ignore
    except ImportError:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=(
                "Reference extraction service is not yet available "
                "(app.services.reference_extractor.extract_references not implemented)."
            ),
        )
    return extract_references(file_path, file_type)


def _create_references_from_items(project_id: str, items: list[dict], db: Session) -> list[Reference]:
    created_refs: list[Reference] = []
    for item in items:
        reference = Reference(
            project_id=project_id,
            status=item.get("status") or "pending",
            title=item.get("title"),
            original_reference=item.get("original_reference"),
            normalized_reference=item.get("normalized_reference"),
            authors=(
                json.dumps(item["authors"]) if isinstance(item.get("authors"), list) else item.get("authors")
            ),
            year=item.get("year"),
            journal=item.get("journal"),
            doi=item.get("doi"),
            isbn=item.get("isbn"),
            issn=item.get("issn"),
            url=item.get("url"),
            matching_confidence=item.get("matching_confidence"),
        )
        db.add(reference)
        created_refs.append(reference)

    db.commit()
    for ref in created_refs:
        db.refresh(ref)
    return created_refs


@router.post(
    "/projects/{project_id}/references",
    response_model=ReferenceRead,
    status_code=status.HTTP_201_CREATED,
    tags=["references"],
)
def create_reference(project_id: str, payload: ReferenceCreate, db: Session = Depends(get_db)) -> Reference:
    """Manually add a single reference to a project."""
    _get_project_or_404(project_id, db)

    reference = Reference(project_id=project_id, status="pending", **payload.model_dump())
    db.add(reference)
    db.commit()
    db.refresh(reference)
    return reference


@router.post(
    "/projects/{project_id}/references/manual",
    response_model=ReferenceRead,
    status_code=status.HTTP_201_CREATED,
    tags=["references"],
)
def create_manual_reference(
    project_id: str,
    payload: dict,
    db: Session = Depends(get_db),
) -> Reference:
    """Add a single reference by DOI, title, and/or URL (used by the New Project form).

    Accepts a loosely-typed body (``doi``, ``title``, ``url``, ``authors``,
    ``year``) so the frontend's simple manual-entry form can post directly
    without a strict schema; unknown/empty fields are ignored.
    """
    _get_project_or_404(project_id, db)

    reference = Reference(
        project_id=project_id,
        status="pending",
        title=payload.get("title") or None,
        doi=payload.get("doi") or None,
        url=payload.get("url") or None,
        authors=payload.get("authors") or None,
        year=payload.get("year") or None,
        original_reference=payload.get("title") or payload.get("doi") or payload.get("url"),
    )
    db.add(reference)
    db.commit()
    db.refresh(reference)
    return reference


@router.get(
    "/projects/{project_id}/references",
    response_model=list[ReferenceRead],
    tags=["references"],
)
def list_references(
    project_id: str,
    status_filter: str | None = None,
    db: Session = Depends(get_db),
) -> list[Reference]:
    """List all references in a project, optionally filtered by status."""
    _get_project_or_404(project_id, db)

    query = db.query(Reference).filter(Reference.project_id == project_id)
    if status_filter:
        query = query.filter(Reference.status == status_filter)
    return query.order_by(Reference.created_at.asc()).all()


@router.get("/references/{reference_id}", response_model=ReferenceRead, tags=["references"])
def get_reference(reference_id: str, db: Session = Depends(get_db)) -> Reference:
    """Retrieve a single reference by ID."""
    reference = db.get(Reference, reference_id)
    if reference is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reference not found")
    return reference


@router.put("/references/{reference_id}", response_model=ReferenceRead, tags=["references"])
def update_reference(reference_id: str, payload: ReferenceUpdate, db: Session = Depends(get_db)) -> Reference:
    """Manually correct/update a reference's fields."""
    reference = db.get(Reference, reference_id)
    if reference is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reference not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(reference, field, value)

    db.commit()
    db.refresh(reference)
    return reference


@router.delete(
    "/references/{reference_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["references"],
    response_model=None,
)
def delete_reference(reference_id: str, db: Session = Depends(get_db)) -> None:
    """Delete a single reference."""
    reference = db.get(Reference, reference_id)
    if reference is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reference not found")

    db.delete(reference)
    db.commit()
    return None


@router.post("/references/bulk-delete", status_code=status.HTTP_200_OK, tags=["references"])
def bulk_delete_references(payload: BulkDeleteRequest, db: Session = Depends(get_db)) -> dict:
    """Delete multiple references at once."""
    deleted = (
        db.query(Reference)
        .filter(Reference.id.in_(payload.reference_ids))
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"deleted_count": deleted}


@router.post("/references/bulk-status", status_code=status.HTTP_200_OK, tags=["references"])
def bulk_update_status(payload: BulkStatusUpdateRequest, db: Session = Depends(get_db)) -> dict:
    """Update the status of multiple references at once (e.g. bulk retry/select for download)."""
    updated = (
        db.query(Reference)
        .filter(Reference.id.in_(payload.reference_ids))
        .update({"status": payload.status}, synchronize_session=False)
    )
    db.commit()
    return {"updated_count": updated}


@router.post(
    "/projects/{project_id}/references/bulk",
    status_code=status.HTTP_200_OK,
    tags=["references"],
)
def bulk_reference_action(
    project_id: str,
    payload: dict,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict:
    """Unified bulk action endpoint used by the Reference Library page.

    Body: ``{"action": "retry"|"download"|"delete"|"export"|"merge",
    "reference_ids": [...], ...extra}``.
    """
    _get_project_or_404(project_id, db)

    action = payload.get("action")
    reference_ids: list[str] = payload.get("reference_ids") or []
    if not action or not reference_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="action and reference_ids are required")

    query = db.query(Reference).filter(
        Reference.project_id == project_id, Reference.id.in_(reference_ids)
    )

    if action == "delete":
        affected = query.delete(synchronize_session=False)
        db.commit()
        return {"affected": affected}

    if action == "retry":
        affected = query.update({"status": "pending"}, synchronize_session=False)
        db.commit()
        return {"affected": affected}

    if action == "download":
        refs = query.all()
        affected = query.update({"status": "queued"}, synchronize_session=False)
        db.commit()

        reference_ids = [r.id for r in refs]

        async def _runner() -> None:
            from app.database.session import SessionLocal
            from app.services.job_runner import start_download_job

            session = SessionLocal()
            try:
                await start_download_job(project_id=project_id, reference_ids=reference_ids, db=session)
            finally:
                session.close()

        background_tasks.add_task(_runner)
        return {"affected": affected}

    if action == "merge":
        # Merge duplicates into the first selected reference, deleting the rest.
        refs = query.all()
        if len(refs) < 2:
            return {"affected": 0}
        keep, *rest = refs
        for r in rest:
            db.delete(r)
        db.commit()
        return {"affected": len(rest)}

    if action == "export":
        # Exporting is handled by the dedicated /export endpoint; this just
        # acknowledges the bulk selection was valid.
        return {"affected": len(reference_ids)}

    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown bulk action: {action}")


@router.post(
    "/projects/{project_id}/references/import",
    response_model=ImportReferencesResponse,
    tags=["references"],
)
async def import_references(
    project_id: str,
    files: list[UploadFile] | None = None,
    file: UploadFile | None = None,
    db: Session = Depends(get_db),
) -> ImportReferencesResponse:
    """Import references from one or more uploaded files (DOCX, PDF, TXT, BIB, RIS, CSV, JSON).

    Accepts either a ``files`` list (the frontend's multi-file dropzone posts
    this field name) or a single ``file`` for backward compatibility. Every
    uploaded file is saved under ``data/projects/<project_id>/uploads/`` and
    handed off to ``app.services.reference_extractor.extract_references``.
    """
    _get_project_or_404(project_id, db)

    upload_list: list[UploadFile] = list(files) if files else ([file] if file else [])
    if not upload_list:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No file(s) provided under 'files' or 'file'.")

    upload_dir = settings.projects_dir / project_id / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    all_created: list[Reference] = []
    for upload in upload_list:
        safe_name = sanitize_filename(upload.filename or "upload")
        dest_path = upload_dir / safe_name

        contents = await upload.read()
        with open(dest_path, "wb") as f:
            f.write(contents)

        file_type = Path(safe_name).suffix.lstrip(".").lower()
        extracted = _extract_or_501(str(dest_path), file_type)
        all_created.extend(_create_references_from_items(project_id, extracted, db))

    return ImportReferencesResponse(imported_count=len(all_created), references=all_created)


@router.post(
    "/projects/{project_id}/references/import-text",
    response_model=ImportReferencesResponse,
    tags=["references"],
)
def import_pasted_references(
    project_id: str,
    payload: dict,
    db: Session = Depends(get_db),
) -> ImportReferencesResponse:
    """Import references from pasted bibliography text (the New Project 'paste' field)."""
    _get_project_or_404(project_id, db)

    text = (payload.get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="'text' must not be empty.")

    upload_dir = settings.projects_dir / project_id / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    temp_path = upload_dir / "pasted_references.txt"
    temp_path.write_text(text, encoding="utf-8")

    extracted = _extract_or_501(str(temp_path), "txt")
    created = _create_references_from_items(project_id, extracted, db)

    return ImportReferencesResponse(imported_count=len(created), references=created)


@router.post("/projects/{project_id}/references/export", tags=["references"])
def export_references(
    project_id: str,
    payload: dict,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Export selected (or all) references in a project as CSV, BibTeX, or JSON."""
    _get_project_or_404(project_id, db)

    fmt = (payload.get("format") or "csv").lower()
    reference_ids = payload.get("reference_ids")

    query = db.query(Reference).filter(Reference.project_id == project_id)
    if reference_ids:
        query = query.filter(Reference.id.in_(reference_ids))
    references = query.order_by(Reference.created_at.asc()).all()

    if fmt == "json":
        data = json.dumps(
            [ReferenceRead.model_validate(r).model_dump(mode="json") for r in references],
            ensure_ascii=False,
            indent=2,
        )
        return StreamingResponse(
            io.BytesIO(data.encode("utf-8")),
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename=references_{project_id}.json"},
        )

    if fmt == "bib":
        lines = []
        for r in references:
            key = (r.doi or r.id).replace("/", "_").replace(".", "_")
            lines.append(f"@article{{{key},")
            if r.title:
                lines.append(f"  title = {{{r.title}}},")
            if r.authors:
                lines.append(f"  author = {{{r.authors}}},")
            if r.year:
                lines.append(f"  year = {{{r.year}}},")
            if r.journal:
                lines.append(f"  journal = {{{r.journal}}},")
            if r.doi:
                lines.append(f"  doi = {{{r.doi}}},")
            lines.append("}\n")
        data = "\n".join(lines)
        return StreamingResponse(
            io.BytesIO(data.encode("utf-8")),
            media_type="application/x-bibtex",
            headers={"Content-Disposition": f"attachment; filename=references_{project_id}.bib"},
        )

    # Default: CSV
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["title", "authors", "year", "journal", "doi", "url", "status"])
    for r in references:
        writer.writerow([r.title, r.authors, r.year, r.journal, r.doi, r.url, r.status])
    data = buffer.getvalue()
    return StreamingResponse(
        io.BytesIO(data.encode("utf-8")),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=references_{project_id}.csv"},
    )
