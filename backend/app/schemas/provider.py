"""Pydantic schemas for Provider resources."""

from __future__ import annotations

import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProviderBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    enabled: bool = True
    configuration: str | None = None  # JSON-encoded string


class ProviderCreate(ProviderBase):
    """Payload to register a new (e.g. custom) provider."""


class ProviderUpdate(BaseModel):
    enabled: bool | None = None
    configuration: str | None = None


class ProviderRead(ProviderBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    last_checked: datetime.datetime | None = None
    status: str
    created_at: datetime.datetime
    updated_at: datetime.datetime


class ProviderTestResult(BaseModel):
    """Result of a connectivity test against a provider."""

    provider_id: str
    name: str
    reachable: bool
    status: str
    latency_ms: float | None = None
    message: str | None = None
