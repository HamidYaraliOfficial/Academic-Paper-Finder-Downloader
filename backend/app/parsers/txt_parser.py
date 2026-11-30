"""Plain-text file reading with robust encoding detection.

Reference lists are sometimes exported from tools that write non-UTF-8
encodings, and this application explicitly supports Persian/Arabic
bibliographies (cp1256 is a common legacy Windows codepage for Arabic
text; Persian text is also frequently saved as UTF-8 or UTF-8 with BOM).
We try a sequence of encodings from most to least likely and fall back
to latin-1 (which never raises ``UnicodeDecodeError`` since every byte
value maps to a valid code point) as a last resort so this function
never crashes on an unusual file.
"""

from __future__ import annotations

import logging

logger = logging.getLogger("app.parsers.txt")

# Ordered by likelihood for this application's expected inputs:
# modern UTF-8 exports first, UTF-8 with BOM (common from Windows editors
# and Excel), then legacy codepages relevant to Persian/Arabic text, then
# a couple of common Western European fallbacks, and finally latin-1 as
# an always-succeeds last resort.
_ENCODINGS_TO_TRY = (
    "utf-8",
    "utf-8-sig",
    "cp1256",  # Windows Arabic (also used for some legacy Persian text)
    "cp1252",
    "iso-8859-1",
    "latin-1",
)


def _detect_with_chardet(raw: bytes) -> str | None:
    """Best-effort encoding detection using chardet/charset-normalizer if available."""
    try:
        import chardet  # type: ignore

        result = chardet.detect(raw)
        encoding = result.get("encoding")
        confidence = result.get("confidence") or 0
        if encoding and confidence >= 0.6:
            return encoding
    except ImportError:
        pass
    except Exception as exc:  # pragma: no cover - defensive
        logger.debug("chardet detection failed: %s", exc)
    return None


def read_text_file(path: str) -> str:
    """Read a text file, trying multiple encodings until one succeeds cleanly.

    Args:
        path: Filesystem path to the .txt (or similar plain-text) file.

    Returns:
        The decoded file content as a str. Returns an empty string if the
        file cannot be read at all (e.g. missing file / permission error).
    """
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        logger.error("Failed to read text file %s: %s", path, exc)
        return ""

    if not raw:
        return ""

    detected = _detect_with_chardet(raw)
    encodings = ([detected] if detected else []) + list(_ENCODINGS_TO_TRY)

    tried: set[str] = set()
    for encoding in encodings:
        if not encoding or encoding.lower() in tried:
            continue
        tried.add(encoding.lower())
        try:
            return raw.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue

    # latin-1 always succeeds (every byte is a valid Latin-1 code point),
    # so this line is effectively unreachable, but kept as a hard guarantee.
    return raw.decode("latin-1", errors="replace")
