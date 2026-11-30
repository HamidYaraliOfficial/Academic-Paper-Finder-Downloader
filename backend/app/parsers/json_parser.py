"""JSON reference-database import using the stdlib ``json`` module.

Accepts either:
  - A top-level list of reference objects, or
  - A top-level dict containing a list under a common key
    (``references``, ``items``, ``results``, ``data``), or
  - A single reference object (wrapped into a one-item list).

Field names are matched flexibly (case-insensitive, a handful of common
aliases) to accommodate exports from different tools/APIs.
"""

from __future__ import annotations

import json
import logging

logger = logging.getLogger("app.parsers.json")

_FIELD_ALIASES: dict[str, list[str]] = {
    "title": ["title", "article_title", "name"],
    "authors": ["authors", "author", "creators", "author_names"],
    "year": ["year", "publication_year", "pub_year", "date"],
    "journal": ["journal", "journal_name", "venue", "container-title", "publication"],
    "doi": ["doi", "DOI"],
}


def _lookup(obj: dict, field: str):
    aliases = _FIELD_ALIASES.get(field, [field])
    lower_map = {str(k).lower(): v for k, v in obj.items()}
    for alias in aliases:
        if alias.lower() in lower_map:
            return lower_map[alias.lower()]
    return None


def _normalize_authors(raw) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        out = []
        for item in raw:
            if isinstance(item, str):
                out.append(item.strip())
            elif isinstance(item, dict):
                name = item.get("name") or " ".join(
                    filter(None, [item.get("given"), item.get("family")])
                )
                if name:
                    out.append(str(name).strip())
        return [a for a in out if a]
    if isinstance(raw, str):
        for sep in (";", " and ", ","):
            if sep in raw:
                return [a.strip() for a in raw.split(sep) if a.strip()]
        return [raw.strip()] if raw.strip() else []
    return []


def _normalize_entry(obj: dict) -> dict:
    title = _lookup(obj, "title") or ""
    year = _lookup(obj, "year")
    if year is not None:
        year = str(year).strip()
    journal = _lookup(obj, "journal")
    doi = _lookup(obj, "doi")

    return {
        "title": str(title).strip(),
        "authors": _normalize_authors(_lookup(obj, "authors")),
        "year": year or None,
        "journal": str(journal).strip() if journal else None,
        "doi": str(doi).strip() if doi else None,
        "raw_entry": obj,
    }


def parse_json_file(path: str) -> list[dict]:
    """Parse a JSON reference database into a list of normalized reference dicts.

    Args:
        path: Filesystem path to the .json file.

    Returns:
        A list of normalized dicts (same shape as the other parsers).
        Returns an empty list on failure.
    """
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            data = json.load(fh)
    except Exception as exc:
        logger.error("Failed to read/parse JSON file %s: %s", path, exc)
        return []

    if isinstance(data, dict):
        records = None
        for key in ("references", "items", "results", "data"):
            if isinstance(data.get(key), list):
                records = data[key]
                break
        if records is None:
            # Treat the dict itself as a single reference object.
            records = [data]
    elif isinstance(data, list):
        records = data
    else:
        logger.error("Unrecognized JSON structure in %s", path)
        return []

    results: list[dict] = []
    for item in records:
        if isinstance(item, dict):
            try:
                results.append(_normalize_entry(item))
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning("Skipping malformed JSON record in %s: %s", path, exc)
    return results
