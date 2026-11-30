"""CSV reference-database import using pandas.

Accepts a reasonably flexible set of column name variants (case
insensitive) so CSV exports from common reference managers (Zotero,
Mendeley, EndNote, Excel-based reading lists) can be imported without
requiring the user to rename columns first.
"""

from __future__ import annotations

import logging
import math

import pandas as pd

logger = logging.getLogger("app.parsers.csv")

# Maps our normalized field name -> list of acceptable source column names
# (lower-cased, whitespace/underscore-insensitive compare is done at lookup time).
_COLUMN_ALIASES: dict[str, list[str]] = {
    "title": ["title", "article title", "article_title", "name"],
    "authors": ["authors", "author", "author names", "creators"],
    "year": ["year", "publication year", "pub_year", "date", "published"],
    "journal": ["journal", "journal name", "publication", "venue", "container-title", "source title"],
    "doi": ["doi", "digital object identifier"],
}


def _clean_key(key: str) -> str:
    return str(key).strip().lower().replace("_", " ").replace("-", " ")


def _build_column_map(columns: list[str]) -> dict[str, str]:
    """Map normalized field name -> actual dataframe column name, if present."""
    cleaned_lookup = {_clean_key(col): col for col in columns}
    result: dict[str, str] = {}
    for field, aliases in _COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in cleaned_lookup:
                result[field] = cleaned_lookup[alias]
                break
    return result


def _split_authors(raw) -> list[str]:
    if raw is None or (isinstance(raw, float) and math.isnan(raw)):
        return []
    text = str(raw).strip()
    if not text:
        return []
    for sep in (";", " and ", ",", "|"):
        if sep in text:
            return [a.strip() for a in text.split(sep) if a.strip()]
    return [text]


def _clean_scalar(value):
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    text = str(value).strip()
    return text or None


def parse_csv_file(path: str) -> list[dict]:
    """Parse a CSV reference database into a list of normalized reference dicts.

    Args:
        path: Filesystem path to the .csv file.

    Returns:
        A list of normalized dicts with keys: title, authors (list[str]),
        year, journal, doi, raw_entry (the original row as a dict).
        Returns an empty list on failure.
    """
    try:
        df = pd.read_csv(path, dtype=str, keep_default_na=True, encoding_errors="replace")
    except Exception as exc:
        logger.error("Failed to read CSV file %s: %s", path, exc)
        return []

    column_map = _build_column_map(list(df.columns))
    results: list[dict] = []

    for _, row in df.iterrows():
        raw_entry = {k: (None if pd.isna(v) else v) for k, v in row.to_dict().items()}
        entry = {
            "title": _clean_scalar(row.get(column_map.get("title"))) or "",
            "authors": _split_authors(row.get(column_map.get("authors"))),
            "year": _clean_scalar(row.get(column_map.get("year"))),
            "journal": _clean_scalar(row.get(column_map.get("journal"))),
            "doi": _clean_scalar(row.get(column_map.get("doi"))),
            "raw_entry": raw_entry,
        }
        results.append(entry)

    return results
