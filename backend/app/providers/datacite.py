"""DataCite provider adapter.

API: https://api.datacite.org/dois
Docs: https://support.datacite.org/docs/api

DataCite DOIs mostly cover datasets, software, and other research
outputs rather than journal articles, but some publishers/repositories
register paper DOIs through DataCite too. DataCite's records sometimes
include a direct content URL, but it's just as often a landing page, so
we only populate ``pdf_url`` when the ``url`` field unambiguously points
at a PDF resource.
"""

from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import quote

from app.providers.base import BaseProvider

logger = logging.getLogger("app.providers.datacite")


class DataCiteProvider(BaseProvider):
    name = "datacite"
    base_url = "https://api.datacite.org/dois"

    def _parse_doi_record(self, record: dict) -> dict:
        attributes = record.get("attributes") or {}

        titles = attributes.get("titles") or []
        title = None
        for t in titles:
            if isinstance(t, dict) and t.get("title"):
                title = t["title"]
                break

        authors = []
        for creator in attributes.get("creators") or []:
            name = creator.get("name") if isinstance(creator, dict) else None
            if name:
                authors.append(name)

        year = attributes.get("publicationYear")
        doi = record.get("id") or attributes.get("doi")

        url = attributes.get("url")
        pdf_url = url if isinstance(url, str) and url.lower().endswith(".pdf") else None

        rights_list = attributes.get("rightsList") or []
        license_ = None
        if rights_list and isinstance(rights_list[0], dict):
            license_ = rights_list[0].get("rightsUri") or rights_list[0].get("rights")

        return self.make_result(
            self.name,
            title=title,
            authors=authors,
            year=int(year) if isinstance(year, (int, str)) and str(year).isdigit() else None,
            doi=doi,
            pdf_url=pdf_url,
            landing_page_url=url,
            is_open_access=bool(pdf_url),
            version="repository_copy" if pdf_url else "unknown",
            license=license_,
            confidence=70 if pdf_url else (35 if title else 0),
        )

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        if not title or not title.strip():
            return []
        params = {"query": title, "page[size]": 5}
        try:
            async with self._client() as client:
                resp = await client.get(self.base_url, params=params)
            if resp.status_code == 429:
                logger.warning("DataCite rate limit reached.")
                return []
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("DataCite search failed for %r: %s", title, exc)
            return []

        results = []
        for record in data.get("data") or []:
            try:
                results.append(self._parse_doi_record(record))
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("Failed to parse DataCite record: %s", exc)
        return results

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        if not doi:
            return None
        url = f"{self.base_url}/{quote(doi.strip(), safe='')}"
        try:
            async with self._client() as client:
                resp = await client.get(url)
            if resp.status_code == 404:
                return None
            if resp.status_code == 429:
                logger.warning("DataCite rate limit reached.")
                return None
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("DataCite search_by_doi failed for %r: %s", doi, exc)
            return None

        record = data.get("data")
        if not record:
            return None
        try:
            result = self._parse_doi_record(record)
            result["confidence"] = max(result["confidence"], 90)
            return result
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug("Failed to parse DataCite DOI response: %s", exc)
            return None
