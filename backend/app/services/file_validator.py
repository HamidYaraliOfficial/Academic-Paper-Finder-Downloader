"""PDF file validation (PART 5.3 of the spec).

Checks performed, in order (cheapest/most-conclusive first):
  1. File exists and is non-empty.
  2. File signature begins with the PDF magic bytes (``%PDF``).
  3. The file actually opens with PyMuPDF and has at least one page.

Only a file that passes all three checks should ever be reported to the
user as "successfully downloaded".
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger("app.services.file_validator")

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None

PDF_MAGIC_BYTES = b"%PDF"


def validate_pdf(path: str) -> dict:
    """Validate that ``path`` is a real, openable PDF file.

    Args:
        path: Filesystem path to the candidate PDF file.

    Returns:
        A dict: ``{"valid": bool, "reason": str | None, "page_count": int | None}``.
        ``reason`` is ``None`` when ``valid`` is True; otherwise a short
        machine-readable explanation (e.g. "file_not_found", "empty_file",
        "invalid_signature", "unreadable", "no_pages").
    """
    if not path or not os.path.exists(path):
        return {"valid": False, "reason": "file_not_found", "page_count": None}

    try:
        size = os.path.getsize(path)
    except OSError as exc:
        logger.warning("Could not stat file %s: %s", path, exc)
        return {"valid": False, "reason": "stat_failed", "page_count": None}

    if size == 0:
        return {"valid": False, "reason": "empty_file", "page_count": None}

    try:
        with open(path, "rb") as fh:
            header = fh.read(1024)
    except OSError as exc:
        logger.warning("Could not read file %s: %s", path, exc)
        return {"valid": False, "reason": "read_failed", "page_count": None}

    if PDF_MAGIC_BYTES not in header[:16]:
        # Common failure mode: an HTML access-denied/paywall page saved
        # with a .pdf extension.
        if b"<html" in header.lower() or b"<!doctype html" in header.lower():
            return {"valid": False, "reason": "html_not_pdf", "page_count": None}
        return {"valid": False, "reason": "invalid_signature", "page_count": None}

    if fitz is None:
        logger.warning("PyMuPDF not installed; cannot confirm %s is openable.", path)
        return {"valid": False, "reason": "validator_unavailable", "page_count": None}

    try:
        with fitz.open(path) as doc:
            page_count = doc.page_count
    except Exception as exc:
        logger.info("PDF %s failed to open with PyMuPDF: %s", path, exc)
        return {"valid": False, "reason": "unreadable_or_corrupted", "page_count": None}

    if page_count <= 0:
        return {"valid": False, "reason": "no_pages", "page_count": 0}

    return {"valid": True, "reason": None, "page_count": page_count}
