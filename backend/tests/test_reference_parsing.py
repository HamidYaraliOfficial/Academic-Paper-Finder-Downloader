"""
Unit tests for raw citation parsing / reference extraction.

Target: app.services.reference_extractor.parse_citation_fields

Expected behavior (per PART 2.2 of the master prompt):
- parse_citation_fields(raw_text: str) -> dict
  - Returns a dict including at least: "title", "authors", "year", "doi", "journal",
    "citation_style" (best-effort guess), and "matching_confidence" (extraction-side, not the
    provider-matching score from the matching engine).
  - Must correctly extract title/year/doi from both APA- and IEEE-style raw citation strings.
  - Must not raise for a reference with no DOI; "doi" should simply be None/empty in that case.
  - Must never silently drop a reference -- a low-confidence parse should still return the best
    guess fields rather than an empty dict.

Author / Creator: Hamid Yarali (حمید یارعلی)
"""
from __future__ import annotations

import pytest

pytest.importorskip(
    "app.services.reference_extractor",
    reason="app.services.reference_extractor is provided by the parallel backend services build.",
)

from app.services.reference_extractor import parse_citation_fields  # noqa: E402


def test_parses_apa_style_reference_with_doi():
    raw = (
        "Watkins, C. J. C. H., & Dayan, P. (1992). Q-learning. "
        "Machine Learning, 8(3-4), 279-292. https://doi.org/10.1007/BF00992698"
    )
    fields = parse_citation_fields(raw)
    assert fields["year"] == 1992
    assert "q-learning" in fields["title"].lower()
    assert fields["doi"] == "10.1007/BF00992698"


def test_parses_apa_style_reference_without_doi():
    raw = (
        "Smith, J. A., & Zhang, L. (2024). Deep learning approaches for remote sensing image "
        "classification: A survey. Journal of Remote Sensing Applications, 12(2), 101-134."
    )
    fields = parse_citation_fields(raw)
    assert fields["year"] == 2024
    assert "deep learning" in fields["title"].lower()
    assert not fields.get("doi")


def test_parses_ieee_style_reference_with_doi():
    raw = (
        'K. He, X. Zhang, S. Ren and J. Sun, "Deep Residual Learning for Image Recognition," '
        "2016 IEEE Conference on Computer Vision and Pattern Recognition (CVPR), "
        "Las Vegas, NV, USA, 2016, pp. 770-778, doi: 10.1109/CVPR.2016.90."
    )
    fields = parse_citation_fields(raw)
    assert fields["year"] == 2016
    assert "deep residual learning" in fields["title"].lower()
    assert fields["doi"] == "10.1109/CVPR.2016.90"


def test_parses_ieee_style_reference_without_doi():
    raw = (
        'J. Devlin, M. Chang, K. Lee and K. Toutanova, "BERT: Pre-training of Deep Bidirectional '
        'Transformers for Language Understanding," Proceedings of NAACL-HLT 2019, '
        "Minneapolis, MN, USA, 2019, pp. 4171-4186."
    )
    fields = parse_citation_fields(raw)
    assert fields["year"] == 2019
    assert "bert" in fields["title"].lower()
    assert not fields.get("doi")


def test_never_returns_empty_dict_for_nonempty_input():
    raw = "Okafor, P. (2022). Federated learning for privacy-preserving healthcare analytics."
    fields = parse_citation_fields(raw)
    assert fields
    assert "title" in fields
