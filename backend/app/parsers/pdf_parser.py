"""PDF text extraction and references-section isolation.

Uses PyMuPDF (``fitz``) for robust, fast text extraction from text-based
PDFs. Scanned/image-only PDFs are out of scope here (OCR, if enabled, is
handled by a separate optional pipeline per PART 2.1 of the master spec);
this module focuses on ordinary text-layer PDFs, which cover the vast
majority of academic papers and reference lists.
"""

from __future__ import annotations

import logging
import re

logger = logging.getLogger("app.parsers.pdf")

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover - PyMuPDF should be an installed dependency
    fitz = None
    logger.warning("PyMuPDF (fitz) is not installed; PDF parsing will be unavailable.")


# Headings that commonly introduce a bibliography / reference list in
# academic papers, across common citation style conventions and a few
# language variants.
_REFERENCE_HEADING_PATTERNS = [
    r"^\s*references\s*$",
    r"^\s*reference\s+list\s*$",
    r"^\s*bibliography\s*$",
    r"^\s*works\s+cited\s*$",
    r"^\s*literature\s+cited\s*$",
    r"^\s*cited\s+literature\s*$",
    r"^\s*\d+\.?\s*references\s*$",
    r"^\s*references\s+and\s+notes\s*$",
    r"^\s*\u0645\u0631\u0627\u062c\u0639\s*$",  # Persian: "References" (Marajeh)
]

# Headings that commonly mark the *end* of a reference list, so we don't
# keep capturing appendices/acknowledgements as "references".
_SECTION_STOP_PATTERNS = [
    r"^\s*appendix\b",
    r"^\s*acknowledge?ments?\s*$",
    r"^\s*supplementary\b",
    r"^\s*author\s+contributions?\s*$",
    r"^\s*conflicts?\s+of\s+interest\s*$",
    r"^\s*about\s+the\s+authors?\s*$",
]

_HEADING_RE = re.compile("|".join(_REFERENCE_HEADING_PATTERNS), re.IGNORECASE | re.MULTILINE)
_STOP_RE = re.compile("|".join(_SECTION_STOP_PATTERNS), re.IGNORECASE | re.MULTILINE)


def extract_text_from_pdf(path: str) -> str:
    """Extract the full plain-text content of a PDF file.

    Args:
        path: Filesystem path to the PDF document.

    Returns:
        The concatenated text of all pages (page breaks separated by a
        form-feed marker ``\\n\\n`` for readability). Returns an empty
        string if the file cannot be opened or PyMuPDF is unavailable.
    """
    if fitz is None:
        logger.error("Cannot extract PDF text: PyMuPDF is not installed.")
        return ""

    text_parts: list[str] = []
    try:
        with fitz.open(path) as doc:
            for page in doc:
                try:
                    text_parts.append(page.get_text("text"))
                except Exception as exc:  # pragma: no cover - defensive
                    logger.warning("Failed to extract text from a page in %s: %s", path, exc)
    except Exception as exc:
        logger.error("Failed to open PDF %s: %s", path, exc)
        return ""

    return "\n\n".join(text_parts)


def extract_references_section(full_text: str) -> str:
    """Attempt to isolate the references/bibliography section of a document.

    Strategy:
      1. Find the *last* occurrence of a recognized "References" / "Bibliography"
         heading (the last occurrence is used because papers sometimes mention
         "references" in running text before the actual section).
      2. Capture everything after that heading up to the next clear
         stop-heading (Appendix, Acknowledgements, ...), or to the end of
         the document if no stop-heading is found.
      3. If no heading is found at all, fall back to returning the full
         text unchanged (callers should still attempt reference splitting
         on it -- better to over-include than to silently drop content).

    Args:
        full_text: The complete extracted text of a document.

    Returns:
        The isolated references section text, or the original text if no
        heading could be confidently located.
    """
    if not full_text or not full_text.strip():
        return ""

    matches = list(_HEADING_RE.finditer(full_text))
    if not matches:
        logger.info("No explicit references heading found; returning full text as fallback.")
        return full_text

    last_match = matches[-1]
    start = last_match.end()
    remainder = full_text[start:]

    stop_match = _STOP_RE.search(remainder)
    if stop_match:
        remainder = remainder[: stop_match.start()]

    section = remainder.strip()
    # Sanity check: a references section that's suspiciously short compared
    # to the source document is probably a false positive (e.g. the heading
    # matched inline text, not an actual section). In that case, fall back
    # to the full text rather than returning a near-empty result.
    if len(section) < 40 and len(full_text) > 500:
        logger.info("Isolated references section looked too short; falling back to full text.")
        return full_text

    return section
