"""Pydantic schemas for Reference resources."""

from __future__ import annotations

import datetime

from pydantic import BaseModel, ConfigDict, Field


class ReferenceBase(BaseModel):
    title: str | None = None
    original_reference: str | None = None
    normalized_reference: str | None = None
    authors: str | None = None
    year: int | None = None
    journal: str | None = None
    doi: str | None = None
    isbn: str | None = None
    issn: str | None = None
    url: str | None = None


class ReferenceCreate(ReferenceBase):
    """Payload to create a single reference (e.g. manual add)."""


class ReferenceUpdate(BaseModel):
    """Payload to partially update a reference (manual correction)."""

    title: str | None = None
    original_reference: str | None = None
    normalized_reference: str | None = None
    authors: str | None = None
    year: int | None = None
    journal: str | None = None
    doi: str | None = None
    isbn: str | None = None
    issn: str | None = None
    url: str | None = None
    matching_confidence: float | None = Field(default=None, ge=0, le=100)
    status: str | None = None


class ReferenceRead(ReferenceBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    matching_confidence: float | None = None
    status: str
    created_at: datetime.datetime
    updated_at: datetime.datetime


class BulkDeleteRequest(BaseModel):
    reference_ids: list[str] = Field(..., min_length=1)


class BulkStatusUpdateRequest(BaseModel):
    reference_ids: list[str] = Field(..., min_length=1)
    status: str = Field(..., min_length=1)


class ImportReferencesResponse(BaseModel):
    """Response returned after importing references from an uploaded file."""

    imported_count: int
    references: list[ReferenceRead]
