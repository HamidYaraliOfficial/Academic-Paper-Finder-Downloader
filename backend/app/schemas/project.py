"""Pydantic schemas for Project resources."""

from __future__ import annotations

import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProjectBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    output_directory: str = Field(..., min_length=1)


class ProjectCreate(ProjectBase):
    """Payload to create a new project."""


class ProjectUpdate(BaseModel):
    """Payload to partially update an existing project."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    output_directory: str | None = None


class ProjectRead(ProjectBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime.datetime
    updated_at: datetime.datetime


class ProjectWithStats(ProjectRead):
    """Project read model enriched with aggregate reference statistics."""

    reference_count: int = 0
    downloaded_count: int = 0
    failed_count: int = 0
    pending_count: int = 0
