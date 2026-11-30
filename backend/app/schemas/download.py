"""Pydantic schemas for Download resources."""

from __future__ import annotations

import datetime

from pydantic import BaseModel, ConfigDict, Field


class DownloadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    reference_id: str
    file_path: str | None = None
    source_url: str | None = None
    file_size: int | None = None
    checksum: str | None = None
    status: str
    started_at: datetime.datetime | None = None
    completed_at: datetime.datetime | None = None
    error_message: str | None = None
    created_at: datetime.datetime
    updated_at: datetime.datetime


class TriggerDownloadRequest(BaseModel):
    """Request to (re)start downloads for one or more references in a project."""

    reference_ids: list[str] | None = Field(
        default=None,
        description="Specific reference IDs to download. Omit to download all eligible references.",
    )


class DownloadQueueItem(BaseModel):
    """A single item's live status within the download queue."""

    reference_id: str
    download_id: str | None = None
    status: str
    progress_percent: float | None = None
    current_provider: str | None = None
    retry_count: int = 0
    error_message: str | None = None


class DownloadQueueStatus(BaseModel):
    """Overall state of the download queue for a project."""

    project_id: str
    total: int
    queued: int
    in_progress: int
    completed: int
    failed: int
    paused: bool
    items: list[DownloadQueueItem]
