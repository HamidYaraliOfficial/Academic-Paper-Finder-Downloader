"""Unpaywall provider adapter.

Unpaywall (https://unpaywall.org) resolves a DOI to its best-known Open
Access location. Per the master spec and Unpaywall's own current API
documentation (https://unpaywall.org/products/api), the title-search
endpoint has been retired -- DOI lookup is the only supported query here.
Title-based discovery should go through OpenAlex instead.

Endpoint: https://api.unpaywall.org/v2/{doi}?email=...
The ``email`` query parameter is REQUIRED by Unpaywall's API terms.
"""

from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import quote

from app.providers.base import BaseProvider, get_contact_email

logger = logging.getLogger("app.providers.unpaywall")

_VERSION_MAP = {
    "publishedVersion": "published",
    "acceptedVersion": "accepted_manuscript",
    "submittedVersion": "preprint",
}


class UnpaywallProvider(BaseProvider):
    name = "unpaywall"
    base_url = "https://api.unpaywall.org/v2"

    def _parse_authors(self, data: dict) -> list:
        authors = []
        for a in data.get("z_authors") or []:
            name = " ".join(filter(None, [a.get("given"), a.get("family")])).strip()
            if name:
                authors.append(name)
        return authors

    def _parse(self, data: dict) -> dict:
        is_oa = bool(data.get("is_oa"))
        best = data.get("best_oa_location") or {}

        pdf_url = best.get("url_for_pdf") or (best.get("url") if best.get("url", "").lower().endswith(".pdf") else None)
        landing_page_url = best.get("url") or best.get("url_for_landing_page")
        license_ = best.get("license")
        raw_version = best.get("version")
        version = _VERSION_MAP.get(raw_version, "repository_copy" if is_oa else "unknown")

        if not pdf_url:
            for loc in data.get("oa_locations") or []:
                if loc and loc.get("url_for_pdf"):
                    pdf_url = loc["url_for_pdf"]
                    license_ = license_ or loc.get("license")
                    raw_version = loc.get("version") or raw_version
                    version = _VERSION_MAP.get(raw_version, version)
                    break

        return self.make_result(
            self.name,
            title=data.get("title"),
            authors=self._parse_authors(data),
            year=data.get("year"),
            doi=data.get("doi"),
            pdf_url=pdf_url,
            landing_page_url=landing_page_url,
            is_open_access=is_oa,
            version=version,
            license=license_,
            confidence=95 if is_oa and pdf_url else (50 if is_oa else 30),
        )

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        # Unpaywall's title-search endpoint is retired. Per spec, title
        # discovery is delegated to OpenAlex; this adapter only supports
        # DOI lookups. Returning [] (not raising) keeps the orchestrator's
        # "never stop on an empty provider result" guarantee intact.
        logger.debug("Unpaywall does not support title search; skipping (use OpenAlex instead).")
        return []

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        if not doi:
            return None
        email = get_contact_email() or "unpaywall@example.com"
        url = f"{self.base_url}/{quote(doi.strip(), safe='')}"

        try:
            async with self._client() as client:
                resp = await client.get(url, params={"email": email})
            if resp.status_code == 404:
                return None
            if resp.status_code == 429:
                logger.warning("Unpaywall rate limit reached.")
                return None
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("Unpaywall search_by_doi failed for %r: %s", doi, exc)
            return None

        try:
            return self._parse(data)
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug("Failed to parse Unpaywall response: %s", exc)
            return None
