"""Reference extraction: dispatches raw input files to the right parser,
splits text blobs into individual references, and extracts structured
citation fields from each raw reference string (PART 2.2 of the spec).
"""

from __future__ import annotations

import logging
import re
import unicodedata

from app.parsers.pdf_parser import extract_text_from_pdf, extract_references_section
from app.parsers.docx_parser import extract_text_from_docx
from app.parsers.txt_parser import read_text_file
from app.parsers.bib_parser import parse_bib_file
from app.parsers.ris_parser import parse_ris_file
from app.parsers.csv_parser import parse_csv_file
from app.parsers.json_parser import parse_json_file
from app.parsers.reference_splitter import split_into_references

logger = logging.getLogger("app.services.reference_extractor")

# --------------------------------------------------------------------------
# Regexes for parse_citation_fields. DOI/URL extraction is the highest-value,
# most-robust part (works regardless of citation style); the rest are
# best-effort heuristics tuned against common APA/IEEE/Vancouver/Chicago/
# Harvard/MLA/Nature patterns.
# --------------------------------------------------------------------------

# Robust DOI pattern per the spec: 10.NNNN+/suffix, stopping at whitespace or
# common trailing/bracketing punctuation that isn't part of the DOI itself.
DOI_REGEX = re.compile(r"10\.\d{4,9}/[^\s\"'<>,;]+", re.IGNORECASE)

URL_REGEX = re.compile(r"https?://[^\s\"'<>\)]+", re.IGNORECASE)

# Year: a 4-digit year starting with 19 or 20, optionally in parentheses,
# optionally followed by a disambiguating lowercase letter (e.g. "2020a").
YEAR_REGEX = re.compile(r"\(?(1[9]\d{2}|20\d{2})[a-z]?\)?")

ISBN_REGEX = re.compile(
    r"\bISBN(?:-1[03])?:?\s*((?:97[89][- ]?)?(?:\d[- ]?){9}[\dXx])\b", re.IGNORECASE
)
ISSN_REGEX = re.compile(r"\bISSN:?\s*(\d{4}-\d{3}[\dXx])\b", re.IGNORECASE)

# Volume(Issue), e.g. "12(3)" or "Vol. 12, No. 3".
VOLUME_ISSUE_REGEX = re.compile(r"\b(\d{1,4})\s*\((\d{1,4})\)")
VOLUME_ONLY_REGEX = re.compile(r"\bvol(?:ume)?\.?\s*(\d{1,4})\b", re.IGNORECASE)
ISSUE_ONLY_REGEX = re.compile(r"\b(?:no|iss(?:ue)?)\.?\s*(\d{1,4})\b", re.IGNORECASE)

# Page ranges: "123-145", "pp. 123-145", "p. 123".
PAGES_REGEX = re.compile(
    r"\bpp?\.?\s*(\d+\s*[-\u2013]\s*\d+|\d+)\b"       # "p. 123" / "pp. 123-145"
    r"|\b(\d{2,5}\s*[-\u2013]\s*\d{2,5})\b",           # bare "123-145" (common after volume/issue, e.g. Nature style)
    re.IGNORECASE,
)

# Quoted or title-cased title candidate: text in quotes is a very strong
# signal across APA/IEEE/Vancouver/Harvard styles that routinely quote titles.
QUOTED_TITLE_REGEX = re.compile(r'["\u201c\u2018\'](.{8,300}?)["\u201d\u2019\']')

# Leading numbering markers to strip before field extraction, e.g. "[12] ", "3. ", "(4) ".
LEADING_MARKER_REGEX = re.compile(r"^\s*(?:\[\d+\]|\(\d+\)|\d{1,4}[.)])\s*")

# Author block heuristic: a run of "Surname, I." / "Surname, I.I." segments
# (optionally with "&"/"and"/"et al.") at the start of the reference, common
# to APA/Harvard/Vancouver styles.
_AUTHOR_CONNECTOR = r"(?:,\s*&\s*|,\s*and\s+|\s*&\s*|\s+and\s+|,\s*)"

AUTHOR_BLOCK_REGEX = re.compile(
    r"^((?:[A-Z][\w'\u00C0-\u017F\-]+,\s*(?:[A-Z]\.(?:\s?[A-Z]\.)*|[A-Z][\w'\u00C0-\u017F\-]+)\.?"
    rf"{_AUTHOR_CONNECTOR})*"
    r"[A-Z][\w'\u00C0-\u017F\-]+,\s*(?:[A-Z]\.(?:\s?[A-Z]\.)*|[A-Z][\w'\u00C0-\u017F\-]+)\.?"
    r"(?:,?\s*et al\.?)?)"
)

# IEEE-style author block: "J. Smith, A. Doe, and C. Lee, " before a quoted title.
IEEE_AUTHOR_BLOCK_REGEX = re.compile(
    r"^((?:[A-Z]\.(?:\s?[A-Z]\.)*\s+[A-Z][\w'\u00C0-\u017F\-]+(?:,\s*|\s+and\s+|\s*&\s*))*"
    r"[A-Z]\.(?:\s?[A-Z]\.)*\s+[A-Z][\w'\u00C0-\u017F\-]+(?:,?\s*et al\.?)?)"
)


def normalize_reference_text(text: str) -> str:
    """Whitespace/unicode-normalize a raw reference string.

    Applied uniformly regardless of citation style: NFKC unicode
    normalization (consistent character forms), collapsed whitespace,
    and trimmed leading/trailing punctuation noise.
    """
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKC", text)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def _extract_doi(text: str) -> str | None:
    match = DOI_REGEX.search(text)
    if not match:
        return None
    doi = match.group(0).strip().strip(".,;:)]}>\"'")
    return doi or None


def _extract_url(text: str, doi: str | None) -> str | None:
    for match in URL_REGEX.finditer(text):
        url = match.group(0).strip().strip(".,;:)]}>\"'")
        # Prefer a URL that isn't just the doi.org redirect for the DOI we
        # already captured separately (still useful as a fallback below).
        if doi and f"doi.org/{doi}" in url.lower():
            continue
        return url
    # Fall back to the doi.org URL itself if nothing else was found.
    match = URL_REGEX.search(text)
    return match.group(0).strip().strip(".,;:)]}>\"'") if match else None


def _extract_year(text: str) -> int | None:
    match = YEAR_REGEX.search(text)
    if not match:
        return None
    try:
        return int(match.group(1))
    except (TypeError, ValueError):
        return None


def _extract_authors(text: str) -> list:
    for pattern in (AUTHOR_BLOCK_REGEX, IEEE_AUTHOR_BLOCK_REGEX):
        match = pattern.match(text)
        if match:
            block = match.group(1)
            # Split on "and"/"&"/"," while being careful not to split
            # "Surname, I." pairs apart from each other incorrectly --
            # good-enough heuristic: split on ") and (" style separators
            # first by normalizing connectors, then split on ';' if used,
            # else split on ", " and recombine "Surname" + "Initials" pairs.
            block = re.sub(r"\s+and\s+|\s*&\s*", ", ", block).rstrip(", ")
            tokens = [t.strip() for t in block.split(",") if t.strip()]
            authors = []
            i = 0
            while i < len(tokens):
                token = tokens[i]
                if re.fullmatch(r"[A-Z]\.(?:\s?[A-Z]\.)*", token) and authors:
                    # This initials token belongs to the previous surname.
                    authors[-1] = f"{authors[-1]}, {token}"
                    i += 1
                    continue
                if i + 1 < len(tokens) and re.fullmatch(r"[A-Z]\.(?:\s?[A-Z]\.)*", tokens[i + 1]):
                    authors.append(f"{token}, {tokens[i + 1]}")
                    i += 2
                    continue
                authors.append(token)
                i += 1
            authors = [a.strip().rstrip(".") for a in authors if a.strip() and a.lower().strip() != "et al"]
            if authors:
                return authors
    return []


def _extract_title(text: str, authors: list, year) -> str | None:
    quoted = QUOTED_TITLE_REGEX.search(text)
    if quoted:
        candidate = quoted.group(1).strip()
        if len(candidate) >= 8:
            return candidate

    # Fallback: the segment between the end of the author block (or start
    # of string) and the first strong delimiter (year, DOI, or a trailing
    # ". " before what looks like a journal name) is treated as the title.
    remainder = text
    author_match = AUTHOR_BLOCK_REGEX.match(text) or IEEE_AUTHOR_BLOCK_REGEX.match(text)
    if author_match:
        remainder = text[author_match.end():].lstrip(" ,.")

    # APA/Harvard style puts the year immediately after the author block,
    # BEFORE the title: "Smith, J. (2020). Title. Journal...". Skip that
    # leading year marker so it isn't mistaken for a title-ending delimiter.
    leading_year_match = re.match(r"^\(?(1[9]\d{2}|20\d{2})[a-z]?\)?\.?\s*", remainder)
    if leading_year_match:
        remainder = remainder[leading_year_match.end():]

    year_match = YEAR_REGEX.search(remainder)
    if year_match:
        remainder = remainder[: year_match.start()]

    doi_match = DOI_REGEX.search(remainder)
    if doi_match:
        remainder = remainder[: doi_match.start()]

    # Trim to the first sentence-like boundary if the remainder is long
    # (likely bleeding into journal/venue info).
    parts = re.split(r"\.\s+", remainder.strip(" .,"))
    candidate = parts[0].strip(" .,\"'") if parts else remainder.strip()

    return candidate if len(candidate) >= 8 else (remainder.strip(" .,\"'") or None)


def _extract_journal(text: str, title: str | None) -> str | None:
    # Heuristic: the segment right after the title (or after the year, if
    # the title extraction failed) up to the volume/pages/DOI, often the
    # journal/conference name in APA/IEEE/Vancouver/Chicago/Harvard styles.
    search_text = text
    if title and title in text:
        search_text = text[text.index(title) + len(title):]
    search_text = search_text.lstrip(" .,\"'")

    # Cut at volume/issue, page range, or DOI -- whichever comes first.
    cut_points = []
    for pattern in (VOLUME_ISSUE_REGEX, VOLUME_ONLY_REGEX, PAGES_REGEX, DOI_REGEX, YEAR_REGEX):
        m = pattern.search(search_text)
        if m:
            cut_points.append(m.start())
    end = min(cut_points) if cut_points else len(search_text)

    candidate = search_text[:end].strip(" ,.;:\"'")
    # A journal name is rarely extremely long or extremely short; guard
    # against grabbing an unrelated sentence fragment.
    if candidate and 3 <= len(candidate) <= 200:
        return candidate
    return None


def parse_citation_fields(raw_text: str) -> dict:
    """Extract structured citation fields from a single raw reference string.

    Uses regex heuristics tuned to work reasonably across APA 6/7, IEEE,
    Vancouver, Chicago, Harvard, MLA, Nature, Springer, and Elsevier-style
    references. DOI and URL extraction are style-independent and treated
    as the most reliable signals; title/author/year/journal extraction is
    best-effort.

    Args:
        raw_text: A single reference string (already split out of a
            larger reference list, or supplied directly e.g. from a
            structured parser).

    Returns:
        A dict with keys: title, authors (list[str]), year, journal,
        volume, issue, pages, doi, isbn, issn, url.
    """
    text = normalize_reference_text(raw_text)
    text = LEADING_MARKER_REGEX.sub("", text)

    doi = _extract_doi(text)
    url = _extract_url(text, doi)
    year = _extract_year(text)
    authors = _extract_authors(text)
    title = _extract_title(text, authors, year)
    journal = _extract_journal(text, title)

    isbn_match = ISBN_REGEX.search(text)
    isbn = re.sub(r"[-\s]", "", isbn_match.group(1)) if isbn_match else None

    issn_match = ISSN_REGEX.search(text)
    issn = issn_match.group(1) if issn_match else None

    volume = issue = pages = None
    vi_match = VOLUME_ISSUE_REGEX.search(text)
    if vi_match:
        volume, issue = vi_match.group(1), vi_match.group(2)
    else:
        v_match = VOLUME_ONLY_REGEX.search(text)
        if v_match:
            volume = v_match.group(1)
        i_match = ISSUE_ONLY_REGEX.search(text)
        if i_match:
            issue = i_match.group(1)

    pages_match = PAGES_REGEX.search(text)
    if pages_match:
        raw_pages = pages_match.group(1) or pages_match.group(2)
        pages = re.sub(r"\s*[-\u2013]\s*", "-", raw_pages) if raw_pages else None

    return {
        "title": title,
        "authors": authors,
        "year": year,
        "journal": journal,
        "volume": volume,
        "issue": issue,
        "pages": pages,
        "doi": doi,
        "isbn": isbn,
        "issn": issn,
        "url": url,
    }


def _score_confidence(fields: dict) -> int:
    """Heuristic 0-100 confidence: 95 if DOI found, else scored by how
    many fields were successfully extracted."""
    if fields.get("doi"):
        return 95

    weighted_fields = [
        ("title", 35),
        ("authors", 20),
        ("year", 20),
        ("journal", 15),
        ("url", 10),
    ]
    score = 0
    for key, weight in weighted_fields:
        value = fields.get(key)
        if value:
            score += weight
    return min(score, 90)  # cap below the DOI-backed 95 tier


def _build_reference_dict(original: str, fields: dict, source: str) -> dict:
    confidence = _score_confidence(fields)
    status = "extracted" if confidence >= 70 else "needs_review"

    return {
        "original_reference": original,
        "normalized_reference": normalize_reference_text(original),
        "title": fields.get("title"),
        "authors": fields.get("authors") or [],
        "year": fields.get("year"),
        "journal": fields.get("journal"),
        "volume": fields.get("volume"),
        "issue": fields.get("issue"),
        "pages": fields.get("pages"),
        "doi": fields.get("doi"),
        "isbn": fields.get("isbn"),
        "issn": fields.get("issn"),
        "url": fields.get("url"),
        "matching_confidence": confidence,
        "extraction_source": source,
        "status": status,
    }


def _from_structured_entries(entries: list, source: str) -> list:
    """Convert already-structured parser output (bib/ris/csv/json) into
    the same final reference-dict shape used for free-text extraction,
    re-running DOI/URL regex extraction over the raw entry as a backstop
    in case the structured field was missing or malformed."""
    results = []
    for entry in entries:
        title = entry.get("title") or None
        authors = entry.get("authors") or []
        year = None
        if entry.get("year"):
            year_match = YEAR_REGEX.search(str(entry["year"]))
            year = int(year_match.group(1)) if year_match else None
        journal = entry.get("journal") or None
        doi = entry.get("doi") or None

        raw_blob = " ".join(
            str(v) for v in [entry.get("raw_entry")] if v
        ) or " ".join(filter(None, [title, journal, str(entry.get("year") or "")]))

        if not doi:
            doi = _extract_doi(raw_blob) if raw_blob else None

        fields = {
            "title": title,
            "authors": authors,
            "year": year,
            "journal": journal,
            "volume": None,
            "issue": None,
            "pages": None,
            "doi": doi,
            "isbn": None,
            "issn": None,
            "url": _extract_url(raw_blob, doi) if raw_blob else None,
        }

        original = title or raw_blob or str(entry)
        results.append(_build_reference_dict(original, fields, source))
    return results


def extract_references(file_path: str, file_type: str) -> list:
    """Extract a list of normalized reference dicts from an input file.

    Dispatches to the appropriate parser by ``file_type``, splits
    free-text formats (pdf/docx/txt) into individual reference strings,
    and runs ``parse_citation_fields`` over each one. Structured formats
    (bib/ris/csv/json) already yield discrete entries and are passed
    through a lighter normalization pass instead.

    Args:
        file_path: Filesystem path to the input file.
        file_type: One of "pdf", "docx", "txt", "bib", "ris", "csv", "json".

    Returns:
        A list of reference dicts, each with keys: original_reference,
        normalized_reference, title, authors, year, journal, volume,
        issue, pages, doi, isbn, issn, url, matching_confidence,
        extraction_source, status. Uncertain references are never
        dropped -- they are included with status "needs_review".
    """
    file_type = (file_type or "").lower().lstrip(".")

    if file_type == "pdf":
        full_text = extract_text_from_pdf(file_path)
        section = extract_references_section(full_text)
        raw_refs = split_into_references(section)
        return [_build_reference_dict(r, parse_citation_fields(r), file_type) for r in raw_refs]

    if file_type == "docx":
        full_text = extract_text_from_docx(file_path)
        section = extract_references_section(full_text)
        raw_refs = split_into_references(section)
        return [_build_reference_dict(r, parse_citation_fields(r), file_type) for r in raw_refs]

    if file_type == "txt":
        full_text = read_text_file(file_path)
        section = extract_references_section(full_text)
        raw_refs = split_into_references(section)
        return [_build_reference_dict(r, parse_citation_fields(r), file_type) for r in raw_refs]

    if file_type == "bib":
        entries = parse_bib_file(file_path)
        return _from_structured_entries(entries, file_type)

    if file_type == "ris":
        entries = parse_ris_file(file_path)
        return _from_structured_entries(entries, file_type)

    if file_type == "csv":
        entries = parse_csv_file(file_path)
        return _from_structured_entries(entries, file_type)

    if file_type == "json":
        entries = parse_json_file(file_path)
        return _from_structured_entries(entries, file_type)

    logger.warning("Unsupported file_type %r for extract_references; returning [].", file_type)
    return []
