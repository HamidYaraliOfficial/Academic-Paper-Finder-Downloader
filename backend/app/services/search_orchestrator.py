"""Multi-source search orchestration (PART 5.1 of the master spec).

Queries every enabled provider CONCURRENTLY for a given reference and
merges/ranks the results. Explicit acceptance criterion: a provider
failing or returning no result must never stop the overall search --
every provider is awaited independently via ``asyncio.gather`` with
``return_exceptions=True``, so one slow/broken/empty provider can never
block or short-circuit the others.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

from app.providers import PROVIDER_REGISTRY, DEFAULT_ENABLED_PROVIDERS
from app.services.matching_engine import compute_match_confidence

logger = logging.getLogger("app.services.search_orchestrator")


def _rank_key(result: dict) -> tuple:
    """Sort key for ranking merged results: best Open Access + highest
    matching confidence first.

    Primary: is_open_access (True first).
    Secondary: has a usable pdf_url (True first) -- OA status alone
        doesn't guarantee we can actually fetch something.
    Tertiary: matching confidence, descending.
    Quaternary: provider's own self-reported confidence, descending (tie-break).
    """
    return (
        0 if result.get("is_open_access") else 1,
        0 if result.get("pdf_url") else 1,
        -int(result.get("match_confidence", 0)),
        -int(result.get("confidence", 0)),
    )


async def _query_one_provider(provider_name: str, reference: dict) -> list:
    """Query a single provider by DOI (if available) and/or title, never
    raising -- any failure is logged and results in an empty list for
    that provider so the orchestrator's "never stop on one empty/failed
    provider" guarantee holds."""
    provider_cls = PROVIDER_REGISTRY.get(provider_name)
    if provider_cls is None:
        logger.warning("Unknown provider %r requested; skipping.", provider_name)
        return []

    try:
        provider = provider_cls()
    except Exception as exc:
        logger.warning("Failed to instantiate provider %r: %s", provider_name, exc)
        return []

    results: list = []
    doi = reference.get("doi")
    title = reference.get("title")

    try:
        if doi:
            doi_result = await provider.search_by_doi(doi)
            if doi_result:
                results.append(doi_result)
    except Exception as exc:
        logger.warning("Provider %r search_by_doi failed: %s", provider_name, exc)

    try:
        if title:
            title_results = await provider.search_by_title(
                title, authors=reference.get("authors"), year=reference.get("year")
            )
            if title_results:
                results.extend(title_results)
    except Exception as exc:
        logger.warning("Provider %r search_by_title failed: %s", provider_name, exc)

    if not results:
        logger.debug("Provider %r returned no results for reference %r.", provider_name, title or doi)

    return results


def _deduplicate(results: list) -> list:
    """Collapse obviously-duplicate results (same provider + same DOI,
    or same provider + same pdf_url) while preserving order."""
    seen = set()
    deduped = []
    for r in results:
        key = (r.get("source"), r.get("doi") or r.get("pdf_url") or r.get("landing_page_url") or r.get("title"))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(r)
    return deduped


async def search_reference(reference: dict, enabled_providers: Optional[list] = None) -> list:
    """Search all enabled providers concurrently for a reference and
    return a ranked, merged list of candidate results.

    Args:
        reference: A normalized reference dict (as produced by
            ``app.services.reference_extractor``). Expected optional
            keys: title, authors, year, journal, doi.
        enabled_providers: Explicit subset of provider names to query.
            Defaults to every registered provider.

    Returns:
        A list of normalized provider-result dicts (see
        ``app.providers.base.make_result``), each additionally carrying a
        ``match_confidence`` key (0-100, from
        ``app.services.matching_engine.compute_match_confidence``),
        ranked best-first: Open Access + highest match confidence wins.
        Never raises -- an empty list means no provider found anything,
        not that the search itself failed.
    """
    if not reference or not (reference.get("title") or reference.get("doi")):
        logger.info("search_reference called with no title/doi to search on; returning [].")
        return []

    provider_names = enabled_providers or DEFAULT_ENABLED_PROVIDERS

    tasks = [_query_one_provider(name, reference) for name in provider_names]
    # return_exceptions=True: a provider task raising is captured here rather
    # than propagating and cancelling sibling tasks -- this is the concrete
    # mechanism behind "do not stop after the first provider fails or is empty".
    gathered = await asyncio.gather(*tasks, return_exceptions=True)

    all_results: list = []
    for provider_name, outcome in zip(provider_names, gathered):
        if isinstance(outcome, Exception):
            logger.warning("Provider %r raised during search: %s", provider_name, outcome)
            continue
        all_results.extend(outcome or [])

    for result in all_results:
        try:
            result["match_confidence"] = compute_match_confidence(reference, result)
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug("Failed to score match confidence for a result: %s", exc)
            result["match_confidence"] = 0

    deduped = _deduplicate(all_results)
    deduped.sort(key=_rank_key)
    return deduped
