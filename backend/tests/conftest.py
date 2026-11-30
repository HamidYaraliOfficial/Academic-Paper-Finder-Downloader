"""
Pytest fixtures shared across the Academic Paper Finder & Downloader backend test suite.

Author / Creator: Hamid Yarali (حمید یارعلی)

These fixtures assume the backend application package `app` is importable (i.e. tests are run
from the `backend/` directory, or `backend` is on `sys.path` / configured as `pythonpath` in
pyproject.toml's [tool.pytest.ini_options]). Some imports are wrapped so that this file can be
collected even before every service module has landed, which is expected during the parallel
build of this project.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest


@pytest.fixture()
def temp_db_path(tmp_path: Path) -> str:
    """Provide a throwaway SQLite database file path for a single test."""
    db_file = tmp_path / "test_app.db"
    return str(db_file)


@pytest.fixture()
def temp_download_dir(tmp_path: Path) -> Path:
    """Provide a throwaway directory to use as a download/output directory in tests."""
    download_dir = tmp_path / "downloads"
    download_dir.mkdir(parents=True, exist_ok=True)
    return download_dir


@pytest.fixture()
def api_client():
    """
    FastAPI TestClient bound to app.main.app, for future integration tests.

    Skips gracefully if the backend application is not yet importable (e.g. while other
    parts of the project are still being built in parallel).
    """
    try:
        from fastapi.testclient import TestClient
        from app.main import app  # type: ignore
    except Exception as exc:  # pragma: no cover - expected until app.main lands
        pytest.skip(f"app.main.app not importable yet: {exc}")
        return None
    with TestClient(app) as client:
        yield client


@pytest.fixture()
def sample_apa_reference() -> str:
    return (
        "Watkins, C. J. C. H., & Dayan, P. (1992). Q-learning. "
        "Machine Learning, 8(3-4), 279-292. https://doi.org/10.1007/BF00992698"
    )


@pytest.fixture()
def sample_ieee_reference() -> str:
    return (
        'K. He, X. Zhang, S. Ren and J. Sun, "Deep Residual Learning for Image Recognition," '
        "2016 IEEE Conference on Computer Vision and Pattern Recognition (CVPR), "
        "Las Vegas, NV, USA, 2016, pp. 770-778, doi: 10.1109/CVPR.2016.90."
    )
