"""Abstract base class and shared utilities for academic provider adapters.

Every provider adapter in ``app.providers`` (OpenAlex, Unpaywall, Crossref,
Semantic Scholar, CORE, OpenAIRE, Europe PMC, PubMed Central, arXiv,
Zenodo, DOAJ, DataCite, HAL, ACL Anthology, and CustomProvider) subclasses
``BaseProvider`` and returns results normalized to the common shape:

    {
        "source": str,                # provider name, e.g. "openalex"
        "title": str | None,
        "authors": list[str],
        "year": int | None,
        "doi": str | None,
        "pdf_url": str | None,        # ONLY set when the API actually gave a direct full-text/PDF link
        "landing_page_url": str | None,
        "is_open_access": bool,
        "version": str,               # "published" | "accepted_manuscript" | "preprint" | "repository_copy" | "unknown"
        "license": str | None,
        "confidence": int,            # 0-100, provider's own self-reported match confidence (title similarity etc.)
    }

Design notes
------------
This module (and therefore every adapter importing from it) must keep
working even if ``app.core.config`` / ``app.core.exceptions`` have not
been created yet by the parallel backend-core task -- per the project
contract, adapters are written as if those modules already exist, but
must degrade gracefully (not crash on import) if they don't. We centralize
that fallback logic *here* so every adapter can simply do
``from app.providers.base import settings, NotFoundError, ...``.
"""

from __future__ import annotations

import abc
import logging
from typing import Optional

import httpx

logger = logging.getLogger("app.providers")

# --------------------------------------------------------------------------
# Settings import with graceful fallback.
# --------------------------------------------------------------------------
try:
    from app.core.config import settings  # type: ignore
except Exception:  # pragma: no cover - exercised only before app.core lands
    class _FallbackSettings:
        """Minimal stand-in for app.core.config.settings.

        Used only if the real Settings object cannot be imported yet
        (e.g. during isolated development of this layer). Values mirror
        the sensible defaults described in the master spec.
        """

        UNPAYWALL_EMAIL: str = "unpaywall@example.com"
        CORE_API_KEY: Optional[str] = None
        SEMANTIC_SCHOLAR_API_KEY: Optional[str] = None
        REQUEST_TIMEOUT: int = 30
        RETRY_COUNT: int = 3
        MAX_FILE_SIZE_MB: int = 100
        APP_NAME: str = "Academic Paper Finder & Downloader"
        APP_VERSION: str = "1.0.0"

    settings = _FallbackSettings()  # type: ignore
    logger.warning(
        "app.core.config.settings not importable yet; app.providers.base is using "
        "built-in fallback defaults. This is expected if this layer is being "
        "developed/tested before app.core lands."
    )

# --------------------------------------------------------------------------
# Exceptions import with graceful, name-tolerant fallback.
#
# The exact class names in app.core.exceptions are owned by a parallel task
# and may use slightly different spelling than this module's own canonical
# names (e.g. "APILimitReachedError" vs "ApiLimitReachedError", or
# "TimeoutError_" vs "ProviderTimeoutError"). We resolve each canonical name
# against a list of acceptable aliases so we bind to the REAL shared
# exception class whenever one exists under any expected spelling, and only
# fall back to a local stand-in class for names that truly aren't present.
# --------------------------------------------------------------------------

def _resolve_exception_class(module, canonical_name: str, *aliases: str):
    for name in (canonical_name, *aliases):
        cls = getattr(module, name, None)
        if isinstance(cls, type) and issubclass(cls, BaseException):
            return cls
    return type(canonical_name, (Exception,), {
        "__doc__": f"Local fallback for app.core.exceptions.{canonical_name} "
                    f"(not found under any known alias)."
    })


try:
    from app.core import exceptions as _exc_mod

    NotFoundError = _resolve_exception_class(_exc_mod, "NotFoundError")
    PaywalledError = _resolve_exception_class(_exc_mod, "PaywalledError")
    AccessRestrictedError = _resolve_exception_class(_exc_mod, "AccessRestrictedError")
    NoOpenAccessCopyError = _resolve_exception_class(_exc_mod, "NoOpenAccessCopyError")
    ApiLimitReachedError = _resolve_exception_class(_exc_mod, "ApiLimitReachedError", "APILimitReachedError")
    NetworkError = _resolve_exception_class(_exc_mod, "NetworkError")
    ProviderTimeoutError = _resolve_exception_class(_exc_mod, "ProviderTimeoutError", "TimeoutError_", "TimeoutError")
    InvalidPdfError = _resolve_exception_class(_exc_mod, "InvalidPdfError", "InvalidPDFError")
    CorruptedFileError = _resolve_exception_class(_exc_mod, "CorruptedFileError")
    AmbiguousMatchError = _resolve_exception_class(_exc_mod, "AmbiguousMatchError")
    ProviderUnavailableError = _resolve_exception_class(_exc_mod, "ProviderUnavailableError")
    AuthorizationRequiredError = _resolve_exception_class(_exc_mod, "AuthorizationRequiredError")
    ManualReviewRequiredError = _resolve_exception_class(_exc_mod, "ManualReviewRequiredError")
except Exception:  # pragma: no cover - exercised only before app.core lands

    class NotFoundError(Exception):
        """Raised/used when a reference could not be located by any provider."""

    class PaywalledError(Exception):
        """Raised/used when a publication is known to be paywalled."""

    class AccessRestrictedError(Exception):
        """Raised/used when access to content is restricted (auth/IP/licensing)."""

    class NoOpenAccessCopyError(Exception):
        """Raised/used when no legally open-access copy could be found."""

    class ApiLimitReachedError(Exception):
        """Raised/used when a provider's rate/usage limit has been reached."""

    class NetworkError(Exception):
        """Raised/used for generic network failures talking to a provider."""

    class ProviderTimeoutError(Exception):
        """Raised/used when a request to a provider times out."""

    class InvalidPdfError(Exception):
        """Raised/used when a downloaded file is not a valid PDF."""

    class CorruptedFileError(Exception):
        """Raised/used when a downloaded file appears corrupted/truncated."""

    class AmbiguousMatchError(Exception):
        """Raised/used when multiple plausible candidates cannot be disambiguated."""

    class ProviderUnavailableError(Exception):
        """Raised/used when a provider is temporarily unreachable/down."""

    class AuthorizationRequiredError(Exception):
        """Raised/used when a provider requires credentials that are missing."""

    class ManualReviewRequiredError(Exception):
        """Raised/used when automated processing cannot confidently proceed."""

    logger.warning(
        "app.core.exceptions not importable yet; app.providers.base is using "
        "local fallback exception classes with the same names."
    )


VALID_VERSIONS = (
    "published",
    "accepted_manuscript",
    "preprint",
    "repository_copy",
    "unknown",
)


def get_request_timeout() -> float:
    """Return the configured request timeout (seconds), with a safe default."""
    try:
        return float(getattr(settings, "REQUEST_TIMEOUT", 30))
    except (TypeError, ValueError):
        return 30.0


def get_retry_count() -> int:
    try:
        return int(getattr(settings, "RETRY_COUNT", 3))
    except (TypeError, ValueError):
        return 3


def get_contact_email() -> Optional[str]:
    email = getattr(settings, "UNPAYWALL_EMAIL", None)
    return email or None


def build_user_agent(extra: Optional[str] = None) -> str:
    """Build a descriptive, polite User-Agent header.

    Several providers (Unpaywall, Crossref, OpenAlex) explicitly document
    a "polite pool" convention: including a contact email/mailto in the
    User-Agent (or as a query param) gets requests routed to faster,
    higher-priority infrastructure and makes abuse easier for the
    provider to contact us about rather than silently blocking us.
    """
    app_name = getattr(settings, "APP_NAME", "Academic Paper Finder & Downloader")
    version = getattr(settings, "APP_VERSION", "1.0.0")
    email = get_contact_email()
    ua = f"{app_name}/{version}"
    if extra:
        ua += f" {extra}"
    if email:
        ua += f" (mailto:{email})"
    return ua


def make_result(
    source: str,
    *,
    title: Optional[str] = None,
    authors: Optional[list] = None,
    year: Optional[int] = None,
    doi: Optional[str] = None,
    pdf_url: Optional[str] = None,
    landing_page_url: Optional[str] = None,
    is_open_access: bool = False,
    version: str = "unknown",
    license: Optional[str] = None,  # noqa: A002 - matches spec's field name
    confidence: int = 0,
) -> dict:
    """Build a normalized provider result dict.

    ``pdf_url`` must only be passed when the provider's response actually
    contained a direct full-text/PDF link -- never fabricate one.
    """
    if version not in VALID_VERSIONS:
        version = "unknown"
    return {
        "source": source,
        "title": title.strip() if isinstance(title, str) else title,
        "authors": authors or [],
        "year": year,
        "doi": doi,
        "pdf_url": pdf_url or None,
        "landing_page_url": landing_page_url or None,
        "is_open_access": bool(is_open_access),
        "version": version,
        "license": license,
        "confidence": max(0, min(100, int(confidence))) if confidence is not None else 0,
    }


class BaseProvider(abc.ABC):
    """Common interface implemented by every academic source adapter."""

    #: Short machine-friendly provider name, e.g. "openalex". Must be set by subclasses.
    name: str = "base"
    #: Root API URL for the provider (informational / used by adapters internally).
    base_url: str = ""

    def __init__(self, timeout: Optional[float] = None):
        self.timeout = timeout if timeout is not None else get_request_timeout()

    # -- shared HTTP helpers -------------------------------------------------

    def _headers(self) -> dict:
        return {
            "User-Agent": build_user_agent(),
            "Accept": "application/json",
        }

    def _client(self, **overrides) -> httpx.AsyncClient:
        """Create a new AsyncClient configured for this provider.

        A fresh client per call keeps adapters simple and safe for
        concurrent use from ``asyncio.gather`` in the search orchestrator;
        connection pooling across calls is a possible future optimization
        but correctness/robustness matters more here.
        """
        kwargs = {
            "timeout": self.timeout,
            "headers": self._headers(),
            "follow_redirects": True,
        }
        kwargs.update(overrides)
        return httpx.AsyncClient(**kwargs)

    @staticmethod
    def make_result(source: str, **kwargs) -> dict:
        return make_result(source, **kwargs)

    # -- interface ------------------------------------------------------------

    @abc.abstractmethod
    async def search_by_title(
        self, title: str, authors: Optional[list] = None, year: Optional[int] = None
    ) -> list:
        """Search this provider by article title.

        Must never raise on network/parse failure -- log and return [].
        """
        raise NotImplementedError

    @abc.abstractmethod
    async def search_by_doi(self, doi: str) -> Optional[dict]:
        """Look up a single publication by DOI.

        Must never raise on network/parse failure -- log and return None.
        """
        raise NotImplementedError
