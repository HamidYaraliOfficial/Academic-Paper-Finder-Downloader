"""arXiv provider adapter.

API: https://export.arxiv.org/api/query (Atom XML response)
Docs: https://info.arxiv.org/help/api/user-manual.html

arXiv papers are always open access and arXiv always hosts a direct PDF
link for every entry, so ``pdf_url`` can be reliably derived from the
entry's ``id`` (abs URL) by swapping ``/abs/`` for ``/pdf/``, which is
arXiv's own documented stable PDF URL convention.
"""

from __future__ import annotations

import logging
import re
from typing import Optional
from xml.etree import ElementTree

from app.providers.base import BaseProvider

logger = logging.getLogger("app.providers.arxiv")

_ATOM_NS = "{http://www.w3.org/2005/Atom}"
_ARXIV_NS = "{http://arxiv.org/schemas/atom}"


class ArxivProvider(BaseProvider):
    name = "arxiv"
    base_url = "https://export.arxiv.org/api/query"

    def _parse_entry(self, entry: ElementTree.Element) -> Optional[dict]:
        title_el = entry.find(f"{_ATOM_NS}title")
        title = (title_el.text or "").strip().replace("\n", " ") if title_el is not None else None
        title = re.sub(r"\s+", " ", title) if title else None

        authors = []
        for author_el in entry.findall(f"{_ATOM_NS}author"):
            name_el = author_el.find(f"{_ATOM_NS}name")
            if name_el is not None and name_el.text:
                authors.append(name_el.text.strip())

        published_el = entry.find(f"{_ATOM_NS}published")
        year = None
        if published_el is not None and published_el.text:
            match = re.match(r"(\d{4})", published_el.text)
            if match:
                year = int(match.group(1))

        id_el = entry.find(f"{_ATOM_NS}id")
        abs_url = id_el.text.strip() if id_el is not None and id_el.text else None
        pdf_url = None
        if abs_url:
            pdf_url = abs_url.replace("/abs/", "/pdf/")

        # Prefer an explicit <link title="pdf"> if present (more robust to
        # future URL-scheme changes than our abs->pdf string swap).
        for link_el in entry.findall(f"{_ATOM_NS}link"):
            if link_el.get("title") == "pdf" and link_el.get("href"):
                pdf_url = link_el.get("href")
                break

        doi_el = entry.find(f"{_ARXIV_NS}doi")
        doi = doi_el.text.strip() if doi_el is not None and doi_el.text else None

        if not (title or abs_url):
            return None

        return self.make_result(
            self.name,
            title=title,
            authors=authors,
            year=year,
            doi=doi,
            pdf_url=pdf_url,
            landing_page_url=abs_url,
            is_open_access=True,
            version="preprint",
            license=None,
            confidence=85 if pdf_url else 0,
        )

    async def _search(self, search_query: str, limit: int = 5) -> list:
        if not search_query:
            return []
        params = {
            "search_query": search_query,
            "start": 0,
            "max_results": limit,
        }
        try:
            async with self._client() as client:
                resp = await client.get(self.base_url, params=params)
            resp.raise_for_status()
            root = ElementTree.fromstring(resp.text)
        except Exception as exc:
            logger.warning("arXiv search failed for %r: %s", search_query, exc)
            return []

        results = []
        for entry in root.findall(f"{_ATOM_NS}entry"):
            try:
                parsed = self._parse_entry(entry)
                if parsed:
                    results.append(parsed)
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("Failed to parse arXiv entry: %s", exc)
        return results

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        if not title or not title.strip():
            return []
        escaped = title.replace('"', "")
        return await self._search(f'ti:"{escaped}"')

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        # arXiv's query syntax has no dedicated DOI field; best-effort full-text
        # search for the DOI string, then verify the match against the
        # entry's own <arxiv:doi> element when present.
        if not doi:
            return None
        results = await self._search(f'all:"{doi.strip()}"', limit=3)
        for result in results:
            if result.get("doi") and result["doi"].lower() == doi.strip().lower():
                result["confidence"] = max(result["confidence"], 90)
                return result
        return results[0] if results else None
