"""Zenodo provider adapter.

API: https://zenodo.org/api/records
Docs: https://developers.zenodo.org/

Zenodo hosts research outputs (papers, datasets, software, reports).
Files are listed in the ``files`` array of each record with a ``key``
(filename) and a ``links.self`` download URL; we only treat a file as a
usable PDF when its key/type clearly indicates a PDF.
"""

from __future__ import annotations

import logging
from typing import Optional

from app.providers.base import BaseProvider

logger = logging.getLogger("app.providers.zenodo")


class ZenodoProvider(BaseProvider):
    name = "zenodo"
    base_url = "https://zenodo.org/api/records"

    def _parse_hit(self, hit: dict) -> dict:
        metadata = hit.get("metadata") or {}
        title = metadata.get("title")

        creators = metadata.get("creators") or []
        authors = [c.get("name") for c in creators if isinstance(c, dict) and c.get("name")]

        pub_date = metadata.get("publication_date") or ""
        year = int(pub_date[:4]) if pub_date[:4].isdigit() else None

        doi = hit.get("doi") or metadata.get("doi")

        pdf_url = None
        for f in hit.get("files") or []:
            key = (f.get("key") or "").lower()
            file_type = (f.get("type") or "").lower()
            if key.endswith(".pdf") or file_type == "pdf":
                links = f.get("links") or {}
                pdf_url = links.get("self") or links.get("download")
                if pdf_url:
                    break

        license_info = metadata.get("license")
        license_id = None
        if isinstance(license_info, dict):
            license_id = license_info.get("id")
        elif isinstance(license_info, str):
            license_id = license_info

        access_right = (metadata.get("access_right") or "").lower()
        is_oa = access_right == "open" or bool(pdf_url)

        return self.make_result(
            self.name,
            title=title,
            authors=authors,
            year=year,
            doi=doi,
            pdf_url=pdf_url,
            landing_page_url=hit.get("links", {}).get("html") if isinstance(hit.get("links"), dict) else None,
            is_open_access=is_oa,
            version="repository_copy" if pdf_url else "unknown",
            license=license_id,
            confidence=75 if pdf_url else (40 if title else 0),
        )

    async def _search(self, query: str, limit: int = 5) -> list:
        if not query or not query.strip():
            return []
        params = {"q": query, "size": limit}
        try:
            async with self._client() as client:
                resp = await client.get(self.base_url, params=params)
            if resp.status_code == 429:
                logger.warning("Zenodo rate limit reached.")
                return []
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("Zenodo search failed for %r: %s", query, exc)
            return []

        hits = (data.get("hits") or {}).get("hits") or []
        results = []
        for hit in hits:
            try:
                results.append(self._parse_hit(hit))
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("Failed to parse Zenodo hit: %s", exc)
        return results

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        return await self._search(f'title:"{title}"' if title else "")

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        if not doi:
            return None
        results = await self._search(f'doi:"{doi.strip()}"', limit=3)
        if results:
            results[0]["confidence"] = max(results[0]["confidence"], 90)
            return results[0]
        return None
