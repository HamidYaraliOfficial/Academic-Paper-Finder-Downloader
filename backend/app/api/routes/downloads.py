"""Download routes: queue management, controls, and real-time progress WebSocket.

Implements ``DownloadProgressBroadcaster``, an in-process pub/sub broadcaster
that the (future) download manager service can use to push real progress
events to connected WebSocket clients. No progress is simulated here — this
module only provides the real plumbing; actual download execution is the
responsibility of ``app.services.download_manager`` (built in parallel).
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.models import Download, Project, Reference
from app.database.session import get_db
from app.schemas.download import DownloadQueueStatus, DownloadRead, TriggerDownloadRequest

router = APIRouter()


class DownloadProgressBroadcaster:
    """In-process pub/sub broadcaster for real-time download progress events.

    Any service (e.g. a future ``download_manager``) can call
    ``await broadcaster.broadcast(project_id, event)`` to push a JSON-serializable
    event to every WebSocket client currently connected for that project.
    """

    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, project_id: str, websocket: WebSocket) -> None:
        """Register a new WebSocket connection for a project's progress stream."""
        await websocket.accept()
        async with self._lock:
            self._connections.setdefault(project_id, set()).add(websocket)

    async def disconnect(self, project_id: str, websocket: WebSocket) -> None:
        """Remove a WebSocket connection, cleaning up empty project sets."""
        async with self._lock:
            conns = self._connections.get(project_id)
            if conns is not None:
                conns.discard(websocket)
                if not conns:
                    self._connections.pop(project_id, None)

    async def broadcast(self, project_id: str, event: dict[str, Any]) -> None:
        """Send ``event`` (as JSON) to every client connected for ``project_id``.

        Dead connections are dropped silently; this never raises to the caller.
        """
        async with self._lock:
            targets = list(self._connections.get(project_id, ()))

        payload = json.dumps(event, default=str)
        for ws in targets:
            try:
                await ws.send_text(payload)
            except Exception:
                await self.disconnect(project_id, ws)

    def connection_count(self, project_id: str) -> int:
        """Number of clients currently connected for a project."""
        return len(self._connections.get(project_id, ()))


# Module-level singleton so route handlers and future services share one broadcaster.
broadcaster = DownloadProgressBroadcaster()


def _get_project_or_404(project_id: str, db: Session) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


def _downloads_query_for_project(project_id: str, db: Session):
    return (
        db.query(Download)
        .join(Reference, Download.reference_id == Reference.id)
        .filter(Reference.project_id == project_id)
    )


@router.get("/downloads", response_model=list[DownloadRead], tags=["downloads"])
def list_downloads_flat(project_id: str | None = None, db: Session = Depends(get_db)) -> list[Download]:
    """List downloads, optionally filtered by ``project_id`` (query parameter).

    This is the flat route the frontend calls (``GET /api/downloads?project_id=...``).
    """
    query = db.query(Download)
    if project_id:
        _get_project_or_404(project_id, db)
        query = query.join(Reference, Download.reference_id == Reference.id).filter(
            Reference.project_id == project_id
        )
    return query.order_by(Download.created_at.desc()).all()


@router.get("/projects/{project_id}/downloads", response_model=list[DownloadRead], tags=["downloads"])
def list_downloads(project_id: str, db: Session = Depends(get_db)) -> list[Download]:
    """List all download records for a project."""
    _get_project_or_404(project_id, db)
    return _downloads_query_for_project(project_id, db).order_by(Download.created_at.desc()).all()


def _schedule_download_job(background_tasks: BackgroundTasks, project_id: str, reference_ids: list[str]) -> None:
    """Schedule the real search+download batch to run AFTER the HTTP response
    is sent, via FastAPI's BackgroundTasks (so large batches never time out
    the triggering request). Uses its own DB session (the request's session
    closes once the response is sent).
    """
    from app.database.session import SessionLocal
    from app.services.job_runner import start_download_job

    async def _runner() -> None:
        session = SessionLocal()
        try:
            await start_download_job(project_id=project_id, reference_ids=reference_ids, db=session)
        finally:
            session.close()

    background_tasks.add_task(_runner)


@router.post("/downloads/start", response_model=DownloadRead, tags=["downloads"])
def start_download_flat(payload: dict, background_tasks: BackgroundTasks, db: Session = Depends(get_db)) -> Download:
    """Start a download for a single reference (the frontend's per-row 'Download' action).

    Body: ``{"reference_id": "..."}``. Creates a queued ``Download`` row
    immediately so the UI has something to show, then hands off to the
    download manager service to actually execute it in the background, so
    this request returns immediately.
    """
    reference_id = payload.get("reference_id")
    if not reference_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="reference_id is required")

    reference = db.get(Reference, reference_id)
    if reference is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reference not found")

    download = Download(id=str(uuid.uuid4()), reference_id=reference_id, status="queued")
    db.add(download)
    reference.status = "queued"
    db.commit()
    db.refresh(download)

    _schedule_download_job(background_tasks, reference.project_id, [reference.id])

    return download


@router.post("/projects/{project_id}/downloads/start", tags=["downloads"])
def start_downloads(
    project_id: str,
    payload: TriggerDownloadRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict:
    """Trigger downloads for selected (or all eligible) references in a project.

    Schedules the actual download execution (search -> download, one
    reference at a time, in the given order) to run in the background so
    this request returns immediately even for hundreds of references.
    """
    _get_project_or_404(project_id, db)

    query = db.query(Reference).filter(Reference.project_id == project_id)
    if payload.reference_ids:
        query = query.filter(Reference.id.in_(payload.reference_ids))
    references = query.all()

    if not references:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No matching references found")

    reference_ids = [r.id for r in references]
    for r in references:
        r.status = "queued"
    db.commit()

    _schedule_download_job(background_tasks, project_id, reference_ids)
    return {"project_id": project_id, "queued_count": len(references), "job": {"mode": "sequential", "scheduled": len(references)}}


@router.get(
    "/projects/{project_id}/downloads/queue",
    response_model=DownloadQueueStatus,
    tags=["downloads"],
)
def get_download_queue(project_id: str, db: Session = Depends(get_db)) -> DownloadQueueStatus:
    """Get the current download queue/status for a project, derived from the database."""
    _get_project_or_404(project_id, db)

    downloads = _downloads_query_for_project(project_id, db).all()

    queued = sum(1 for d in downloads if d.status == "queued")
    in_progress = sum(1 for d in downloads if d.status == "in_progress")
    completed = sum(1 for d in downloads if d.status == "completed")
    failed = sum(1 for d in downloads if d.status == "failed")

    items = [
        {
            "reference_id": d.reference_id,
            "download_id": d.id,
            "status": d.status,
            "progress_percent": None,
            "current_provider": None,
            "retry_count": 0,
            "error_message": d.error_message,
        }
        for d in downloads
    ]

    return DownloadQueueStatus(
        project_id=project_id,
        total=len(downloads),
        queued=queued,
        in_progress=in_progress,
        completed=completed,
        failed=failed,
        paused=False,
        items=items,
    )


class DownloadControlResponse(BaseModel):
    download_id: str
    action: str
    accepted: bool
    message: str | None = None


async def _dispatch_control_action(action: str, download_id: str, db: Session, background_tasks: BackgroundTasks | None = None) -> DownloadControlResponse:
    download = db.get(Download, download_id)
    if download is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Download not found")

    try:
        from app.services import job_runner as download_manager
    except ImportError:
        # Service not ready yet: still make simple local status transitions so
        # the UI remains usable (pause/resume/cancel/retry change the DB row).
        if action == "pause" and download.status == "in_progress":
            download.status = "paused"
        elif action == "resume" and download.status == "paused":
            download.status = "queued"
        elif action == "cancel":
            download.status = "cancelled"
        elif action == "retry":
            download.status = "queued"
            download.error_message = None
        db.commit()
        return DownloadControlResponse(
            download_id=download_id,
            action=action,
            accepted=True,
            message="Applied locally; download manager service not yet available for real execution.",
        )

    handler_name = f"{action}_download"
    handler = getattr(download_manager, handler_name, None)
    if handler is None:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=f"Download manager does not implement '{handler_name}' yet.",
        )

    if action == "retry" and background_tasks is not None:
        # Retrying re-runs the whole search+download pipeline for this
        # reference; schedule it in the background so this request returns
        # immediately instead of waiting for the download to finish.
        download.status = "queued"
        download.error_message = None
        db.commit()
        background_tasks.add_task(handler, download_id=download_id, db=db, broadcaster=broadcaster)
        result = {"download_id": download_id, "retried": True, "scheduled": True}
    else:
        result = await handler(download_id=download_id, db=db, broadcaster=broadcaster)
    return DownloadControlResponse(download_id=download_id, action=action, accepted=True, message=str(result))


@router.post("/downloads/{download_id}/pause", response_model=DownloadControlResponse, tags=["downloads"])
async def pause_download(download_id: str, db: Session = Depends(get_db)) -> DownloadControlResponse:
    """Pause an in-progress download."""
    return await _dispatch_control_action("pause", download_id, db)


@router.post("/downloads/{download_id}/resume", response_model=DownloadControlResponse, tags=["downloads"])
async def resume_download(download_id: str, db: Session = Depends(get_db)) -> DownloadControlResponse:
    """Resume a paused download."""
    return await _dispatch_control_action("resume", download_id, db)


@router.post("/downloads/{download_id}/cancel", response_model=DownloadControlResponse, tags=["downloads"])
async def cancel_download(download_id: str, db: Session = Depends(get_db)) -> DownloadControlResponse:
    """Cancel a queued or in-progress download."""
    return await _dispatch_control_action("cancel", download_id, db)


@router.post("/downloads/{download_id}/retry", response_model=DownloadControlResponse, tags=["downloads"])
async def retry_download(download_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)) -> DownloadControlResponse:
    """Retry a failed download."""
    return await _dispatch_control_action("retry", download_id, db, background_tasks)


def _bulk_status_action(project_id: str, from_statuses: list[str], to_status: str, db: Session) -> int:
    downloads = (
        _downloads_query_for_project(project_id, db).filter(Download.status.in_(from_statuses)).all()
    )
    for d in downloads:
        d.status = to_status
    db.commit()
    return len(downloads)


@router.post("/downloads/pause-all", tags=["downloads"])
def pause_all_downloads(payload: dict, db: Session = Depends(get_db)) -> dict:
    """Pause every in-progress/queued download for a project."""
    project_id = payload.get("project_id")
    if not project_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="project_id is required")
    _get_project_or_404(project_id, db)
    affected = _bulk_status_action(project_id, ["in_progress", "queued"], "paused", db)
    try:
        from app.services.job_runner import _PAUSED_DOWNLOAD_IDS

        for d in _downloads_query_for_project(project_id, db).filter(Download.status == "paused").all():
            _PAUSED_DOWNLOAD_IDS.add(d.id)
    except ImportError:
        pass
    return {"affected": affected}


@router.post("/downloads/resume-all", tags=["downloads"])
def resume_all_downloads(payload: dict, db: Session = Depends(get_db)) -> dict:
    """Resume every paused download for a project."""
    project_id = payload.get("project_id")
    if not project_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="project_id is required")
    _get_project_or_404(project_id, db)
    affected = _bulk_status_action(project_id, ["paused"], "queued", db)
    try:
        from app.services.job_runner import _PAUSED_DOWNLOAD_IDS

        for d in _downloads_query_for_project(project_id, db).filter(Download.status == "queued").all():
            _PAUSED_DOWNLOAD_IDS.discard(d.id)
    except ImportError:
        pass
    return {"affected": affected}


@router.post("/downloads/stop-all", tags=["downloads"])
def stop_all_downloads(payload: dict, db: Session = Depends(get_db)) -> dict:
    """Stop (cancel) every active download for a project."""
    project_id = payload.get("project_id")
    if not project_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="project_id is required")
    _get_project_or_404(project_id, db)
    affected = _bulk_status_action(project_id, ["in_progress", "queued", "paused"], "cancelled", db)
    try:
        from app.services.job_runner import _CANCELLED_DOWNLOAD_IDS

        for d in _downloads_query_for_project(project_id, db).filter(Download.status == "cancelled").all():
            _CANCELLED_DOWNLOAD_IDS.add(d.id)
    except ImportError:
        pass
    return {"affected": affected}


@router.websocket("/ws/downloads/{project_id}")
async def download_progress_ws(websocket: WebSocket, project_id: str) -> None:
    """WebSocket endpoint streaming real-time download progress events for a project.

    Clients connect here to receive events broadcast by
    ``DownloadProgressBroadcaster.broadcast`` (called by the download manager
    service as real downloads progress). No synthetic/simulated events are
    sent by this endpoint itself.
    """
    await broadcaster.connect(project_id, websocket)
    try:
        while True:
            # Keep the connection open; clients may send pings/control messages.
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await broadcaster.disconnect(project_id, websocket)
