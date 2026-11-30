"""DOI normalization and resolution against Crossref / OpenAlex.

This module provides the lower-level "resolve a single DOI to metadata"
primitive used by the matching engine and search orchestrator. It is
intentionally independent of the provider adapter classes in
``app.providers`` (which have a richer normalized-result contract geared
toward full-text discovery) -- this module focuses specifically on DOI
normalization + authoritative metadata resolution.
"""

from __future__ import annotations

import logging
import re
from typing import Optional
from urllib.parse import quote

import httpx

try:
    from app.core.config import settings
except Exception:  # pragma: no cover - fallback until app.core lands
    class _FallbackSettings:
        UNPAYWALL_EMAIL = ""
        REQUEST_TIMEOUT = 30
        APP_NAME = "Academic Paper Finder & Downloader"
        APP_VERSION = "1.0.0"

    settings = _FallbackSettings()  # type: ignore

logger = logging.getLogger("app.services.doi_resolver")

# Matches a bare DOI (10.NNNN(.NNNN)*/suffix), used both to validate and to
# extract a DOI out of a messier string such as a URL or citation text.
DOI_REGEX = re.compile(r"10\.\d{4,9}/[^\s\"'<>]+", re.IGNORECASE)

_DOI_PREFIXES_TO_STRIP = (
    "https://doi.org/",
    "http://doi.org/",
    "https://dx.doi.org/",
    "http://dx.doi.org/",
    "doi:",
    "DOI:",
)


def normalize_doi(raw: str) -> str:
    """Normalize a DOI string: strip URL/scheme prefixes, whitespace, and
    trailing punctuation commonly picked up from citation text.

    Args:
        raw: A raw DOI string, possibly prefixed with a URL/scheme, or
            embedded in surrounding text.

    Returns:
        The normalized bare DOI (e.g. ``10.1145/2486001.2486019``), or an
        empty string if no DOI-like pattern could be found.
    """
    if not raw:
        return ""

    text = raw.strip()
    for prefix in _DOI_PREFIXES_TO_STRIP:
        if text.lower().startswith(prefix.lower()):
            text = text[len(prefix):]
            break

    text = text.strip().strip(".,;:)]}>\"'")

    match = DOI_REGEX.search(text)
    if not match:
        return ""

    doi = match.group(0).strip().strip(".,;:)]}>\"'")
    return doi.lower()


def _timeout() -> float:
    try:
        return float(getattr(settings, "REQUEST_TIMEOUT", 30))
    except (TypeError, ValueError):
        return 30.0


def _user_agent() -> str:
    app_name = getattr(settings, "APP_NAME", "Academic Paper Finder & Downloader")
    version = getattr(settings, "APP_VERSION", "1.0.0")
    email = getattr(settings, "UNPAYWALL_EMAIL", None)
    ua = f"{app_name}/{version}"
    if email:
        ua += f" (mailto:{email})"
    return ua


async def _resolve_via_crossref(doi: str) -> Optional[dict]:
    url = f"https://api.crossref.org/works/{quote(doi, safe='')}"
    params = {}
    email = getattr(settings, "UNPAYWALL_EMAIL", None)
    if email:
        params["mailto"] = email

    try:
        async with httpx.AsyncClient(timeout=_timeout(), headers={"User-Agent": _user_agent()}) as client:
            resp = await client.get(url, params=params)
        if resp.status_code != 200:
            return None
        message = (resp.json() or {}).get("message")
    except Exception as exc:
        logger.debug("Crossref DOI resolution failed for %s: %s", doi, exc)
        return None

    if not message:
        return None

    titles = message.get("title") or []
    authors = []
    for a in message.get("author") or []:
        name = " ".join(filter(None, [a.get("given"), a.get("family")])).strip()
        if name:
            authors.append(name)

    year = None
    for date_field in ("published-print", "published-online", "issued"):
        parts = (message.get(date_field) or {}).get("date-parts")
        if parts and parts[0]:
            year = parts[0][0]
            break

    container = message.get("container-title") or []

    return {
        "doi": message.get("DOI") or doi,
        "title": titles[0] if titles else None,
        "authors": authors,
        "year": year,
        "journal": container[0] if container else None,
        "publisher": message.get("publisher"),
        "source": "crossref",
    }


async def _resolve_via_openalex(doi: str) -> Optional[dict]:
    url = f"https://api.openalex.org/works/doi:{quote(doi, safe='')}"
    params = {}
    email = getattr(settings, "UNPAYWALL_EMAIL", None)
    if email:
        params["mailto"] = email

    try:
        async with httpx.AsyncClient(timeout=_timeout(), headers={"User-Agent": _user_agent()}) as client:
            resp = await client.get(url, params=params)
        if resp.status_code != 200:
            return None
        work = resp.json()
    except Exception as exc:
        logger.debug("OpenAlex DOI resolution failed for %s: %s", doi, exc)
        return None

    if not work:
        return None

    authors = []
    for authorship in work.get("authorships") or []:
        name = ((authorship or {}).get("author") or {}).get("display_name")
        if name:
            authors.append(name)

    primary_location = work.get("primary_location") or {}
    journal = (primary_location.get("source") or {}).get("display_name")

    doi_clean = (work.get("doi") or doi).replace("https://doi.org/", "")

    return {
        "doi": doi_clean,
        "title": work.get("title") or work.get("display_name"),
        "authors": authors,
        "year": work.get("publication_year"),
        "journal": journal,
        "publisher": (primary_location.get("source") or {}).get("host_organization_name"),
        "source": "openalex",
    }


async def resolve_doi(doi: str) -> Optional[dict]:
    """Resolve a DOI to normalized bibliographic metadata.

    Tries Crossref first (the canonical DOI registration agency metadata
    source for the vast majority of scholarly DOIs), then falls back to
    OpenAlex if Crossref has no record (e.g. DataCite-registered DOIs that
    OpenAlex has still indexed via other means).

    Args:
        doi: A DOI, in any common representation (URL-prefixed, "doi:"
            prefixed, or bare).

    Returns:
        A dict with keys: title, authors (list[str]), year, journal,
        publisher, doi, source -- or ``None`` if the DOI could not be
        resolved by either service.
    """
    normalized = normalize_doi(doi)
    if not normalized:
        logger.info("Could not extract a valid DOI from %r", doi)
        return None

    result = await _resolve_via_crossref(normalized)
    if result and result.get("title"):
        return result

    result = await _resolve_via_openalex(normalized)
    if result and result.get("title"):
        return result

    return None
