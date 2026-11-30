"""HAL (Hyper Articles en Ligne) provider adapter.

API: https://api.archives-ouvertes.fr/search/
Docs: https://api.archives-ouvertes.fr/docs

HAL is the French national open archive. Its Solr-based search API
returns author/file fields as flat parallel arrays, and most records
include a direct file URL (``files_s``) when a full text has been
deposited.
"""

from __future__ import annotations

import logging
from typing import Optional

from app.providers.base import BaseProvider

logger = logging.getLogger("app.providers.hal")

_FIELDS = "title_s,authFullName_s,producedDateY_i,doiId_s,uri_s,files_s"


class HalProvider(BaseProvider):
    name = "hal"
    base_url = "https://api.archives-ouvertes.fr/search/"

    def _parse_doc(self, doc: dict) -> dict:
        titles = doc.get("title_s") or []
        title = titles[0] if titles else None

        authors = doc.get("authFullName_s") or []

        year = doc.get("producedDateY_i")

        doi = doc.get("doiId_s")

        files = doc.get("files_s") or []
        pdf_url = None
        for f in files:
            if isinstance(f, str) and f.lower().endswith(".pdf"):
                pdf_url = f
                break
        if not pdf_url and files:
            # HAL file URLs don't always end literally in ".pdf" (some are
            # served through a document-viewer path); take the first file
            # URL as a best-effort repository copy.
            pdf_url = files[0]

        landing_page_url = doc.get("uri_s")

        return self.make_result(
            self.name,
            title=title,
            authors=authors,
            year=int(year) if isinstance(year, (int, str)) and str(year).isdigit() else None,
            doi=doi,
            pdf_url=pdf_url,
            landing_page_url=landing_page_url,
            is_open_access=bool(pdf_url),
            version="repository_copy" if pdf_url else "unknown",
            license=None,
            confidence=72 if pdf_url else (40 if title else 0),
        )

    async def _search(self, query: str, limit: int = 5) -> list:
        if not query or not query.strip():
            return []
        params = {"q": query, "wt": "json", "rows": limit, "fl": _FIELDS}
        try:
            async with self._client() as client:
                resp = await client.get(self.base_url, params=params)
            if resp.status_code == 429:
                logger.warning("HAL rate limit reached.")
                return []
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("HAL search failed for %r: %s", query, exc)
            return []

        docs = (data.get("response") or {}).get("docs") or []
        results = []
        for doc in docs:
            try:
                results.append(self._parse_doc(doc))
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("Failed to parse HAL doc: %s", exc)
        return results

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        if not title or not title.strip():
            return []
        escaped = title.replace('"', "'")
        return await self._search(f'title_t:"{escaped}"')

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        if not doi:
            return None
        results = await self._search(f'doiId_s:"{doi.strip()}"', limit=3)
        if results:
            results[0]["confidence"] = max(results[0]["confidence"], 90)
            return results[0]
        return None
