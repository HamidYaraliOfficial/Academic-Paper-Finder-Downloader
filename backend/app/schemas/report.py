"""Pydantic schemas for report generation and export."""

from __future__ import annotations

from pydantic import BaseModel, Field


class DailyActivityPoint(BaseModel):
    date: str
    count: int


class ReportSummary(BaseModel):
    """High-level statistics for a project's retrieval report (PART 7.5)."""

    total_references: int = 0
    successfully_downloaded: int = 0
    already_existed: int = 0
    paywalled: int = 0
    not_found: int = 0
    requires_review: int = 0
    download_failed: int = 0
    metadata_only: int = 0
    duplicates: int = 0
    overall_retrieval_percentage: float = 0.0
    sources_queried: int = 0
    total_processing_time_seconds: float | None = None
    total_downloaded_size_bytes: int = 0

    # Dashboard chart breakdowns. Always computed live from the database;
    # an empty dict/list means there is genuinely no data yet (never
    # fabricated), which the frontend renders as an explicit "no data" state.
    by_year: dict[str, int] = Field(default_factory=dict)
    by_repository: dict[str, int] = Field(default_factory=dict)
    by_failure_reason: dict[str, int] = Field(default_factory=dict)
    by_topic: dict[str, int] = Field(default_factory=dict)
    daily_activity: list[DailyActivityPoint] = Field(default_factory=list)

    @property
    def total_downloaded_bytes(self) -> int:
        """Alias for ``total_downloaded_size_bytes`` (frontend's field name)."""
        return self.total_downloaded_size_bytes

    def model_dump(self, *args, **kwargs):  # type: ignore[override]
        data = super().model_dump(*args, **kwargs)
        data["total_downloaded_bytes"] = self.total_downloaded_size_bytes
        return data


class GenerateReportRequest(BaseModel):
    """Options for generating a project report."""

    formats: list[str] = Field(
        default_factory=lambda: ["xlsx", "csv", "pdf", "html", "json"],
        description="Export formats to generate, e.g. xlsx, csv, pdf, html, json, txt.",
    )


class GenerateReportResponse(BaseModel):
    project_id: str
    summary: ReportSummary
    files: dict[str, str] = Field(
        default_factory=dict, description="Map of format -> relative file path."
    )
