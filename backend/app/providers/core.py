"""CORE provider adapter.

CORE (https://core.ac.uk) aggregates full text from institutional and
subject repositories worldwide. The v3 API requires an API key for
sustained use (free to obtain); requests without a key are rate-limited
very aggressively or rejected, so this adapter degrades gracefully
(returns []) when no key is configured and the API responds with 401/403.

API root: https://api.core.ac.uk/v3
Docs: https://api.core.ac.uk/docs/v3
"""

from __future__ import annotations

import logging
from typing import Optional

from app.providers.base import BaseProvider, settings

logger = logging.getLogger("app.providers.core")


class CoreProvider(BaseProvider):
    name = "core"
    base_url = "https://api.core.ac.uk/v3"

    def _headers(self) -> dict:
        headers = super()._headers()
        api_key = getattr(settings, "CORE_API_KEY", None)
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        return headers

    def _parse_work(self, work: dict) -> dict:
        title = work.get("title")
        authors = []
        for a in work.get("authors") or []:
            if isinstance(a, dict):
                name = a.get("name")
            else:
                name = a
            if name:
                authors.append(name)

        year = work.get("yearPublished") or work.get("publishedDate")
        if isinstance(year, str) and len(year) >= 4:
            year = year[:4]

        doi = work.get("doi")

        pdf_url = work.get("downloadUrl")
        if not pdf_url:
            for candidate in work.get("sourceFulltextUrls") or []:
                if candidate:
                    pdf_url = candidate
                    break

        is_oa = bool(pdf_url)
        landing_page_url = None
        for link in work.get("links") or []:
            if isinstance(link, dict) and link.get("type") == "display":
                landing_page_url = link.get("url")
                break
        landing_page_url = landing_page_url or work.get("sourceFulltextUrls", [None])[0]

        return self.make_result(
            self.name,
            title=title,
            authors=authors,
            year=int(year) if isinstance(year, (str, int)) and str(year).isdigit() else None,
            doi=doi,
            pdf_url=pdf_url,
            landing_page_url=landing_page_url,
            is_open_access=is_oa,
            version="repository_copy" if pdf_url else "unknown",
            license=None,  # CORE's v3 search response does not reliably expose a license field.
            confidence=78 if pdf_url else (45 if title else 0),
        )

    async def _search(self, query: str, limit: int = 5) -> list:
        if not query or not query.strip():
            return []
        url = f"{self.base_url}/search/works/"
        params = {"q": query, "limit": limit}

        try:
            async with self._client() as client:
                resp = await client.get(url, params=params)
            if resp.status_code in (401, 403):
                logger.info("CORE API requires a valid API key (status %s); skipping.", resp.status_code)
                return []
            if resp.status_code == 429:
                logger.warning("CORE API rate limit reached.")
                return []
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("CORE search failed for %r: %s", query, exc)
            return []

        results = []
        for work in data.get("results") or []:
            try:
                results.append(self._parse_work(work))
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("Failed to parse CORE work: %s", exc)
        return results

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        return await self._search(title)

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        if not doi:
            return None
        results = await self._search(f'doi:"{doi.strip()}"', limit=3)
        for result in results:
            if result.get("doi") and result["doi"].lower() == doi.strip().lower():
                result["confidence"] = max(result["confidence"], 90)
                return result
        return results[0] if results else None
