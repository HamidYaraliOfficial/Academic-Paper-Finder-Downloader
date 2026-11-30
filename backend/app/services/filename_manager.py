"""Filename building/sanitization and output-folder organization (PART 6).

Uses ``app.core.security.sanitize_filename`` when available (the
canonical implementation, shared with the rest of the backend) and falls
back to an equivalent local implementation otherwise so this module
still works standalone.
"""

from __future__ import annotations

import os
import re
import unicodedata

try:
    from app.core.security import sanitize_filename as _shared_sanitize_filename
except Exception:  # pragma: no cover - fallback until app.core lands
    _shared_sanitize_filename = None

_INVALID_FS_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WHITESPACE_RE = re.compile(r"\s+")
MAX_FILENAME_LENGTH = 150  # per spec: "~150 chars"


def _local_sanitize_filename(name: str, default: str = "untitled", max_length: int = MAX_FILENAME_LENGTH) -> str:
    if not name:
        return default
    base, ext = name, ""
    if "." in name:
        candidate_base, candidate_ext = name.rsplit(".", 1)
        if candidate_base and 1 <= len(candidate_ext) <= 10 and re.fullmatch(r"[A-Za-z0-9]+", candidate_ext):
            base, ext = candidate_base, "." + candidate_ext.lower()

    base = base.replace("..", "_").replace("/", "_").replace("\\", "_")
    base = _INVALID_FS_CHARS.sub("_", base)
    base = _WHITESPACE_RE.sub(" ", base).strip().strip(". ")
    if not base:
        base = default

    allowed = max(1, max_length - len(ext))
    if len(base) > allowed:
        base = base[:allowed].rstrip("_ .")
        if not base:
            base = default
    return f"{base}{ext}"


def sanitize_filename(name: str, default: str = "untitled", max_length: int = MAX_FILENAME_LENGTH) -> str:
    if _shared_sanitize_filename is not None:
        return _shared_sanitize_filename(name, default=default, max_length=max_length)
    return _local_sanitize_filename(name, default=default, max_length=max_length)


def _slugify_component(text: str, max_words: int = 12) -> str:
    """Turn arbitrary text into a filename-safe component: ASCII-folded
    where practical, spaces -> underscores, limited word count."""
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKD", text)
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = re.sub(r"[^\w\s-]", "", normalized)
    words = normalized.split()
    if max_words:
        words = words[:max_words]
    return "_".join(words)


def _first_author_surname(reference: dict) -> str:
    authors = reference.get("authors") or []
    if not authors:
        return "Unknown"
    first = authors[0]
    if isinstance(first, dict):
        first = first.get("name") or first.get("family") or ""
    first = str(first).strip()
    if "," in first:
        return first.split(",")[0].strip()
    parts = first.split()
    return parts[-1] if parts else "Unknown"


def _short_title(title: str, max_words: int = 6) -> str:
    return _slugify_component(title or "untitled", max_words=max_words)


def build_filename(reference: dict, template: str = "{first_author}_{year}_{title}.pdf") -> str:
    """Build a sanitized filename for a reference using a template string.

    Supported tokens: {title}, {first_author}, {year}, {doi}, {journal},
    {short_title}.

    Args:
        reference: A reference dict with optional keys: title, authors,
            year, doi, journal.
        template: A filename template containing any of the supported
            tokens plus a literal extension (default
            "{first_author}_{year}_{title}.pdf"). Substitution is done
            via plain string replacement (NOT ``str.format``) since this
            template is user-configurable (PART 6.1 / Settings) and
            ``str.format`` on an untrusted format string is a known
            injection vector (it can be coaxed into attribute/item
            lookups on the supplied values, e.g. ``{title.__class__}``).

    Returns:
        A sanitized, length-limited filename (with extension preserved).
    """
    title = reference.get("title") or "untitled"
    year = reference.get("year") or "n.d."
    doi = reference.get("doi") or ""
    journal = reference.get("journal") or ""

    tokens = {
        "title": _slugify_component(title, max_words=20),
        "first_author": _slugify_component(_first_author_surname(reference), max_words=3) or "Unknown",
        "year": str(year),
        "doi": _slugify_component(doi.replace("/", "_").replace(".", "_"), max_words=20) if doi else "no_doi",
        "journal": _slugify_component(journal, max_words=6) or "Unknown_Journal",
        "short_title": _short_title(title),
    }

    filename = template or "{first_author}_{year}_{title}.pdf"
    for token_name, token_value in tokens.items():
        filename = filename.replace("{" + token_name + "}", str(token_value))
    if "{" in filename and "}" in filename:
        # Leftover unrecognized token(s); strip the braces rather than
        # leaving them in the final filename.
        filename = re.sub(r"\{[^{}]*\}", "", filename)

    if not os.path.splitext(filename)[1]:
        filename += ".pdf"

    return sanitize_filename(filename, default="untitled.pdf")


def resolve_duplicate_path(path: str) -> str:
    """Return a non-colliding path, appending " (2)", " (3)", ... if needed.

    Never overwrites an existing file (per spec 5.3/6.2): this function
    only computes the path to use; callers are responsible for actually
    writing to it.

    Args:
        path: The desired destination path.

    Returns:
        ``path`` unchanged if it doesn't exist yet, otherwise the first
        available "{stem} (N){ext}" variant.
    """
    if not os.path.exists(path):
        return path

    base, ext = os.path.splitext(path)
    counter = 2
    while True:
        candidate = f"{base} ({counter}){ext}"
        if not os.path.exists(candidate):
            return candidate
        counter += 1


# --------------------------------------------------------------------------
# Folder organization (PART 6.3): Modes A-F.
# --------------------------------------------------------------------------

_MODE_ALIASES = {
    "a": "flat",
    "flat": "flat",
    "b": "year",
    "year": "year",
    "by_year": "year",
    "c": "topic",
    "topic": "topic",
    "by_topic": "topic",
    "d": "journal",
    "journal": "journal",
    "by_journal": "journal",
    "e": "author",
    "author": "author",
    "by_author": "author",
    "by_first_author": "author",
    "f": "session",
    "session": "session",
    "by_session": "session",
}


def resolve_output_folder(base_dir: str, reference: dict, mode: str, session_id: str = "") -> str:
    """Compute (and create) the output folder for a reference under a
    given organization mode.

    Modes:
      - "flat"   (A): all PDFs directly under ``base_dir``.
      - "year"   (B): ``base_dir/{year}``.
      - "topic"  (C): ``base_dir/{topic}`` -- uses ``reference["topic"]``
                       if present, else "Uncategorized".
      - "journal"(D): ``base_dir/{journal}``.
      - "author" (E): ``base_dir/{first_author}``.
      - "session"(F): ``base_dir/{session_id}``.

    Args:
        base_dir: Root output directory for the project.
        reference: Reference dict (used for year/topic/journal/author).
        mode: One of the mode names/aliases above (case-insensitive).
        session_id: Required for "session" mode; a stable identifier for
            the current download session/run.

    Returns:
        The resolved absolute folder path. The folder is created
        (including parents) if it does not already exist.
    """
    normalized_mode = _MODE_ALIASES.get((mode or "flat").strip().lower(), "flat")

    if normalized_mode == "flat":
        folder = base_dir
    elif normalized_mode == "year":
        year = reference.get("year") or "Unknown_Year"
        folder = os.path.join(base_dir, sanitize_filename(str(year), default="Unknown_Year"))
    elif normalized_mode == "topic":
        topic = reference.get("topic") or "Uncategorized"
        folder = os.path.join(base_dir, sanitize_filename(str(topic), default="Uncategorized"))
    elif normalized_mode == "journal":
        journal = reference.get("journal") or "Unknown_Journal"
        folder = os.path.join(base_dir, sanitize_filename(str(journal), default="Unknown_Journal"))
    elif normalized_mode == "author":
        author = _first_author_surname(reference)
        folder = os.path.join(base_dir, sanitize_filename(author, default="Unknown_Author"))
    elif normalized_mode == "session":
        folder = os.path.join(base_dir, sanitize_filename(session_id or "session", default="session"))
    else:  # pragma: no cover - defensive, _MODE_ALIASES guarantees a known value
        folder = base_dir

    os.makedirs(folder, exist_ok=True)
    return folder
