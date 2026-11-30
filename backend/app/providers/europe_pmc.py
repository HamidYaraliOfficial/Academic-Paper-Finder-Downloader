"""Europe PMC provider adapter.

API: https://www.ebi.ac.uk/europepmc/webservices/rest/search
Docs: https://europepmc.org/RestfulWebService

Biomedical literature search with good Open Access full-text coverage
for PMC-indexed content.
"""

from __future__ import annotations

import logging
from typing import Optional

from app.providers.base import BaseProvider

logger = logging.getLogger("app.providers.europe_pmc")


class EuropePmcProvider(BaseProvider):
    name = "europe_pmc"
    base_url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

    def _parse_result(self, result: dict) -> dict:
        title = result.get("title")

        author_string = result.get("authorString") or ""
        authors = [a.strip() for a in author_string.split(",") if a.strip()]

        year = result.get("pubYear")
        doi = result.get("doi")

        journal_info = result.get("journalInfo") or {}
        journal = (journal_info.get("journal") or {}).get("title")

        is_oa = (result.get("isOpenAccess") or "").upper() == "Y"

        pdf_url = None
        landing_page_url = None
        full_text_list = (result.get("fullTextUrlList") or {}).get("fullTextUrl") or []
        for entry in full_text_list:
            if not isinstance(entry, dict):
                continue
            url = entry.get("url")
            if not url:
                continue
            landing_page_url = landing_page_url or url
            doc_style = (entry.get("documentStyle") or "").lower()
            availability = (entry.get("availability") or "").lower()
            if doc_style == "pdf" and "open access" in availability:
                pdf_url = url
                break

        pmcid = result.get("pmcid")
        if not landing_page_url and pmcid:
            landing_page_url = f"https://europepmc.org/article/PMC/{pmcid}"

        return self.make_result(
            self.name,
            title=title,
            authors=authors,
            year=int(year) if year and str(year).isdigit() else None,
            doi=doi,
            pdf_url=pdf_url,
            landing_page_url=landing_page_url,
            is_open_access=is_oa,
            version="published" if (is_oa and pmcid) else ("repository_copy" if pdf_url else "unknown"),
            license=result.get("license"),
            confidence=82 if pdf_url else (50 if title else 0),
        )

    async def _search(self, query: str, limit: int = 5) -> list:
        if not query or not query.strip():
            return []
        params = {
            "query": query,
            "format": "json",
            "resultType": "core",
            "pageSize": limit,
        }
        try:
            async with self._client() as client:
                resp = await client.get(self.base_url, params=params)
            if resp.status_code == 429:
                logger.warning("Europe PMC rate limit reached.")
                return []
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("Europe PMC search failed for %r: %s", query, exc)
            return []

        results = (data.get("resultList") or {}).get("result") or []
        parsed = []
        for result in results:
            try:
                parsed.append(self._parse_result(result))
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("Failed to parse Europe PMC result: %s", exc)
        return parsed

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        query = f'TITLE:"{title}"' if title else ""
        return await self._search(query)

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        if not doi:
            return None
        results = await self._search(f'DOI:"{doi.strip()}"', limit=3)
        if results:
            results[0]["confidence"] = max(results[0]["confidence"], 90)
            return results[0]
        return None
