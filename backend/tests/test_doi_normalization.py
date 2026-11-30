"""
Unit tests for DOI normalization and extraction.

Target: app.services.doi_resolver.normalize_doi

Expected behavior (per PART 2.2 and PART 4, Stage 1 of the master prompt):
- normalize_doi(raw: str) -> str | None
  - Strips a leading "https://doi.org/", "http://doi.org/", "doi.org/", or "doi:" prefix
    (case-insensitive).
  - Lowercases the DOI (DOIs are conventionally compared case-insensitively).
  - Strips surrounding whitespace and trailing punctuation accidentally captured from prose
    (e.g. a trailing period after a DOI at the end of a sentence).
  - Returns None (or raises) for a clearly invalid input that does not match the DOI pattern
    "10.<registrant>/<suffix>".

A DOI-extraction regex is also duplicated inline here so this test file remains meaningful
and runnable as a standalone sanity check even if the resolver module changes its internal
implementation, as long as the emitted DOI format stays standard.

Author / Creator: Hamid Yarali (حمید یارعلی)
"""
from __future__ import annotations

import re

import pytest

# Standard DOI pattern: registrant code "10." followed by a numeric prefix, "/", and a suffix.
DOI_REGEX = re.compile(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+")


def test_doi_regex_extracts_doi_from_prose():
    text = (
        "Watkins, C. J. C. H., & Dayan, P. (1992). Q-learning. "
        "Machine Learning, 8(3-4), 279-292. https://doi.org/10.1007/BF00992698"
    )
    match = DOI_REGEX.search(text)
    assert match is not None
    assert match.group(0) == "10.1007/BF00992698"


def test_doi_regex_extracts_doi_with_trailing_period_removed_manually():
    text = "See doi:10.1038/nature14236."
    match = DOI_REGEX.search(text)
    assert match is not None
    # The raw regex may include the trailing period; normalize_doi is responsible for
    # stripping accidental trailing punctuation, which is asserted separately below.
    assert match.group(0).startswith("10.1038/nature14236")


pytest.importorskip(
    "app.services.doi_resolver",
    reason="app.services.doi_resolver is provided by the parallel backend services build.",
)

from app.services.doi_resolver import normalize_doi  # noqa: E402


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("10.1038/nature14236", "10.1038/nature14236"),
        ("https://doi.org/10.1038/nature14236", "10.1038/nature14236"),
        ("http://doi.org/10.1038/nature14236", "10.1038/nature14236"),
        ("doi.org/10.1038/nature14236", "10.1038/nature14236"),
        ("DOI:10.1038/NATURE14236", "10.1038/nature14236"),
        ("  10.1038/nature14236  ", "10.1038/nature14236"),
        ("10.1038/nature14236.", "10.1038/nature14236"),
    ],
)
def test_normalize_doi_handles_common_variants(raw, expected):
    assert normalize_doi(raw) == expected


def test_normalize_doi_rejects_invalid_input():
    result = normalize_doi("not a doi at all")
    assert result is None or result == ""


def test_normalize_doi_is_idempotent():
    once = normalize_doi("https://doi.org/10.1007/BF00992698")
    twice = normalize_doi(once)
    assert once == twice
