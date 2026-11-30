"""Multi-stage reference <-> candidate matching engine (PART 4 of the spec).

Stage 1 (DOI matching), Stage 2 (exact normalized-title matching), and
Stage 3 (fuzzy matching: title similarity, author overlap, year, journal)
are all folded into a single ``compute_match_confidence`` scoring
function (Stage 4: confidence score), since in practice a single
weighted scoring pass that *starts* from the DOI signal and degrades
gracefully through the other signals is both simpler to reason about and
avoids artificial hard cutoffs between "stages" that the spec's worked
example doesn't actually require structurally.
"""

from __future__ import annotations

import re
import unicodedata

try:
    from rapidfuzz import fuzz
except ImportError:  # pragma: no cover
    fuzz = None

# Weights sum to 100 when DOI is not available (DOI, when both present and
# matching, dominates the score directly instead of being weighted in).
_WEIGHT_TITLE = 55
_WEIGHT_AUTHORS = 20
_WEIGHT_YEAR = 15
_WEIGHT_JOURNAL = 10

_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)
_WHITESPACE_RE = re.compile(r"\s+")


def normalize_title(title: str) -> str:
    """Normalize a title for robust comparison.

    - Unicode-normalizes (NFKD) and drops combining marks/accents.
    - Lowercases.
    - Strips punctuation (hyphens, colons, etc.) -- title formatting
      differences across citation styles are extremely common.
    - Collapses whitespace.

    Args:
        title: A raw article title.

    Returns:
        The normalized title string. Empty string for falsy input.
    """
    if not title:
        return ""

    text = unicodedata.normalize("NFKD", title)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower()
    text = _PUNCT_RE.sub(" ", text)
    text = _WHITESPACE_RE.sub(" ", text).strip()
    return text


def _normalize_doi(doi: str) -> str:
    if not doi:
        return ""
    text = doi.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if text.startswith(prefix):
            text = text[len(prefix):]
    return text.strip()


def _title_similarity(title_a: str, title_b: str) -> float:
    """Return a 0-100 title similarity score using token_sort_ratio
    (robust to word-order/formatting differences), falling back to a
    naive overlap ratio if rapidfuzz isn't installed."""
    norm_a, norm_b = normalize_title(title_a), normalize_title(title_b)
    if not norm_a or not norm_b:
        return 0.0

    if fuzz is not None:
        return float(fuzz.token_sort_ratio(norm_a, norm_b))

    # Minimal fallback: Jaccard similarity over word sets.
    set_a, set_b = set(norm_a.split()), set(norm_b.split())
    if not set_a or not set_b:
        return 0.0
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return 100.0 * intersection / union if union else 0.0


def _author_surname(name: str) -> str:
    """Extract a comparable surname token from an author name string,
    handling both "Family, Given" and "Given Family" conventions."""
    name = name.strip()
    if "," in name:
        return normalize_title(name.split(",")[0])
    parts = name.split()
    return normalize_title(parts[-1]) if parts else ""


def _author_overlap_ratio(authors_a: list, authors_b: list) -> float:
    """Return the fraction (0-1) of surnames shared between two author lists,
    relative to the smaller list (so a partial author list in a citation
    doesn't get unfairly penalized against a fuller candidate list)."""
    if not authors_a or not authors_b:
        return 0.0

    surnames_a = {_author_surname(a) for a in authors_a if a}
    surnames_b = {_author_surname(a) for a in authors_b if a}
    surnames_a.discard("")
    surnames_b.discard("")
    if not surnames_a or not surnames_b:
        return 0.0

    shared = len(surnames_a & surnames_b)
    smaller = min(len(surnames_a), len(surnames_b))
    return shared / smaller if smaller else 0.0


def author_overlap_ratio(authors_a: list, authors_b: list) -> float:
    """Public wrapper around the author-surname-overlap heuristic (0-1)."""
    return _author_overlap_ratio(authors_a, authors_b)


def _year_score(year_a, year_b) -> float:
    """Return 100 for an exact year match, a partial score for off-by-one
    (common when preprint vs. published-version years differ), else 0."""
    try:
        ya, yb = int(year_a), int(year_b)
    except (TypeError, ValueError):
        return 0.0
    if ya == yb:
        return 100.0
    if abs(ya - yb) == 1:
        return 50.0
    return 0.0


def _journal_score(journal_a, journal_b) -> float:
    if not journal_a or not journal_b:
        return 0.0
    if fuzz is not None:
        return float(fuzz.token_sort_ratio(normalize_title(journal_a), normalize_title(journal_b)))
    return 100.0 if normalize_title(journal_a) == normalize_title(journal_b) else 0.0


def compute_match_confidence(reference: dict, candidate: dict) -> int:
    """Compute a 0-100 confidence score that ``candidate`` is the same
    publication as ``reference``.

    Weighting policy (highest signal first):
      - DOI: if both reference and candidate have a DOI and they match
        (after normalization), confidence is pinned near 100 regardless
        of other fields (DOI is the strongest signal per PART 4, Stage 1).
        If both have a DOI and they DO NOT match, confidence is capped
        low (treated as very likely a different publication) even if
        other fields look superficially similar.
      - Otherwise: a weighted blend of normalized-title similarity
        (highest weight), author surname overlap, publication-year
        match, and journal-name similarity (Stage 2/3).

    Args:
        reference: The reference being searched for. Expected optional
            keys: title, authors (list[str]), year, journal, doi.
        candidate: A candidate result (e.g. from a provider adapter).
            Same optional key shape.

    Returns:
        An integer confidence score in [0, 100].
    """
    doi_a = _normalize_doi(reference.get("doi", ""))
    doi_b = _normalize_doi(candidate.get("doi", ""))

    if doi_a and doi_b:
        if doi_a == doi_b:
            return 98
        # Both present but different: treat as a mismatch, but still allow
        # a very small residual score in case of a known DOI-versioning
        # quirk (e.g. preprint DOI vs. published DOI) reflected in title
        # similarity, rather than hard-zeroing.
        title_sim = _title_similarity(reference.get("title", ""), candidate.get("title", ""))
        return int(min(20, title_sim * 0.2))

    title_sim = _title_similarity(reference.get("title", ""), candidate.get("title", ""))
    author_overlap = _author_overlap_ratio(reference.get("authors") or [], candidate.get("authors") or [])
    year_sim = _year_score(reference.get("year"), candidate.get("year"))
    journal_sim = _journal_score(reference.get("journal"), candidate.get("journal"))

    score = (
        title_sim * (_WEIGHT_TITLE / 100.0)
        + (author_overlap * 100.0) * (_WEIGHT_AUTHORS / 100.0)
        + year_sim * (_WEIGHT_YEAR / 100.0)
        + journal_sim * (_WEIGHT_JOURNAL / 100.0)
    )

    # A single present DOI (only one side has it) is a mild positive signal
    # if titles already look like a strong match, since the other source
    # likely just doesn't expose a DOI field -- but it must not inflate a
    # otherwise-weak title match.
    if (doi_a or doi_b) and title_sim >= 90:
        score = max(score, 90)

    return int(max(0, min(100, round(score))))
