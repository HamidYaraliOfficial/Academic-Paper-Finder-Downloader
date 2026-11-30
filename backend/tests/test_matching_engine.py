"""
Unit tests for the fuzzy title-matching confidence engine.

Target: app.services.matching_engine.compute_match_confidence / normalize_title

Expected behavior (per PART 4 of the master prompt):
- normalize_title(title: str) -> str
  - Lowercases, strips punctuation, collapses whitespace, normalizes unicode, and removes
    hyphenation differences, so that two titles differing only in case/punctuation/spacing
    normalize to the same string.

- compute_match_confidence(reference: dict, candidate: dict) -> int
  - Returns an integer confidence score from 0 to 100.
  - A reference and candidate with an identical, normalized title, matching year, and matching
    DOI should score in the "very high confidence" band (>= 95).
  - A reference and candidate with a clearly different title should score low (< 70), per the
    documented policy thresholds:
        95-100: very high confidence
        85-94:  high confidence
        70-84:  potential match, review recommended
        <70:    do not auto-associate

Author / Creator: Hamid Yarali (حمید یارعلی)
"""
from __future__ import annotations

import pytest

pytest.importorskip(
    "app.services.matching_engine",
    reason="app.services.matching_engine is provided by the parallel backend services build.",
)

from app.services.matching_engine import (  # noqa: E402
    compute_match_confidence,
    normalize_title,
)


def test_normalize_title_strips_case_and_punctuation():
    a = normalize_title("Attention Is All You Need!")
    b = normalize_title("attention is all you need")
    assert a == b


def test_normalize_title_collapses_whitespace():
    a = normalize_title("Deep   Learning\tfor\nRemote Sensing")
    b = normalize_title("Deep Learning for Remote Sensing")
    assert a == b


def test_normalize_title_handles_hyphenation():
    a = normalize_title("Transformer-Based Image Segmentation")
    b = normalize_title("Transformer Based Image Segmentation")
    assert a == b


def test_identical_title_doi_and_year_scores_very_high():
    reference = {
        "title": "Human-level control through deep reinforcement learning",
        "year": 2015,
        "doi": "10.1038/nature14236",
        "authors": ["Mnih, V."],
        "journal": "Nature",
    }
    candidate = {
        "title": "Human-level control through deep reinforcement learning",
        "year": 2015,
        "doi": "10.1038/nature14236",
        "authors": ["Mnih, V."],
        "journal": "Nature",
    }
    score = compute_match_confidence(reference, candidate)
    assert 0 <= score <= 100
    assert score >= 95


def test_slightly_different_title_with_matching_metadata_scores_high_or_above():
    reference = {
        "title": "Attention is all you need",
        "year": 2017,
        "doi": None,
        "authors": ["Vaswani, A."],
        "journal": None,
    }
    candidate = {
        "title": "Attention Is All You Need",  # case difference only
        "year": 2017,
        "doi": None,
        "authors": ["Vaswani, A."],
        "journal": None,
    }
    score = compute_match_confidence(reference, candidate)
    assert score >= 85


def test_completely_different_title_scores_low():
    reference = {
        "title": "Q-learning",
        "year": 1992,
        "doi": "10.1007/BF00992698",
        "authors": ["Watkins, C."],
        "journal": "Machine Learning",
    }
    candidate = {
        "title": "Federated learning for privacy-preserving healthcare analytics",
        "year": 2022,
        "doi": None,
        "authors": ["Okafor, P."],
        "journal": None,
    }
    score = compute_match_confidence(reference, candidate)
    assert score < 70


def test_score_is_within_valid_range_for_arbitrary_input():
    reference = {"title": "Some Paper Title", "year": 2020, "doi": None, "authors": [], "journal": None}
    candidate = {"title": "Some Other Paper", "year": 2021, "doi": None, "authors": [], "journal": None}
    score = compute_match_confidence(reference, candidate)
    assert isinstance(score, (int, float))
    assert 0 <= score <= 100
