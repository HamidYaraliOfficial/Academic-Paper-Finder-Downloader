"""Splits a raw block of reference-list text into individual reference strings.

Used for PDF/DOCX/TXT inputs, where the parser only knows how to extract
a blob of text (or an isolated references section) -- this module applies
heuristics to recover individual citation boundaries within that blob.

Heuristic strategy, tried in order of specificity:

1. Numbered-list markers at the start of a line: ``1.``, ``[1]``, ``1)``,
   ``(1)`` -- the most reliable signal when present, common in IEEE/
   Vancouver/numbered-reference styles.
2. Blank-line-separated paragraphs -- common when each reference was its
   own paragraph in the source document (frequent in DOCX exports).
3. A fallback regex that looks for the start of an author-year citation
   pattern (``Surname, I. (2020)`` / ``Surname et al. (2020)``) typical of
   APA/Harvard-style reference lists that aren't numbered.
4. If none of the above produce more than one chunk, fall back to
   splitting on newlines and merging short continuation lines with the
   previous one (handles reference lists that wrap across lines without
   blank-line separation).
"""

from __future__ import annotations

import re

# 1. Numbered markers: "1.", "[1]", "1)", "(1)" at the start of a line,
#    followed by whitespace. Captures the marker so we can split on it.
_NUMBERED_MARKER_RE = re.compile(
    r"(?m)^\s*(?:\[\d{1,4}\]|\(\d{1,4}\)|\d{1,4}[.)])\s+"
)

# 3. Fallback author-year start pattern, e.g. "Smith, J. (2020)" or
#    "Smith, J., & Doe, A. (2019)" or "Smith et al. (2021)".
_AUTHOR_YEAR_START_RE = re.compile(
    r"(?m)^(?=[A-Z][A-Za-z\u00C0-\u017F'\-]+,?\s+"
    r"(?:[A-Z]\.(?:\s?[A-Z]\.)*|[A-Za-z\u00C0-\u017F'\-]+)"
    r"(?:,|\s+et al\.?|\s*&)?.{0,120}?\(\d{4}[a-z]?\))"
)

_MIN_REFERENCE_LENGTH = 20  # chars; shorter fragments are probably noise/headers


def _clean_chunks(chunks: list[str]) -> list[str]:
    cleaned = []
    for chunk in chunks:
        text = re.sub(r"\s+", " ", chunk).strip()
        if len(text) >= _MIN_REFERENCE_LENGTH:
            cleaned.append(text)
    return cleaned


def _split_by_numbered_markers(text: str) -> list[str]:
    matches = list(_NUMBERED_MARKER_RE.finditer(text))
    if len(matches) < 2:
        return []
    chunks = []
    for i, match in enumerate(matches):
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        chunks.append(text[start:end])
    return _clean_chunks(chunks)


def _split_by_blank_lines(text: str) -> list[str]:
    raw_chunks = re.split(r"\n\s*\n+", text)
    return _clean_chunks(raw_chunks)


def _split_by_author_year_start(text: str) -> list[str]:
    matches = list(_AUTHOR_YEAR_START_RE.finditer(text))
    if len(matches) < 2:
        return []
    chunks = []
    for i, match in enumerate(matches):
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        chunks.append(text[start:end])
    return _clean_chunks(chunks)


def _split_by_merged_lines(text: str) -> list[str]:
    """Last-resort fallback: treat each non-trivial line as a candidate
    reference, merging short lines (likely wrapped continuations) into
    the previous line."""
    lines = [ln.strip() for ln in text.split("\n")]
    lines = [ln for ln in lines if ln]
    if not lines:
        return []

    merged: list[str] = []
    for line in lines:
        starts_new = bool(re.match(r"^(?:\[\d+\]|\(\d+\)|\d+[.)])\s*", line)) or bool(
            re.match(r"^[A-Z]", line)
        )
        if merged and not starts_new:
            merged[-1] = f"{merged[-1]} {line}"
        else:
            merged.append(line)
    return _clean_chunks(merged)


def split_into_references(text: str) -> list[str]:
    """Split a block of reference-list text into individual reference strings.

    Args:
        text: Raw text containing one or more bibliographic references.

    Returns:
        A list of individual reference strings. Never raises; returns an
        empty list for empty/whitespace-only input. Falls back
        progressively through heuristics so that even poorly-formatted
        input yields *something* rather than being silently dropped.
    """
    if not text or not text.strip():
        return []

    for splitter in (_split_by_numbered_markers, _split_by_blank_lines, _split_by_author_year_start):
        chunks = splitter(text)
        if len(chunks) > 1:
            return chunks

    # Nothing with >1 chunk worked; try the merged-lines fallback.
    chunks = _split_by_merged_lines(text)
    if chunks:
        return chunks

    # Absolute last resort: the whole blob is a single reference.
    whole = re.sub(r"\s+", " ", text).strip()
    return [whole] if whole else []
