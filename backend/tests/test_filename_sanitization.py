"""
Unit tests for filename sanitization logic.

Target: app.services.filename_manager.build_filename

Expected signature (per PART 6 of the master prompt):
    build_filename(
        template: str,
        *,
        first_author: str = "",
        year: str | int = "",
        title: str = "",
        short_title: str = "",
        doi: str = "",
        journal: str = "",
        custom_name: str = "",
        existing_filenames: set[str] | None = None,
    ) -> str

build_filename must:
- Substitute the supported template tokens: {first_author} {year} {title} {short_title}
  {doi} {journal} {custom_name}.
- Strip/replace filesystem-invalid characters (e.g. / \\ : * ? " < > |).
- Normalize whitespace to single underscores or spaces consistently.
- Always end with the ".pdf" extension.
- Prevent path traversal (no leading "..", no embedded "/" or "\\" that could escape a folder).
- Truncate overly long filenames to a safe maximum length while preserving the extension.
- When a name collides with `existing_filenames`, append a safe numeric suffix rather than
  overwriting (e.g. "Smith_2024_Title.pdf" -> "Smith_2024_Title_1.pdf").

Author / Creator: Hamid Yarali (حمید یارعلی)
"""
from __future__ import annotations

import pytest

pytest.importorskip(
    "app.services.filename_manager",
    reason="app.services.filename_manager is provided by the parallel backend services build.",
)

from app.services.filename_manager import build_filename  # noqa: E402


def test_default_template_produces_expected_filename():
    name = build_filename(
        "{first_author}_{year}_{title}.pdf",
        first_author="Smith",
        year=2024,
        title="Deep Learning for Remote Sensing",
    )
    assert name == "Smith_2024_Deep_Learning_for_Remote_Sensing.pdf"


def test_removes_invalid_filesystem_characters():
    name = build_filename(
        "{first_author}_{year}_{title}.pdf",
        first_author="O'Brien",
        year=2023,
        title='A Study: "Attention" / Transformers? <Really>',
    )
    for bad_char in '/\\:*?"<>|':
        assert bad_char not in name


def test_normalizes_whitespace():
    name = build_filename(
        "{title}.pdf",
        title="  Multiple   spaces   and\ttabs  ",
    )
    assert "  " not in name
    assert "\t" not in name


def test_preserves_pdf_extension():
    name = build_filename("{title}.pdf", title="Some Title")
    assert name.endswith(".pdf")
    assert name.count(".pdf") == 1


def test_prevents_path_traversal():
    name = build_filename(
        "{title}.pdf",
        title="../../etc/passwd",
    )
    assert ".." not in name
    assert "/" not in name
    assert "\\" not in name


def test_long_title_is_truncated_but_keeps_extension():
    long_title = "A" * 500
    name = build_filename("{title}.pdf", title=long_title)
    assert len(name) <= 260  # generous OS-safe ceiling
    assert name.endswith(".pdf")


def test_duplicate_filenames_get_safe_suffix():
    first = build_filename(
        "{first_author}_{year}_{title}.pdf",
        first_author="Smith",
        year=2024,
        title="Deep Learning",
    )
    second = build_filename(
        "{first_author}_{year}_{title}.pdf",
        first_author="Smith",
        year=2024,
        title="Deep Learning",
        existing_filenames={first},
    )
    assert second != first
    assert second.endswith(".pdf")
    assert second.startswith("Smith_2024_Deep_Learning")


def test_doi_based_template():
    name = build_filename("{doi}.pdf", doi="10.1038/nature14236")
    assert name.endswith(".pdf")
    assert "/" not in name.replace(".pdf", "")


def test_custom_name_template():
    name = build_filename("{custom_name}.pdf", custom_name="my-custom-name")
    assert name == "my-custom-name.pdf"
