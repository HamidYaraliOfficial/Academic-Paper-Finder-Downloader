"""PubMed Central (PMC) provider adapter, via NCBI E-utilities.

Website: https://pmc.ncbi.nlm.nih.gov
E-utilities root: https://eutils.ncbi.nlm.nih.gov/entrez/eutils/

Strategy:
  1. ``esearch.fcgi`` (db=pmc) to find candidate PMC IDs for a title/DOI query.
  2. ``esummary.fcgi`` (db=pmc) to retrieve basic metadata (title, authors, year)
     for those IDs.
  3. The official Open Access full-text retrieval service
     (``/pmc/utils/oa/oa.fcgi?id=PMC{id}``) to check OA availability and get a
     full-text link, when the article is in the PMC OA subset.

Known limitation: the OA service primarily returns links to tar.gz
package archives or FTP locations rather than a direct HTTPS PDF URL in
many cases. We only populate ``pdf_url`` when an http(s) link whose
``format`` is explicitly "pdf" is present; otherwise we leave it unset
and surface the landing page instead, consistent with "never fabricate a
pdf_url" from the engineering rules.
"""

from __future__ import annotations

import logging
import re
from typing import Optional
from xml.etree import ElementTree

from app.providers.base import BaseProvider

logger = logging.getLogger("app.providers.pubmed_central")

_EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
_OA_SERVICE = "https://www.ncbi.nlm.nih.gov/pmc/utils/oa/oa.fcgi"


class PubMedCentralProvider(BaseProvider):
    name = "pubmed_central"
    base_url = _EUTILS_BASE

    async def _esearch(self, term: str, limit: int = 5) -> list:
        params = {
            "db": "pmc",
            "term": term,
            "retmode": "json",
            "retmax": limit,
        }
        try:
            async with self._client() as client:
                resp = await client.get(f"{_EUTILS_BASE}/esearch.fcgi", params=params)
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("PMC esearch failed for %r: %s", term, exc)
            return []
        return (data.get("esearchresult") or {}).get("idlist") or []

    async def _esummary(self, pmc_ids: list) -> dict:
        if not pmc_ids:
            return {}
        params = {"db": "pmc", "id": ",".join(pmc_ids), "retmode": "json"}
        try:
            async with self._client() as client:
                resp = await client.get(f"{_EUTILS_BASE}/esummary.fcgi", params=params)
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("PMC esummary failed for ids %r: %s", pmc_ids, exc)
            return {}
        return data.get("result") or {}

    async def _check_oa(self, pmc_id: str) -> tuple:
        """Returns (pdf_url_or_None, is_open_access)."""
        try:
            async with self._client() as client:
                resp = await client.get(_OA_SERVICE, params={"id": f"PMC{pmc_id}"})
            if resp.status_code != 200:
                return None, False
            root = ElementTree.fromstring(resp.text)
        except Exception as exc:
            logger.debug("PMC OA service check failed for PMC%s: %s", pmc_id, exc)
            return None, False

        record = root.find(".//record")
        if record is None:
            return None, False

        pdf_url = None
        for link in record.findall("link"):
            fmt = (link.get("format") or "").lower()
            href = link.get("href") or ""
            if fmt == "pdf" and href.lower().startswith("http"):
                pdf_url = href
                break
        return pdf_url, True

    def _parse_summary(self, pmc_id: str, doc: dict) -> dict:
        title = doc.get("title")
        authors = [a.get("name") for a in doc.get("authors") or [] if a.get("name")]
        pub_date = doc.get("pubdate") or ""
        year_match = re.search(r"\d{4}", pub_date)
        year = int(year_match.group()) if year_match else None

        doi = None
        for article_id in doc.get("articleids") or []:
            if isinstance(article_id, dict) and article_id.get("idtype") == "doi":
                doi = article_id.get("value")
                break

        landing_page_url = f"https://www.ncbi.nlm.nih.gov/pmc/articles/PMC{pmc_id}/"

        return self.make_result(
            self.name,
            title=title,
            authors=authors,
            year=year,
            doi=doi,
            pdf_url=None,  # filled in by caller after OA check
            landing_page_url=landing_page_url,
            is_open_access=False,  # filled in by caller after OA check
            version="published",
            license=None,
            confidence=60 if title else 0,
        )

    async def _search(self, term: str, limit: int = 5) -> list:
        pmc_ids = await self._esearch(term, limit=limit)
        if not pmc_ids:
            return []
        summaries = await self._esummary(pmc_ids)

        results = []
        for pmc_id in pmc_ids:
            doc = summaries.get(pmc_id)
            if not doc:
                continue
            try:
                result = self._parse_summary(pmc_id, doc)
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("Failed to parse PMC summary for %s: %s", pmc_id, exc)
                continue
            pdf_url, is_oa = await self._check_oa(pmc_id)
            result["pdf_url"] = pdf_url
            result["is_open_access"] = is_oa
            if pdf_url:
                result["confidence"] = max(result["confidence"], 80)
            results.append(result)
        return results

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        if not title or not title.strip():
            return []
        term = f"{title}[Title]"
        if year:
            term += f" AND {int(year)}[pdat]"
        return await self._search(term)

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        if not doi:
            return None
        results = await self._search(f"{doi.strip()}[doi]", limit=3)
        if results:
            results[0]["confidence"] = max(results[0]["confidence"], 90)
            return results[0]
        return None
