"""DOCX text extraction using python-docx."""

from __future__ import annotations

import logging

logger = logging.getLogger("app.parsers.docx")

try:
    import docx  # python-docx
except ImportError:  # pragma: no cover
    docx = None
    logger.warning("python-docx is not installed; DOCX parsing will be unavailable.")


def extract_text_from_docx(path: str) -> str:
    """Extract the full plain-text content of a DOCX file.

    Reads paragraph text and table cell text (bibliographies are
    occasionally stored in tables in some reference-management exports),
    preserving document order as much as python-docx allows.

    Args:
        path: Filesystem path to the .docx file.

    Returns:
        The extracted text, with paragraphs and table rows separated by
        newlines. Returns an empty string on failure.
    """
    if docx is None:
        logger.error("Cannot extract DOCX text: python-docx is not installed.")
        return ""

    try:
        document = docx.Document(path)
    except Exception as exc:
        logger.error("Failed to open DOCX %s: %s", path, exc)
        return ""

    lines: list[str] = []

    try:
        for paragraph in document.paragraphs:
            text = paragraph.text.strip()
            if text:
                lines.append(text)

        for table in document.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    lines.append(" | ".join(cells))
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("Partial failure while reading DOCX content from %s: %s", path, exc)

    return "\n".join(lines)
