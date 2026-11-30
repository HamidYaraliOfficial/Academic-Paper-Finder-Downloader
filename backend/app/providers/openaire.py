"""OpenAIRE provider adapter.

Uses the OpenAIRE legacy "Search Publications" REST API:
    https://api.openaire.eu/search/publications

This API returns a deeply-nested JSON structure (a JSON-ified version of
the underlying XML records), so parsing is best-effort and defensively
coded -- OpenAIRE's response shape has historically been one of the more
complex/variable ones among the providers in this module. Known
limitation: not every record includes a usable full-text URL even when
Open Access, and field nesting can vary by result type.
"""

from __future__ import annotations

import logging
from typing import Optional

from app.providers.base import BaseProvider

logger = logging.getLogger("app.providers.openaire")


def _first(value):
    """OpenAIRE's JSON frequently uses either a bare dict or a list of
    dicts for repeatable fields; normalize to a single dict or None."""
    if isinstance(value, list):
        return value[0] if value else None
    return value


def _text(value):
    """Extract the '$' text payload OpenAIRE uses for XML-derived leaf nodes."""
    if isinstance(value, dict):
        return value.get("$")
    if isinstance(value, str):
        return value
    return None


class OpenAireProvider(BaseProvider):
    name = "openaire"
    base_url = "https://api.openaire.eu/search/publications"

    def _parse_result(self, result: dict) -> Optional[dict]:
        try:
            metadata = (
                result.get("metadata", {})
                .get("oaf:entity", {})
                .get("oaf:result", {})
            )
        except AttributeError:
            return None
        if not metadata:
            return None

        title = _text(_first(metadata.get("title")))

        creators = metadata.get("creator") or []
        if isinstance(creators, dict):
            creators = [creators]
        authors = [t for t in (_text(c) for c in creators) if t]

        year = None
        date_text = _text(metadata.get("dateofacceptance"))
        if date_text and len(date_text) >= 4:
            year = date_text[:4]

        doi = None
        pids = metadata.get("pid") or []
        if isinstance(pids, dict):
            pids = [pids]
        for pid in pids:
            if isinstance(pid, dict) and pid.get("@classid", "").lower() == "doi":
                doi = _text(pid)
                break

        best_access_right = _text(_first(metadata.get("bestaccessright"))) or ""
        is_oa = "open" in best_access_right.lower()

        pdf_url = None
        landing_page_url = None
        children = metadata.get("children") or {}
        instances = children.get("instance") or []
        if isinstance(instances, dict):
            instances = [instances]
        for instance in instances:
            webresource = (instance or {}).get("webresource") or {}
            url = _text(webresource.get("url")) if isinstance(webresource, dict) else None
            if not url and isinstance(webresource, list) and webresource:
                url = _text(webresource[0].get("url"))
            if url:
                landing_page_url = landing_page_url or url
                if url.lower().endswith(".pdf"):
                    pdf_url = url
                    break

        return self.make_result(
            self.name,
            title=title,
            authors=authors,
            year=int(year) if year and year.isdigit() else None,
            doi=doi,
            pdf_url=pdf_url,
            landing_page_url=landing_page_url,
            is_open_access=is_oa,
            version="repository_copy" if pdf_url else "unknown",
            license=None,
            confidence=70 if pdf_url else (40 if title else 0),
        )

    async def _search(self, params: dict) -> list:
        params = {**params, "format": "json"}
        try:
            async with self._client() as client:
                resp = await client.get(self.base_url, params=params)
            if resp.status_code == 429:
                logger.warning("OpenAIRE rate limit reached.")
                return []
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("OpenAIRE search failed for params %r: %s", params, exc)
            return []

        try:
            results_block = (
                (data.get("response") or {}).get("results") or {}
            ).get("result") or []
        except AttributeError:
            return []
        if isinstance(results_block, dict):
            results_block = [results_block]

        parsed = []
        for result in results_block:
            try:
                normalized = self._parse_result(result)
                if normalized:
                    parsed.append(normalized)
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("Failed to parse OpenAIRE result: %s", exc)
        return parsed

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        if not title or not title.strip():
            return []
        return await self._search({"title": title, "size": 5})

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        if not doi:
            return None
        results = await self._search({"doi": doi.strip(), "size": 3})
        if results:
            results[0]["confidence"] = max(results[0]["confidence"], 85)
            return results[0]
        return None
