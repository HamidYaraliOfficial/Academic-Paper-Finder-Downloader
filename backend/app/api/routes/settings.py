"""Application settings routes: read/update persisted key-value settings.

Settings are stored in the ``Setting`` table so changes persist across
restarts and are user-editable at runtime, layered on top of the
environment-derived defaults in ``app.core.config.settings``.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import settings as app_settings
from app.database.models import Setting
from app.database.session import get_db
from app.schemas.settings import SettingsResponse, SettingsUpdateRequest

router = APIRouter()

# Keys that are user-configurable at runtime via this API (PART 15).
CONFIGURABLE_KEYS = [
    "DEFAULT_LANGUAGE",
    "THEME",
    "DOWNLOAD_LOCATION",
    "FILENAME_TEMPLATE",
    "FOLDER_ORGANIZATION_MODE",
    "MAX_CONCURRENT_DOWNLOADS",
    "REQUEST_TIMEOUT",
    "RETRY_COUNT",
    "MAX_FILE_SIZE_MB",
    "PREFERRED_VERSION",
    "CACHE_DURATION_HOURS",
    "LOG_LEVEL",
    "DEFAULT_CITATION_STYLE",
    "AUTOMATIC_RESUME",
    "MANUAL_REVIEW_THRESHOLD",
    "UNPAYWALL_EMAIL",
]


def _effective_settings(db: Session) -> dict[str, str]:
    """Merge defaults from ``Settings`` with any overrides stored in the database."""
    merged: dict[str, str] = {}
    for key in CONFIGURABLE_KEYS:
        default_value = getattr(app_settings, key, "")
        merged[key] = "" if default_value is None else str(default_value)

    overrides = db.query(Setting).filter(Setting.key.in_(CONFIGURABLE_KEYS)).all()
    for row in overrides:
        merged[row.key] = row.value or ""

    return merged


@router.get("", response_model=SettingsResponse)
def get_settings(db: Session = Depends(get_db)) -> SettingsResponse:
    """Return the effective application settings (defaults + DB overrides)."""
    return SettingsResponse(settings=_effective_settings(db))


@router.put("", response_model=SettingsResponse)
def update_settings(payload: SettingsUpdateRequest, db: Session = Depends(get_db)) -> SettingsResponse:
    """Persist one or more setting overrides to the database."""
    for key, value in payload.settings.items():
        if key not in CONFIGURABLE_KEYS:
            continue  # silently ignore unknown/non-configurable keys
        row = db.get(Setting, key)
        if row is None:
            row = Setting(key=key, value=value)
            db.add(row)
        else:
            row.value = value

    db.commit()
    return SettingsResponse(settings=_effective_settings(db))
