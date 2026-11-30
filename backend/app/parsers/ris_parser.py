"""RIS (.ris) reference file parsing using the ``rispy`` package."""

from __future__ import annotations

import logging

logger = logging.getLogger("app.parsers.ris")


def _normalize_entry(entry: dict) -> dict:
    """Normalize a rispy-parsed entry dict to our common shape.

    rispy's default tag mapping uses keys such as: title (TI/T1), authors
    (AU, a list), year (PY or Y1), journal_name (JO/JF/T2), doi (DO),
    primary_title / secondary_title variants depending on the RIS TY type.
    """
    authors = entry.get("authors") or entry.get("A1") or []
    if isinstance(authors, str):
        authors = [authors]

    title = entry.get("title") or entry.get("primary_title") or entry.get("TI") or ""

    year = entry.get("year") or entry.get("publication_year") or entry.get("PY") or ""
    if isinstance(year, str):
        # Some RIS exports store "2023/05/01" in PY; keep just the year part.
        year = year.split("/")[0].strip()

    journal = (
        entry.get("journal_name")
        or entry.get("secondary_title")
        or entry.get("alternate_title1")
        or entry.get("JF")
        or ""
    )

    return {
        "title": (title or "").strip(),
        "authors": [a.strip() for a in authors if a and a.strip()],
        "year": year or None,
        "journal": (journal or "").strip() or None,
        "doi": (entry.get("doi") or entry.get("DO") or "").strip() or None,
        "raw_entry": dict(entry),
    }


def parse_ris_file(path: str) -> list[dict]:
    """Parse an RIS file into a list of normalized reference dicts.

    Args:
        path: Filesystem path to the .ris file.

    Returns:
        A list of normalized reference dicts (same shape as
        ``bib_parser.parse_bib_file``). Returns an empty list on failure.
    """
    try:
        import rispy
    except ImportError:
        logger.error("rispy is not installed; cannot parse %s", path)
        return []

    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            entries = rispy.load(fh)
    except Exception as exc:
        logger.error("Failed to parse RIS file %s: %s", path, exc)
        return []

    normalized = []
    for entry in entries:
        try:
            normalized.append(_normalize_entry(entry))
        except Exception as exc:  # pragma: no cover - defensive, skip malformed record
            logger.warning("Skipping malformed RIS entry in %s: %s", path, exc)
    return normalized
