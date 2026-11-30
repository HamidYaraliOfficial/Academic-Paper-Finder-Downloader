"""Duplicate reference detection (PART 11.1 of the spec).

Matching priority:
  1. Exact DOI match (normalized).
  2. Normalized title + author overlap.
  3. File checksum match (if checksums are supplied for existing references).
"""

from __future__ import annotations

from typing import Optional

from app.services.matching_engine import normalize_title, author_overlap_ratio

_TITLE_MATCH_THRESHOLD = 92  # token_sort_ratio threshold to call two titles "the same"
_AUTHOR_OVERLAP_THRESHOLD = 0.5

try:
    from rapidfuzz import fuzz
except ImportError:  # pragma: no cover
    fuzz = None


def _normalize_doi(doi: str) -> str:
    if not doi:
        return ""
    text = doi.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if text.startswith(prefix):
            text = text[len(prefix):]
    return text.strip()


def _title_similarity(a: str, b: str) -> float:
    norm_a, norm_b = normalize_title(a), normalize_title(b)
    if not norm_a or not norm_b:
        return 0.0
    if fuzz is not None:
        return float(fuzz.token_sort_ratio(norm_a, norm_b))
    return 100.0 if norm_a == norm_b else 0.0


def find_duplicate(reference: dict, existing_references: list, checksums: Optional[list] = None) -> Optional[dict]:
    """Find an existing reference that duplicates ``reference``, if any.

    Args:
        reference: The reference to check (dict with optional keys:
            title, authors, doi, checksum/sha256).
        existing_references: Previously-processed reference dicts to
            compare against (same project or across projects, caller's
            choice).
        checksums: Optional list of known file checksums (sha256 hex
            strings) already present in the local library, used as a
            last-resort match when the incoming reference also carries a
            ``checksum``/``sha256`` field (e.g. a file the user is
            re-importing).

    Returns:
        The matching entry from ``existing_references``, or ``None`` if
        no duplicate was found.
    """
    if not reference or not existing_references:
        return None

    ref_doi = _normalize_doi(reference.get("doi", ""))
    ref_title = reference.get("title") or ""
    ref_authors = reference.get("authors") or []

    # 1. Exact DOI match.
    if ref_doi:
        for existing in existing_references:
            if _normalize_doi(existing.get("doi", "")) == ref_doi:
                return existing

    # 2. Normalized title + author overlap.
    if ref_title:
        for existing in existing_references:
            existing_title = existing.get("title") or ""
            if not existing_title:
                continue
            similarity = _title_similarity(ref_title, existing_title)
            if similarity < _TITLE_MATCH_THRESHOLD:
                continue
            existing_authors = existing.get("authors") or []
            if not ref_authors or not existing_authors:
                # Titles alone matching very strongly is still a reasonable
                # signal when author data is missing on either side.
                if similarity >= 97:
                    return existing
                continue
            overlap = author_overlap_ratio(ref_authors, existing_authors)
            if overlap >= _AUTHOR_OVERLAP_THRESHOLD:
                return existing

    # 3. File checksum match (e.g. re-importing a file already in the library).
    ref_checksum = reference.get("checksum") or reference.get("sha256")
    if ref_checksum and checksums:
        checksum_set = set(checksums)
        if ref_checksum in checksum_set:
            for existing in existing_references:
                existing_checksum = existing.get("checksum") or existing.get("sha256")
                if existing_checksum == ref_checksum:
                    return existing

    return None
