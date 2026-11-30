"""Security helpers: filename sanitization, URL/SSRF validation, and
optional-credential retrieval preferring the OS keyring.
"""

from __future__ import annotations

import ipaddress
import re
from pathlib import PurePosixPath
from urllib.parse import urlparse

# Characters that are invalid (or risky) across Windows/Linux/macOS filesystems.
_INVALID_FS_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_MULTI_WHITESPACE = re.compile(r"\s+")
MAX_FILENAME_LENGTH = 200  # conservative, leaves room for suffixes/extension


def sanitize_filename(name: str, *, default: str = "untitled", max_length: int = MAX_FILENAME_LENGTH) -> str:
    """Sanitize a string for safe use as a filename.

    - Removes characters invalid on common filesystems.
    - Collapses whitespace.
    - Strips path traversal sequences and path separators.
    - Preserves the file extension (if any) when truncating for length.
    - Falls back to ``default`` if the result would be empty.
    """
    if not name:
        return default

    # Split off extension (only a short, simple suffix is treated as an extension).
    base = name
    ext = ""
    if "." in name:
        candidate_base, candidate_ext = name.rsplit(".", 1)
        if candidate_base and 1 <= len(candidate_ext) <= 10 and re.fullmatch(r"[A-Za-z0-9]+", candidate_ext):
            base, ext = candidate_base, "." + candidate_ext.lower()

    # Remove path traversal / separators from the base name.
    base = base.replace("..", "_")
    base = base.replace("/", "_").replace("\\", "_")

    # Strip invalid filesystem characters.
    base = _INVALID_FS_CHARS.sub("_", base)

    # Normalize whitespace.
    base = _MULTI_WHITESPACE.sub(" ", base).strip()
    base = base.strip(". ")  # trailing dots/spaces are problematic on Windows

    if not base:
        base = default

    # Enforce max length, preserving extension.
    allowed_base_len = max(1, max_length - len(ext))
    if len(base) > allowed_base_len:
        base = base[:allowed_base_len].rstrip("_ .")
        if not base:
            base = default

    return f"{base}{ext}"


def safe_join_within(base_dir: str, relative_path: str) -> str:
    """Resolve ``relative_path`` under ``base_dir``, rejecting path traversal.

    Raises ``ValueError`` if the resolved path would escape ``base_dir``.
    """
    import os

    base_abs = os.path.abspath(base_dir)
    candidate = os.path.abspath(os.path.join(base_abs, relative_path))
    if not (candidate == base_abs or candidate.startswith(base_abs + os.sep)):
        raise ValueError(f"Path traversal detected: {relative_path!r} escapes {base_dir!r}")
    return candidate


# --- URL / SSRF validation -------------------------------------------------

_PRIVATE_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),  # link-local, incl. cloud metadata
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),  # unique local
    ipaddress.ip_network("fe80::/10"),  # link-local v6
]

_ALLOWED_SCHEMES = {"http", "https"}


class UnsafeURLError(ValueError):
    """Raised when a URL fails SSRF / scheme validation."""


def _is_private_host(host: str) -> bool:
    """Return True if ``host`` is a literal IP in a private/internal range."""
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False  # not a literal IP; hostname resolution checked elsewhere
    return any(ip in net for net in _PRIVATE_NETWORKS) or ip.is_loopback or ip.is_link_local or ip.is_private


def validate_external_url(url: str) -> str:
    """Validate that ``url`` is safe to request as an externally-supplied link.

    Rejects:
    - Non-http(s) schemes (e.g. file://, ftp://, data://).
    - Literal private/loopback/link-local IP addresses.
    - Obvious localhost hostnames.

    Note: this performs a best-effort, pre-connection check based on the URL
    text alone. Callers that actually fetch the URL should additionally
    resolve the hostname and re-check the resolved IP before connecting, to
    guard against DNS rebinding.

    Returns the normalized URL on success, raises ``UnsafeURLError`` otherwise.
    """
    if not url or not isinstance(url, str):
        raise UnsafeURLError("URL is empty or not a string")

    parsed = urlparse(url.strip())

    if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
        raise UnsafeURLError(f"Scheme {parsed.scheme!r} is not allowed; only http/https are permitted")

    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise UnsafeURLError("URL has no host")

    if host in {"localhost", "localhost.localdomain", "0.0.0.0", "metadata.google.internal"}:
        raise UnsafeURLError(f"Host {host!r} is not allowed (internal/metadata address)")

    if _is_private_host(host):
        raise UnsafeURLError(f"Host {host!r} resolves to a private/internal network address")

    # Reject suspicious path traversal in the path component too.
    if ".." in PurePosixPath(parsed.path or "/").parts:
        raise UnsafeURLError("URL path contains traversal sequences")

    return url.strip()


def is_safe_external_url(url: str) -> bool:
    """Boolean convenience wrapper around ``validate_external_url``."""
    try:
        validate_external_url(url)
        return True
    except UnsafeURLError:
        return False


# --- Optional API credential retrieval --------------------------------------

def get_credential(key: str, fallback: str = "") -> str:
    """Retrieve an optional credential, preferring the OS keyring when available.

    Lookup order:
    1. OS keyring (service name ``academic-paper-finder``), if the ``keyring``
       package is installed and a value is stored.
    2. ``fallback`` (typically a value read from ``Settings``/environment).

    Never raises if keyring is unavailable or misconfigured; it degrades
    gracefully to the fallback value.
    """
    try:
        import keyring  # type: ignore

        try:
            value = keyring.get_password("academic-paper-finder", key)
            if value:
                return value
        except Exception:
            # Keyring backend unavailable/misconfigured on this platform.
            pass
    except ImportError:
        pass

    return fallback


def set_credential(key: str, value: str) -> bool:
    """Store a credential in the OS keyring if available.

    Returns True if stored successfully, False if keyring is unavailable.
    """
    try:
        import keyring  # type: ignore

        keyring.set_password("academic-paper-finder", key, value)
        return True
    except ImportError:
        return False
    except Exception:
        return False
