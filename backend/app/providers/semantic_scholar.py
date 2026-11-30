"""Semantic Scholar provider adapter.

API root: https://api.semanticscholar.org/graph/v1
Docs: https://api.semanticscholar.org/api-docs/graph

- Title search: GET /paper/search?query={title}&fields=...
- DOI lookup:   GET /paper/DOI:{doi}?fields=...

An optional API key (``settings.SEMANTIC_SCHOLAR_API_KEY``) is sent via
the ``x-api-key`` header when configured; the public API works without
one but at a much lower rate limit.
"""

from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import quote

from app.providers.base import BaseProvider, settings

logger = logging.getLogger("app.providers.semantic_scholar")

_FIELDS = "title,year,authors,externalIds,openAccessPdf,venue,publicationTypes"


class SemanticScholarProvider(BaseProvider):
    name = "semantic_scholar"
    base_url = "https://api.semanticscholar.org/graph/v1"

    def _headers(self) -> dict:
        headers = super()._headers()
        api_key = getattr(settings, "SEMANTIC_SCHOLAR_API_KEY", None)
        if api_key:
            headers["x-api-key"] = api_key
        return headers

    def _parse_paper(self, paper: dict) -> dict:
        title = paper.get("title")
        authors = [a.get("name") for a in (paper.get("authors") or []) if a.get("name")]
        year = paper.get("year")
        external_ids = paper.get("externalIds") or {}
        doi = external_ids.get("DOI")

        oa_pdf = paper.get("openAccessPdf") or {}
        pdf_url = oa_pdf.get("url")
        is_oa = bool(pdf_url) or bool(oa_pdf.get("status"))

        return self.make_result(
            self.name,
            title=title,
            authors=authors,
            year=year,
            doi=doi,
            pdf_url=pdf_url,
            landing_page_url=f"https://www.semanticscholar.org/paper/{paper.get('paperId')}" if paper.get("paperId") else None,
            is_open_access=is_oa,
            version="repository_copy" if pdf_url else "unknown",
            license=None,  # Semantic Scholar does not expose a license field for openAccessPdf.
            confidence=80 if pdf_url else (55 if title else 0),
        )

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        if not title or not title.strip():
            return []

        params = {"query": title, "limit": 5, "fields": _FIELDS}
        if year:
            params["year"] = str(int(year))
        url = f"{self.base_url}/paper/search"

        try:
            async with self._client() as client:
                resp = await client.get(url, params=params)
            if resp.status_code == 429:
                logger.warning("Semantic Scholar rate limit reached for title search.")
                return []
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("Semantic Scholar search_by_title failed for %r: %s", title, exc)
            return []

        results = []
        for paper in data.get("data") or []:
            try:
                results.append(self._parse_paper(paper))
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("Failed to parse Semantic Scholar paper: %s", exc)
        return results

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        if not doi:
            return None
        url = f"{self.base_url}/paper/DOI:{quote(doi.strip(), safe='')}"
        params = {"fields": _FIELDS}

        try:
            async with self._client() as client:
                resp = await client.get(url, params=params)
            if resp.status_code == 404:
                return None
            if resp.status_code == 429:
                logger.warning("Semantic Scholar rate limit reached for DOI lookup.")
                return None
            resp.raise_for_status()
            paper = resp.json()
        except Exception as exc:
            logger.warning("Semantic Scholar search_by_doi failed for %r: %s", doi, exc)
            return None

        try:
            result = self._parse_paper(paper)
            result["confidence"] = max(result["confidence"], 90)
            return result
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug("Failed to parse Semantic Scholar DOI response: %s", exc)
            return None
