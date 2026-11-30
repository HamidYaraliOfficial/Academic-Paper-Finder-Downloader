"""DOAJ (Directory of Open Access Journals) provider adapter.

API: https://doaj.org/api/search/articles/{urlencoded_query}
Docs: https://doaj.org/api/docs

DOAJ only indexes fully Open Access journal articles, so every result
returned here is, by construction, open access.
"""

from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import quote

from app.providers.base import BaseProvider

logger = logging.getLogger("app.providers.doaj")


def _journal_license_type(bibjson: dict) -> Optional[str]:
    journal = bibjson.get("journal") or {}
    licenses = journal.get("license")
    if isinstance(licenses, list) and licenses and isinstance(licenses[0], dict):
        return licenses[0].get("type")
    return None


class DoajProvider(BaseProvider):
    name = "doaj"
    base_url = "https://doaj.org/api/search/articles"

    def _parse_article(self, article: dict) -> dict:
        bibjson = article.get("bibjson") or {}
        title = bibjson.get("title")

        authors = [a.get("name") for a in bibjson.get("author") or [] if isinstance(a, dict) and a.get("name")]

        year = bibjson.get("year")
        year = int(year) if str(year).isdigit() else None

        journal = (bibjson.get("journal") or {}).get("title")

        doi = None
        for identifier in bibjson.get("identifier") or []:
            if isinstance(identifier, dict) and identifier.get("type", "").lower() == "doi":
                doi = identifier.get("id")
                break

        pdf_url = None
        landing_page_url = None
        for link in bibjson.get("link") or []:
            if not isinstance(link, dict):
                continue
            url = link.get("url")
            if not url:
                continue
            link_type = (link.get("type") or "").lower()
            if link_type == "fulltext":
                landing_page_url = landing_page_url or url
                if url.lower().endswith(".pdf"):
                    pdf_url = url

        return self.make_result(
            self.name,
            title=title,
            authors=authors,
            year=year,
            doi=doi,
            pdf_url=pdf_url,
            landing_page_url=landing_page_url,
            is_open_access=True,
            version="published",
            license=_journal_license_type(bibjson),
            confidence=72 if pdf_url else (50 if title else 0),
        )

    async def _search(self, query: str, limit: int = 5) -> list:
        if not query or not query.strip():
            return []
        url = f"{self.base_url}/{quote(query, safe='')}"
        try:
            async with self._client() as client:
                resp = await client.get(url, params={"pageSize": limit})
            if resp.status_code == 429:
                logger.warning("DOAJ rate limit reached.")
                return []
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("DOAJ search failed for %r: %s", query, exc)
            return []

        results = []
        for article in data.get("results") or []:
            try:
                results.append(self._parse_article(article))
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("Failed to parse DOAJ article: %s", exc)
        return results

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        return await self._search(title)

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        if not doi:
            return None
        results = await self._search(doi.strip(), limit=3)
        for result in results:
            if result.get("doi") and result["doi"].lower() == doi.strip().lower():
                result["confidence"] = max(result["confidence"], 90)
                return result
        return results[0] if results else None
