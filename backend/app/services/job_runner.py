"""Download job orchestration that connects the DB-agnostic
``download_manager`` primitives (search + download) to the actual
database and the real-time WebSocket broadcaster.

This module is intentionally separate from ``download_manager.py``
(which has zero DB/FastAPI dependencies) so that layer stays easily
testable in isolation. ``job_runner`` is the "glue": for each reference
selected by the user it performs, in order:

  1. Multi-provider search (``app.services.search_orchestrator``), async,
     querying every enabled provider concurrently.
  2. Picks the best ranked candidate with a usable ``pdf_url``.
  3. Resolves a safe destination filename/folder
     (``app.services.filename_manager``).
  4. Performs the real, validated download
     (``app.services.download_manager.download_candidate``).
  5. Persists every state transition to the ``Download`` /
     ``Reference`` rows and broadcasts a real progress event over the
     project's WebSocket connection after each step.

References are processed ONE AT A TIME in the order they were
selected (never all concurrently) per the user's explicit requirement
that a "download all" action goes through each item sequentially:
search -> pick -> download -> move to next. This also keeps provider
APIs from being hammered by a big concurrent fan-out.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.models import Download, Project, Reference
from app.services.download_manager import download_candidate
from app.services.filename_manager import build_filename, resolve_duplicate_path, resolve_output_folder
from app.services.search_orchestrator import search_reference

logger = logging.getLogger("app.services.job_runner")

# Tracks which projects currently have an active (running) batch job, so a
# second "download all" click while one is already running is a no-op
# instead of starting overlapping jobs for the same project.
_ACTIVE_PROJECT_JOBS: set[str] = set()

# Lets pause/cancel actions signal a running job without needing direct
# references between requests (each HTTP request gets its own DB session).
_CANCELLED_DOWNLOAD_IDS: set[str] = set()
_PAUSED_DOWNLOAD_IDS: set[str] = set()


def _reference_to_dict(reference: Reference) -> dict:
    import json

    authors = reference.authors
    if isinstance(authors, str):
        try:
            parsed = json.loads(authors)
            authors = parsed if isinstance(parsed, list) else [authors]
        except Exception:
            authors = [a.strip() for a in authors.split(";") if a.strip()] or [authors]

    return {
        "id": reference.id,
        "title": reference.title,
        "authors": authors or [],
        "year": reference.year,
        "journal": reference.journal,
        "doi": reference.doi,
    }


async def _broadcast(project_id: str, event: dict) -> None:
    """Best-effort broadcast; downloads must keep progressing even if no
    WebSocket client is currently connected or the broadcaster import
    fails for any reason."""
    try:
        from app.api.routes.downloads import broadcaster

        await broadcaster.broadcast(project_id, event)
    except Exception as exc:  # pragma: no cover - defensive
        logger.debug("Broadcast skipped (%s): %s", project_id, exc)


def _download_row_event(download: Download, reference: Reference) -> dict:
    return {
        "id": download.id,
        "reference_id": download.reference_id,
        "reference_title": reference.title,
        "file_path": download.file_path,
        "source_url": download.source_url,
        "file_size": download.file_size,
        "downloaded_bytes": download.file_size if download.status == "completed" else None,
        "checksum": download.checksum,
        "status": download.status,
        "progress_pct": 100 if download.status in ("completed", "failed", "cancelled") else (
            5 if download.status in ("searching", "queued") else 50
        ),
        "retry_count": 0,
        "started_at": download.started_at.isoformat() if download.started_at else None,
        "completed_at": download.completed_at.isoformat() if download.completed_at else None,
        "error_message": download.error_message,
        "provider_name": getattr(download, "_provider_name", None),
    }


async def _process_one_reference(
    project: Project,
    reference: Reference,
    download: Download,
    db: Session,
) -> None:
    """Run the real search -> pick -> download pipeline for one reference."""
    from datetime import datetime

    if download.id in _CANCELLED_DOWNLOAD_IDS:
        download.status = "cancelled"
        db.commit()
        await _broadcast(project.id, _download_row_event(download, reference))
        return

    # --- Step 1: mark as in-progress / searching, broadcast immediately ---
    download.status = "in_progress"
    download.started_at = datetime.utcnow()
    reference.status = "searching"
    db.commit()
    await _broadcast(project.id, _download_row_event(download, reference))

    ref_dict = _reference_to_dict(reference)

    # --- Step 2: real multi-provider search ---
    try:
        results = await search_reference(ref_dict)
    except Exception as exc:
        logger.warning("Search failed for reference %s: %s", reference.id, exc)
        results = []

    best = next((r for r in results if r.get("pdf_url")), None)

    if best is None:
        download.status = "failed"
        download.error_message = "No authorized open-access full-text copy was found by any provider."
        download.completed_at = datetime.utcnow()
        reference.status = "not_found" if not results else "metadata_only"
        db.commit()
        await _broadcast(project.id, _download_row_event(download, reference))
        return

    download._provider_name = best.get("source")  # transient, for the broadcast event only
    reference.status = "downloading"
    download.source_url = best.get("pdf_url")
    db.commit()
    await _broadcast(project.id, _download_row_event(download, reference))

    if download.id in _CANCELLED_DOWNLOAD_IDS:
        download.status = "cancelled"
        db.commit()
        await _broadcast(project.id, _download_row_event(download, reference))
        return

    # --- Step 3: resolve destination path ---
    output_base = project.output_directory or str(settings.downloads_dir)
    folder = resolve_output_folder(output_base, ref_dict, settings.FOLDER_ORGANIZATION_MODE)
    filename = build_filename(ref_dict, settings.FILENAME_TEMPLATE + ".pdf" if not settings.FILENAME_TEMPLATE.endswith(".pdf") else settings.FILENAME_TEMPLATE)
    dest_path = resolve_duplicate_path(str(__import__("os").path.join(folder, filename)))

    # --- Step 4: real, validated download ---
    try:
        outcome = await download_candidate(best["pdf_url"], dest_path, max_size_mb=settings.MAX_FILE_SIZE_MB, timeout=settings.REQUEST_TIMEOUT)
    except Exception as exc:
        logger.error("Unexpected error downloading reference %s: %s", reference.id, exc)
        outcome = {"status": "network_error", "error": str(exc), "file_path": None, "file_size": None, "sha256": None}

    download.completed_at = datetime.utcnow()
    if outcome.get("status") == "success":
        download.status = "completed"
        download.file_path = outcome.get("file_path")
        download.file_size = outcome.get("file_size")
        download.checksum = outcome.get("sha256")
        reference.status = "downloaded"
    else:
        download.status = "failed"
        download.error_message = outcome.get("error") or outcome.get("status")
        reference.status = "failed"

    db.commit()
    await _broadcast(project.id, _download_row_event(download, reference))


async def _run_batch(project_id: str, reference_ids: list[str], db: Session) -> None:
    """Process references ONE AT A TIME, in the given order."""
    if project_id in _ACTIVE_PROJECT_JOBS:
        logger.info("A download job is already running for project %s; ignoring duplicate start.", project_id)
        return

    _ACTIVE_PROJECT_JOBS.add(project_id)
    try:
        project = db.get(Project, project_id)
        if project is None:
            return

        for reference_id in reference_ids:
            reference = db.get(Reference, reference_id)
            if reference is None:
                continue

            download = (
                db.query(Download)
                .filter(Download.reference_id == reference_id)
                .order_by(Download.created_at.desc())
                .first()
            )
            if download is None or download.status in ("completed",):
                download = Download(reference_id=reference_id, status="queued")
                db.add(download)
                db.commit()
                db.refresh(download)

            # Respect a pause requested mid-batch: wait here rather than
            # skipping, so resuming continues the same batch.
            while download.id in _PAUSED_DOWNLOAD_IDS:
                await asyncio.sleep(1)

            await _process_one_reference(project, reference, download, db)
    finally:
        _ACTIVE_PROJECT_JOBS.discard(project_id)


async def start_download_job(project_id: str, reference_ids: list[str], db: Session, broadcaster: Any = None) -> dict:
    """Kick off a real, sequential download batch for the given references.

    This is itself a coroutine (not a blocking call): calling it directly
    with ``await`` would run the whole batch to completion before
    returning, which could take a very long time for large batches. The
    intended usage from an HTTP route is therefore:

        background_tasks.add_task(start_download_job, project_id, reference_ids, db)

    FastAPI's ``BackgroundTasks`` awaits coroutine callables on the same
    running event loop *after* the HTTP response has already been sent,
    so the request returns immediately while downloads keep progressing
    and broadcasting real events over the project's WebSocket connection.

    Args:
        project_id: The project these references belong to.
        reference_ids: Ordered list of reference IDs to process, one at
            a time (search, then download, then move to the next).
        db: The SQLAlchemy session from the triggering request. A fresh
            session bound to the same engine is used for the background
            task since the request's session will close once the HTTP
            response is sent.
        broadcaster: Unused directly (kept for API-compatibility with the
            caller's signature) -- this module imports the real
            broadcaster singleton itself to avoid a circular import at
            module load time.

    Returns:
        A small JSON-serializable summary of what was scheduled.
    """
    from app.database.session import SessionLocal

    async def _runner() -> None:
        session = SessionLocal()
        try:
            await _run_batch(project_id, reference_ids, session)
        finally:
            session.close()

    await _runner()

    return {"project_id": project_id, "scheduled": len(reference_ids), "mode": "sequential"}


async def pause_download(download_id: str, db: Session, broadcaster: Any = None) -> dict:
    """Pause a running download; the batch loop checks this flag between items."""
    _PAUSED_DOWNLOAD_IDS.add(download_id)
    download = db.get(Download, download_id)
    if download is not None and download.status == "in_progress":
        download.status = "paused"
        db.commit()
    return {"download_id": download_id, "paused": True}


async def resume_download(download_id: str, db: Session, broadcaster: Any = None) -> dict:
    """Resume a paused download."""
    _PAUSED_DOWNLOAD_IDS.discard(download_id)
    download = db.get(Download, download_id)
    if download is not None and download.status == "paused":
        download.status = "queued"
        db.commit()
    return {"download_id": download_id, "resumed": True}


async def cancel_download(download_id: str, db: Session, broadcaster: Any = None) -> dict:
    """Cancel a queued/in-progress download."""
    _CANCELLED_DOWNLOAD_IDS.add(download_id)
    _PAUSED_DOWNLOAD_IDS.discard(download_id)
    download = db.get(Download, download_id)
    if download is not None and download.status not in ("completed",):
        download.status = "cancelled"
        db.commit()
    return {"download_id": download_id, "cancelled": True}


async def retry_download(download_id: str, db: Session, broadcaster: Any = None) -> dict:
    """Retry a failed/cancelled download by re-scheduling its reference."""
    _CANCELLED_DOWNLOAD_IDS.discard(download_id)
    download = db.get(Download, download_id)
    if download is None:
        return {"download_id": download_id, "retried": False}

    download.status = "queued"
    download.error_message = None
    db.commit()

    reference = db.get(Reference, download.reference_id)
    if reference is not None:
        await start_download_job(reference.project_id, [reference.id], db)

    return {"download_id": download_id, "retried": True}
