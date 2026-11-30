"""OpenAlex provider adapter.

OpenAlex (https://openalex.org, API root https://api.openalex.org) is used
as a major discovery engine, especially when a DOI is missing -- it has
very good title search and rich Open-Access location metadata (best_oa_location,
open_access.oa_status, etc).

API docs: https://docs.openalex.org/
"""

from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import quote

from app.providers.base import BaseProvider, get_contact_email

logger = logging.getLogger("app.providers.openalex")

_VERSION_MAP = {
    "publishedVersion": "published",
    "acceptedVersion": "accepted_manuscript",
    "submittedVersion": "preprint",
}


class OpenAlexProvider(BaseProvider):
    name = "openalex"
    base_url = "https://api.openalex.org"

    def _params_with_mailto(self, params: dict) -> dict:
        email = get_contact_email()
        if email:
            params = dict(params)
            params["mailto"] = email
        return params

    def _parse_work(self, work: dict) -> dict:
        title = work.get("title") or work.get("display_name")

        authors = []
        for authorship in work.get("authorships") or []:
            author = (authorship or {}).get("author") or {}
            display_name = author.get("display_name")
            if display_name:
                authors.append(display_name)

        year = work.get("publication_year")

        doi = work.get("doi")
        if doi:
            doi = doi.replace("https://doi.org/", "").strip()

        oa = work.get("open_access") or {}
        is_oa = bool(oa.get("is_oa"))

        best_oa = work.get("best_oa_location") or {}
        pdf_url = best_oa.get("pdf_url")
        landing_page_url = best_oa.get("landing_page_url") or work.get("id")
        license_ = best_oa.get("license")
        raw_version = best_oa.get("version")
        version = _VERSION_MAP.get(raw_version, "repository_copy" if is_oa else "unknown")

        if not pdf_url:
            # Fall back to scanning all locations for a direct pdf_url.
            for loc in work.get("locations") or []:
                if loc and loc.get("pdf_url"):
                    pdf_url = loc["pdf_url"]
                    license_ = license_ or loc.get("license")
                    raw_version = loc.get("version") or raw_version
                    version = _VERSION_MAP.get(raw_version, version)
                    break

        return self.make_result(
            self.name,
            title=title,
            authors=authors,
            year=year,
            doi=doi,
            pdf_url=pdf_url,
            landing_page_url=landing_page_url,
            is_open_access=is_oa,
            version=version,
            license=license_,
            confidence=85 if is_oa and pdf_url else (60 if title else 0),
        )

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        if not title or not title.strip():
            return []

        params = {"search": title, "per_page": 5}
        filters = []
        if year:
            filters.append(f"publication_year:{int(year)}")
        if filters:
            params["filter"] = ",".join(filters)
        params = self._params_with_mailto(params)

        url = f"{self.base_url}/works"
        try:
            async with self._client() as client:
                resp = await client.get(url, params=params)
            if resp.status_code == 429:
                logger.warning("OpenAlex rate limit reached for title search.")
                return []
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("OpenAlex search_by_title failed for %r: %s", title, exc)
            return []

        results = []
        for work in data.get("results") or []:
            try:
                results.append(self._parse_work(work))
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("Failed to parse OpenAlex work: %s", exc)
        return results

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        if not doi:
            return None
        doi_clean = doi.strip()
        url = f"{self.base_url}/works/doi:{quote(doi_clean, safe='')}"
        params = self._params_with_mailto({})

        try:
            async with self._client() as client:
                resp = await client.get(url, params=params)
            if resp.status_code == 404:
                return None
            if resp.status_code == 429:
                logger.warning("OpenAlex rate limit reached for DOI lookup.")
                return None
            resp.raise_for_status()
            work = resp.json()
        except Exception as exc:
            logger.warning("OpenAlex search_by_doi failed for %r: %s", doi, exc)
            return None

        try:
            result = self._parse_work(work)
            result["confidence"] = max(result["confidence"], 95)
            return result
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug("Failed to parse OpenAlex DOI work: %s", exc)
            return None
