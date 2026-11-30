"""Crossref provider adapter.

Crossref (https://www.crossref.org, API root https://api.crossref.org) is
used primarily for metadata/DOI resolution and bibliographic validation --
per the master spec it is explicitly NOT treated as a general PDF
repository, so this adapter never sets ``pdf_url`` even when a Crossref
"link" entry happens to advertise a content-type of application/pdf
(that link is frequently paywalled/publisher-gated and we cannot verify
open access from Crossref metadata alone).
"""

from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import quote

from app.providers.base import BaseProvider, get_contact_email

logger = logging.getLogger("app.providers.crossref")


class CrossrefProvider(BaseProvider):
    name = "crossref"
    base_url = "https://api.crossref.org"

    def _mailto_params(self, params: dict) -> dict:
        email = get_contact_email()
        if email:
            params = dict(params)
            params["mailto"] = email
        return params

    def _parse_item(self, item: dict) -> dict:
        titles = item.get("title") or []
        title = titles[0] if titles else None

        authors = []
        for a in item.get("author") or []:
            name = " ".join(filter(None, [a.get("given"), a.get("family")])).strip()
            if name:
                authors.append(name)

        year = None
        for date_field in ("published-print", "published-online", "issued", "created"):
            parts = (item.get(date_field) or {}).get("date-parts")
            if parts and parts[0]:
                year = parts[0][0]
                break

        container = item.get("container-title") or []
        journal = container[0] if container else None

        doi = item.get("DOI")
        landing_page_url = item.get("URL")

        return self.make_result(
            self.name,
            title=title,
            authors=authors,
            year=year,
            doi=doi,
            pdf_url=None,  # Crossref: metadata/DOI resolution only, never a verified OA PDF source.
            landing_page_url=landing_page_url,
            is_open_access=False,
            version="unknown",
            license=(item.get("license") or [{}])[0].get("URL") if item.get("license") else None,
            confidence=55 if title else 0,
        )

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        if not title or not title.strip():
            return []

        params = self._mailto_params({"query.bibliographic": title, "rows": 5})
        url = f"{self.base_url}/works"

        try:
            async with self._client() as client:
                resp = await client.get(url, params=params)
            if resp.status_code == 429:
                logger.warning("Crossref rate limit reached for title search.")
                return []
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("Crossref search_by_title failed for %r: %s", title, exc)
            return []

        items = (data.get("message") or {}).get("items") or []
        results = []
        for item in items:
            try:
                results.append(self._parse_item(item))
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("Failed to parse Crossref item: %s", exc)
        return results

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        if not doi:
            return None
        url = f"{self.base_url}/works/{quote(doi.strip(), safe='')}"
        params = self._mailto_params({})

        try:
            async with self._client() as client:
                resp = await client.get(url, params=params)
            if resp.status_code == 404:
                return None
            if resp.status_code == 429:
                logger.warning("Crossref rate limit reached for DOI lookup.")
                return None
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("Crossref search_by_doi failed for %r: %s", doi, exc)
            return None

        item = (data or {}).get("message")
        if not item:
            return None

        try:
            result = self._parse_item(item)
            result["confidence"] = max(result["confidence"], 95)
            return result
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug("Failed to parse Crossref DOI response: %s", exc)
            return None
