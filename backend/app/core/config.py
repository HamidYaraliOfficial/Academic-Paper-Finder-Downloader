"""Application configuration.

Settings are loaded from environment variables and/or a ``.env`` file at the
project root, with sensible defaults so the application runs with zero
configuration. See PART 15 of the master prompt for the full list of
configurable options.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root is three levels up from this file:
# backend/app/core/config.py -> backend/app/core -> backend/app -> backend -> <root>
BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent

DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DATABASE_PATH = DATA_DIR / "database" / "app.db"


class Settings(BaseSettings):
    """Centralized application settings.

    All fields have sensible defaults; nothing here is required for the
    application to start.
    """

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- General / UI ---
    DEFAULT_LANGUAGE: Literal["fa", "en"] = Field(default="fa")
    THEME: Literal["light", "dark"] = Field(default="light")

    # --- Downloads ---
    DOWNLOAD_LOCATION: str = Field(default=str(DATA_DIR / "downloads"))
    FILENAME_TEMPLATE: str = Field(default="{first_author}_{year}_{title}")
    FOLDER_ORGANIZATION_MODE: Literal[
        "flat", "year", "topic", "journal", "author", "session"
    ] = Field(default="year")
    MAX_CONCURRENT_DOWNLOADS: int = Field(default=3, ge=1, le=20)
    REQUEST_TIMEOUT: int = Field(default=30, description="Seconds")
    RETRY_COUNT: int = Field(default=3, ge=0, le=10)
    MAX_FILE_SIZE_MB: int = Field(default=100, ge=1)
    PREFERRED_VERSION: Literal[
        "published", "accepted_manuscript", "preprint", "best_available", "ask"
    ] = Field(default="best_available")

    # --- Server ---
    PORT: int = Field(default=8765)
    HOST: str = Field(default="127.0.0.1")

    # --- Provider credentials (all optional) ---
    UNPAYWALL_EMAIL: str = Field(default="")
    CORE_API_KEY: str = Field(default="")

    # --- Logging ---
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO"
    )

    # --- Database ---
    DATABASE_URL: str = Field(default=f"sqlite:///{DEFAULT_DATABASE_PATH}")

    # --- Matching / review ---
    MANUAL_REVIEW_THRESHOLD: int = Field(
        default=70, ge=0, le=100,
        description="Confidence score below which a match requires manual review.",
    )
    CACHE_DURATION_HOURS: int = Field(default=24, ge=0)

    # --- Misc ---
    DEFAULT_CITATION_STYLE: str = Field(default="APA7")
    AUTOMATIC_RESUME: bool = Field(default=True)

    @property
    def project_root(self) -> Path:
        """Absolute path to the project root directory."""
        return PROJECT_ROOT

    @property
    def data_dir(self) -> Path:
        """Absolute path to the ``data`` directory."""
        return DATA_DIR

    @property
    def database_dir(self) -> Path:
        return DATA_DIR / "database"

    @property
    def projects_dir(self) -> Path:
        return DATA_DIR / "projects"

    @property
    def downloads_dir(self) -> Path:
        return DATA_DIR / "downloads"

    @property
    def reports_dir(self) -> Path:
        return DATA_DIR / "reports"

    @property
    def logs_dir(self) -> Path:
        return DATA_DIR / "logs"

    @property
    def cache_dir(self) -> Path:
        return DATA_DIR / "cache"

    def required_data_directories(self) -> list[Path]:
        """All data directories that must exist at startup."""
        return [
            self.database_dir,
            self.projects_dir,
            self.downloads_dir,
            self.reports_dir,
            self.logs_dir,
            self.cache_dir,
        ]


@lru_cache
def get_settings() -> Settings:
    """Return a cached singleton ``Settings`` instance."""
    return Settings()


settings = get_settings()
