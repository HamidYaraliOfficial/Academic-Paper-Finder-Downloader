"""Download manager: validated, SSRF-guarded, size-limited PDF downloads
with batch/concurrency orchestration (PART 5 of the spec).

``download_candidate`` performs ONE download end-to-end with full
validation; ``download_reference_batch`` fans that out across many
references with a bounded concurrency semaphore and an optional progress
callback hook (the actual WebSocket broadcasting lives in the backend
API layer being built in parallel -- this module only calls the
callback, it never touches a socket itself).
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import time
from typing import Callable, Optional

import httpx

try:
    from app.core.config import settings
except Exception:  # pragma: no cover - fallback until app.core lands
    class _FallbackSettings:
        REQUEST_TIMEOUT = 30
        RETRY_COUNT = 3
        MAX_FILE_SIZE_MB = 100
        MAX_CONCURRENT_DOWNLOADS = 3
        APP_NAME = "Academic Paper Finder & Downloader"
        APP_VERSION = "1.0.0"
        UNPAYWALL_EMAIL = ""

    settings = _FallbackSettings()  # type: ignore

try:
    from app.core.security import validate_external_url, UnsafeURLError
except Exception:  # pragma: no cover - fallback until app.core lands
    from urllib.parse import urlparse
    import ipaddress

    class UnsafeURLError(ValueError):
        """Raised when a URL fails SSRF / scheme validation (local fallback)."""

    _PRIVATE_NETWORKS = [
        ipaddress.ip_network("127.0.0.0/8"),
        ipaddress.ip_network("10.0.0.0/8"),
        ipaddress.ip_network("172.16.0.0/12"),
        ipaddress.ip_network("192.168.0.0/16"),
        ipaddress.ip_network("169.254.0.0/16"),
        ipaddress.ip_network("::1/128"),
        ipaddress.ip_network("fc00::/7"),
        ipaddress.ip_network("fe80::/10"),
    ]

    def validate_external_url(url: str) -> str:  # type: ignore
        if not url or not isinstance(url, str):
            raise UnsafeURLError("URL is empty or not a string")
        parsed = urlparse(url.strip())
        if parsed.scheme.lower() not in ("http", "https"):
            raise UnsafeURLError(f"Scheme {parsed.scheme!r} not allowed")
        host = (parsed.hostname or "").strip().lower()
        if not host:
            raise UnsafeURLError("URL has no host")
        if host in {"localhost", "0.0.0.0", "metadata.google.internal"}:
            raise UnsafeURLError(f"Host {host!r} not allowed")
        try:
            ip = ipaddress.ip_address(host)
            if any(ip in net for net in _PRIVATE_NETWORKS) or ip.is_private or ip.is_loopback or ip.is_link_local:
                raise UnsafeURLError(f"Host {host!r} is a private/internal address")
        except ValueError:
            pass  # not a literal IP; hostname resolution isn't re-checked in this fallback
        return url.strip()

from app.services.filename_manager import resolve_duplicate_path
from app.services.file_validator import validate_pdf, PDF_MAGIC_BYTES

logger = logging.getLogger("app.services.download_manager")

_HTML_SNIFF_MARKERS = (b"<html", b"<!doctype html", b"<head", b"<body")


def _get_timeout() -> float:
    try:
        return float(getattr(settings, "REQUEST_TIMEOUT", 30))
    except (TypeError, ValueError):
        return 30.0


def _get_retry_count() -> int:
    try:
        return int(getattr(settings, "RETRY_COUNT", 3))
    except (TypeError, ValueError):
        return 3


def _user_agent() -> str:
    app_name = getattr(settings, "APP_NAME", "Academic Paper Finder & Downloader")
    version = getattr(settings, "APP_VERSION", "1.0.0")
    email = getattr(settings, "UNPAYWALL_EMAIL", None)
    ua = f"{app_name}/{version}"
    if email:
        ua += f" (mailto:{email})"
    return ua


def _looks_like_html(chunk: bytes) -> bool:
    lowered = chunk[:512].lower()
    return any(marker in lowered for marker in _HTML_SNIFF_MARKERS)


async def download_candidate(url: str, dest_path: str, max_size_mb: Optional[int] = None, timeout: Optional[int] = None) -> dict:
    """Download, validate, and save a single candidate full-text file.

    Validation pipeline:
      1. SSRF/scheme validation of ``url`` (reject private/internal
         addresses and non-http(s) schemes) -- never follows a link that
         fails this check.
      2. Streamed download with a hard byte-size cap (``max_size_mb``);
         aborts and discards partial data if exceeded.
      3. Content-type / first-bytes sniffing: rejects (and deletes) a
         response that is actually an HTML page (the common access-denied
         / paywall / login-redirect pattern) even if the URL ended in
         ".pdf".
      4. PDF signature check (``%PDF``) and a full PyMuPDF open+page-count
         check via ``app.services.file_validator.validate_pdf``.
      5. SHA-256 checksum of the final file.

    Only a result with ``status == "success"`` represents a file that
    passed every one of these checks.

    Args:
        url: The candidate full-text URL (expected to be a direct PDF
            link; never a login page or a scraped paywalled page).
        dest_path: Where to save the file if validation succeeds. Any
            existing file at this exact path is never overwritten by
            this function -- callers should pre-resolve collisions via
            ``app.services.filename_manager.resolve_duplicate_path``.
        max_size_mb: Maximum allowed download size in megabytes. Defaults
            to ``settings.MAX_FILE_SIZE_MB``.
        timeout: Request timeout in seconds. Defaults to
            ``settings.REQUEST_TIMEOUT``.

    Returns:
        A dict: ``{"status": str, "file_path": str | None, "file_size":
        int | None, "sha256": str | None, "http_status": int | None,
        "error": str | None}``. ``status`` is one of: "success",
        "invalid_url", "network_error", "timeout", "too_large",
        "invalid_pdf", "corrupted_file", "http_error".
    """
    max_size_mb = max_size_mb if max_size_mb is not None else int(getattr(settings, "MAX_FILE_SIZE_MB", 100))
    timeout = timeout if timeout is not None else _get_timeout()
    max_bytes = max_size_mb * 1024 * 1024

    try:
        validated_url = validate_external_url(url)
    except UnsafeURLError as exc:
        logger.warning("Refusing to download unsafe URL %r: %s", url, exc)
        return {"status": "invalid_url", "file_path": None, "file_size": None, "sha256": None, "http_status": None, "error": str(exc)}

    os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)

    tmp_path = dest_path + ".part"
    bytes_written = 0
    hasher = hashlib.sha256()
    first_chunk_checked = False
    http_status = None

    try:
        async with httpx.AsyncClient(
            timeout=timeout,
            headers={"User-Agent": _user_agent(), "Accept": "application/pdf,application/octet-stream,*/*"},
            follow_redirects=True,
            max_redirects=5,
        ) as client:
            async with client.stream("GET", validated_url) as resp:
                http_status = resp.status_code
                if resp.status_code >= 400:
                    return {
                        "status": "http_error",
                        "file_path": None,
                        "file_size": None,
                        "sha256": None,
                        "http_status": http_status,
                        "error": f"HTTP {resp.status_code}",
                    }

                content_type = (resp.headers.get("content-type") or "").lower()

                with open(tmp_path, "wb") as fh:
                    async for chunk in resp.aiter_bytes(chunk_size=65536):
                        if not chunk:
                            continue

                        if not first_chunk_checked:
                            first_chunk_checked = True
                            if "text/html" in content_type or (
                                "pdf" not in content_type and _looks_like_html(chunk)
                            ):
                                fh.close()
                                _safe_remove(tmp_path)
                                return {
                                    "status": "invalid_pdf",
                                    "file_path": None,
                                    "file_size": None,
                                    "sha256": None,
                                    "http_status": http_status,
                                    "error": "Response appears to be an HTML page, not a PDF (likely access-denied/paywall).",
                                }
                            if PDF_MAGIC_BYTES not in chunk[:16] and "pdf" not in content_type:
                                # Not immediately a PDF signature and content-type
                                # doesn't claim PDF either -- still let the full
                                # file validator make the final call below, but
                                # flag early suspicion in logs.
                                logger.debug("First chunk from %s doesn't look like a PDF yet; continuing to validate fully.", validated_url)

                        bytes_written += len(chunk)
                        if bytes_written > max_bytes:
                            fh.close()
                            _safe_remove(tmp_path)
                            return {
                                "status": "too_large",
                                "file_path": None,
                                "file_size": None,
                                "sha256": None,
                                "http_status": http_status,
                                "error": f"Download exceeded max size of {max_size_mb} MB.",
                            }

                        hasher.update(chunk)
                        fh.write(chunk)
    except httpx.TimeoutException as exc:
        _safe_remove(tmp_path)
        logger.warning("Timeout downloading %s: %s", validated_url, exc)
        return {"status": "timeout", "file_path": None, "file_size": None, "sha256": None, "http_status": http_status, "error": str(exc)}
    except httpx.HTTPError as exc:
        _safe_remove(tmp_path)
        logger.warning("Network error downloading %s: %s", validated_url, exc)
        return {"status": "network_error", "file_path": None, "file_size": None, "sha256": None, "http_status": http_status, "error": str(exc)}
    except OSError as exc:
        _safe_remove(tmp_path)
        logger.error("Filesystem error saving download from %s: %s", validated_url, exc)
        return {"status": "network_error", "file_path": None, "file_size": None, "sha256": None, "http_status": http_status, "error": str(exc)}

    if bytes_written == 0:
        _safe_remove(tmp_path)
        return {"status": "network_error", "file_path": None, "file_size": None, "sha256": None, "http_status": http_status, "error": "Empty response body."}

    validation = validate_pdf(tmp_path)
    if not validation["valid"]:
        reason = validation["reason"]
        _safe_remove(tmp_path)
        status = "invalid_pdf" if reason in ("invalid_signature", "html_not_pdf") else "corrupted_file"
        return {
            "status": status,
            "file_path": None,
            "file_size": None,
            "sha256": None,
            "http_status": http_status,
            "error": f"PDF validation failed: {reason}",
        }

    final_path = resolve_duplicate_path(dest_path)
    try:
        os.replace(tmp_path, final_path)
    except OSError as exc:
        _safe_remove(tmp_path)
        logger.error("Failed to finalize downloaded file at %s: %s", final_path, exc)
        return {"status": "network_error", "file_path": None, "file_size": None, "sha256": None, "http_status": http_status, "error": str(exc)}

    return {
        "status": "success",
        "file_path": final_path,
        "file_size": bytes_written,
        "sha256": hasher.hexdigest(),
        "http_status": http_status,
        "error": None,
        "page_count": validation.get("page_count"),
    }


def _safe_remove(path: str) -> None:
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except OSError as exc:  # pragma: no cover - defensive
        logger.debug("Could not remove temp/invalid file %s: %s", path, exc)


async def download_reference_batch(
    references: list,
    project_output_dir: str,
    max_concurrent: Optional[int] = None,
    progress_callback: Optional[Callable[[dict], None]] = None,
) -> list:
    """Download a batch of references concurrently with a bounded semaphore.

    Each reference dict is expected to carry (at minimum) a
    ``selected_download_url`` (the chosen best candidate URL, already
    decided by the matching/ranking stage) and a ``dest_path`` (already
    resolved by the caller via ``filename_manager``). References missing
    either are reported with status "no_candidate" and skipped.

    ``progress_callback``, if provided, is invoked (synchronously) after
    every state change for a reference with an event dict:
    ``{"reference_id": ..., "status": "downloading"|"success"|<failure
    status>, "progress": <0-100 or None>, "result": <download_candidate
    result dict, once finished>}``. This hook exists purely so a calling
    layer (e.g. a WebSocket broadcaster, built elsewhere) can observe
    progress -- this module never opens a socket itself.

    Args:
        references: List of reference dicts (each should include an
            "id"/"reference_id", "selected_download_url", "dest_path").
        project_output_dir: Base output directory (used as a fallback
            destination root if a reference has no explicit dest_path).
        max_concurrent: Maximum simultaneous downloads. Defaults to
            ``settings.MAX_CONCURRENT_DOWNLOADS`` or 3.
        progress_callback: Optional callable invoked with an event dict.

    Returns:
        A list of result dicts, one per input reference, each merging
        the reference's own identifying fields with the
        ``download_candidate`` outcome under a ``download`` key.
    """
    max_concurrent = max_concurrent or int(getattr(settings, "MAX_CONCURRENT_DOWNLOADS", 3))
    semaphore = asyncio.Semaphore(max(1, max_concurrent))
    results: list = []

    def _emit(event: dict) -> None:
        if progress_callback:
            try:
                progress_callback(event)
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning("progress_callback raised: %s", exc)

    async def _process_one(reference: dict) -> dict:
        ref_id = reference.get("id") or reference.get("reference_id")
        url = reference.get("selected_download_url") or reference.get("pdf_url")
        dest_path = reference.get("dest_path") or os.path.join(
            project_output_dir, (reference.get("title") or "untitled") + ".pdf"
        )

        if not url:
            outcome = {"status": "no_candidate", "file_path": None, "file_size": None, "sha256": None, "http_status": None, "error": "No download URL available."}
            _emit({"reference_id": ref_id, "status": "no_candidate", "progress": None, "result": outcome})
            return {**reference, "download": outcome}

        async with semaphore:
            _emit({"reference_id": ref_id, "status": "downloading", "progress": 0, "result": None})
            started = time.monotonic()
            outcome = await download_candidate(url, dest_path)
            elapsed = time.monotonic() - started
            outcome["elapsed_seconds"] = round(elapsed, 2)
            _emit({"reference_id": ref_id, "status": outcome["status"], "progress": 100, "result": outcome})
            return {**reference, "download": outcome}

    tasks = [_process_one(ref) for ref in references]
    gathered = await asyncio.gather(*tasks, return_exceptions=True)

    for reference, outcome in zip(references, gathered):
        if isinstance(outcome, Exception):
            logger.error("Unexpected error downloading reference %r: %s", reference.get("id"), outcome)
            results.append({**reference, "download": {"status": "network_error", "error": str(outcome)}})
        else:
            results.append(outcome)

    return results
