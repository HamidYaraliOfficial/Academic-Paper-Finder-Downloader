"""BibTeX (.bib) parsing using the ``bibtexparser`` package.

Supports both the classic bibtexparser 1.x API
(``bibtexparser.bparser.BibTexParser`` + ``bibtexparser.load``) and the
newer 2.x API (``bibtexparser.parse_file`` / ``bibtexparser.parse_string``
returning a ``Library``), since both are in common use and we do not
control which major version ends up pinned in requirements.txt.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("app.parsers.bib")


def _normalize_entry(entry: dict[str, Any]) -> dict[str, Any]:
    """Normalize a raw bibtexparser (v1-style) entry dict to our common shape."""
    raw_authors = entry.get("author", "") or ""
    authors = [a.strip() for a in raw_authors.replace("\n", " ").split(" and ") if a.strip()]

    year = entry.get("year", "") or ""
    year = year.strip() if isinstance(year, str) else year

    title = (entry.get("title") or "").strip().strip("{}").strip()

    return {
        "title": title,
        "authors": authors,
        "year": year or None,
        "journal": (entry.get("journal") or entry.get("booktitle") or "").strip() or None,
        "doi": (entry.get("doi") or "").strip() or None,
        "raw_entry": dict(entry),
    }


def _normalize_v2_entry(entry: Any) -> dict[str, Any]:
    """Normalize a bibtexparser 2.x ``Entry`` object to our common shape."""
    fields = {f.key: f.value for f in getattr(entry, "fields", [])}
    raw_authors = fields.get("author", "") or ""
    authors = [a.strip() for a in raw_authors.replace("\n", " ").split(" and ") if a.strip()]
    year = (fields.get("year") or "").strip() or None
    title = (fields.get("title") or "").strip().strip("{}").strip()

    raw_entry = {"entry_type": getattr(entry, "entry_type", None), "key": getattr(entry, "key", None)}
    raw_entry.update(fields)

    return {
        "title": title,
        "authors": authors,
        "year": year,
        "journal": (fields.get("journal") or fields.get("booktitle") or "").strip() or None,
        "doi": (fields.get("doi") or "").strip() or None,
        "raw_entry": raw_entry,
    }


def parse_bib_file(path: str) -> list[dict]:
    """Parse a BibTeX file into a list of normalized reference dicts.

    Each dict has the keys: title, authors (list[str]), year, journal,
    doi, raw_entry (the original parsed entry as a dict, preserved for
    traceability / manual review).

    Args:
        path: Filesystem path to the .bib file.

    Returns:
        A list of normalized reference dicts. Returns an empty list on
        failure (e.g. malformed file, library unavailable) rather than
        raising, so a single bad import never crashes a batch job.
    """
    # --- Try classic bibtexparser 1.x API first (most common installs) ---
    try:
        import bibtexparser
        from bibtexparser.bparser import BibTexParser
        from bibtexparser.customization import convert_to_unicode

        parser = BibTexParser(common_strings=True)
        parser.customization = convert_to_unicode
        parser.ignore_nonstandard_types = False

        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            bib_database = bibtexparser.load(fh, parser=parser)

        return [_normalize_entry(entry) for entry in bib_database.entries]
    except ImportError:
        pass
    except Exception as exc:
        logger.warning("bibtexparser 1.x parsing failed for %s (%s); trying 2.x API.", path, exc)

    # --- Fall back to bibtexparser 2.x API ---
    try:
        import bibtexparser as bp2

        library = bp2.parse_file(path)
        return [_normalize_v2_entry(entry) for entry in library.entries]
    except ImportError:
        logger.error("bibtexparser is not installed; cannot parse %s", path)
        return []
    except Exception as exc:
        logger.error("Failed to parse BibTeX file %s: %s", path, exc)
        return []
