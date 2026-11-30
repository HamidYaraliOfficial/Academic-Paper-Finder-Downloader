"""Pydantic schemas for application Settings."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SettingItem(BaseModel):
    key: str
    value: str | None = None


class SettingsUpdateRequest(BaseModel):
    """Partial update of application settings, supplied as key/value pairs."""

    settings: dict[str, str] = Field(default_factory=dict)


class SettingsResponse(BaseModel):
    """Full set of effective application settings."""

    settings: dict[str, str] = Field(default_factory=dict)
