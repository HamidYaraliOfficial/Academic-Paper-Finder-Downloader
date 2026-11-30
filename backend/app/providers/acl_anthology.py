"""ACL Anthology provider adapter.

Website: https://aclanthology.org

KNOWN LIMITATION: ACL Anthology does not publish an official JSON/REST
search API. Its on-site search widget is client-side (JavaScript-driven,
backed by a third-party search index) and does not return results in
the raw server-rendered HTML, so a plain HTTP GET of the search page
cannot be reliably parsed for structured results. This adapter is
therefore intentionally "best effort" per the master spec (3.2):

  - ``search_by_doi``: ACL Anthology papers are overwhelmingly registered
    with Crossref DOIs under the ``10.18653/...`` prefix, and the DOI
    suffix after the publisher segment is identical to the Anthology's
    own paper ID, which in turn is a stable, predictable URL
    (``https://aclanthology.org/{anthology_id}/`` and
    ``https://aclanthology.org/{anthology_id}.pdf``). We make a REAL
    request to confirm the page exists and scrape the real HTML
    ``<title>`` for a sanity-check title -- this is reliable because it
    does not depend on the client-side search widget at all.
  - ``search_by_title``: best-effort only. We issue a real GET to the
    Anthology's public search URL and look for any statically-rendered
    paper links/titles in the HTML. In practice this frequently returns
    no results because the matching results are injected by JavaScript
    after page load, which this adapter (an HTTP client, not a browser)
    cannot execute. Callers should rely on Semantic Scholar/OpenAlex/
    Crossref for ACL-indexed papers found by title -- those sources
    typically index the same NLP/ACL venues and can supply the DOI,
    which this adapter can then resolve directly and reliably.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

from app.providers.base import BaseProvider

logger = logging.getLogger("app.providers.acl_anthology")

_ANTHOLOGY_ID_RE = re.compile(r"^10\.18653/v1/(.+)$", re.IGNORECASE)
_TITLE_TAG_RE = re.compile(r"<title>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_SEARCH_RESULT_LINK_RE = re.compile(
    r'<a[^>]+href="(/(?:[\w.\-]+)/?)"[^>]*>\s*([^<]{4,250})\s*</a>', re.IGNORECASE
)


class AclAnthologyProvider(BaseProvider):
    name = "acl_anthology"
    base_url = "https://aclanthology.org"

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        if not doi:
            return None
        match = _ANTHOLOGY_ID_RE.match(doi.strip())
        if not match:
            # Not an ACL Anthology-style DOI; nothing we can resolve reliably.
            return None

        anthology_id = match.group(1).strip("/")
        landing_page_url = f"{self.base_url}/{anthology_id}/"
        pdf_url_candidate = f"{self.base_url}/{anthology_id}.pdf"

        try:
            async with self._client() as client:
                resp = await client.get(landing_page_url)
            if resp.status_code != 200:
                return None
            html = resp.text
        except Exception as exc:
            logger.warning("ACL Anthology landing page check failed for %r: %s", doi, exc)
            return None

        title = None
        title_match = _TITLE_TAG_RE.search(html)
        if title_match:
            title = title_match.group(1).strip()
            # ACL Anthology page titles are formatted "Paper Title - ACL Anthology".
            title = re.sub(r"\s*-\s*ACL Anthology\s*$", "", title).strip()

        # Confirm the PDF actually exists before claiming a pdf_url (never fabricate one).
        pdf_url = None
        try:
            async with self._client() as client:
                head_resp = await client.head(pdf_url_candidate)
            if head_resp.status_code == 200:
                pdf_url = pdf_url_candidate
        except Exception as exc:
            logger.debug("ACL Anthology PDF existence check failed for %r: %s", pdf_url_candidate, exc)

        return self.make_result(
            self.name,
            title=title,
            authors=[],
            year=None,
            doi=doi.strip(),
            pdf_url=pdf_url,
            landing_page_url=landing_page_url,
            is_open_access=bool(pdf_url),
            version="published",
            license=None,
            confidence=90 if pdf_url else (60 if title else 0),
        )

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        if not title or not title.strip():
            return []

        try:
            async with self._client() as client:
                resp = await client.get(f"{self.base_url}/search/", params={"q": title})
            if resp.status_code != 200:
                return []
            html = resp.text
        except Exception as exc:
            logger.warning("ACL Anthology search request failed for %r: %s", title, exc)
            return []

        # Best-effort static scrape -- see module docstring for why this
        # often yields nothing (the real results are rendered client-side).
        results = []
        for href, text in _SEARCH_RESULT_LINK_RE.findall(html):
            text_clean = text.strip()
            if len(text_clean) < 8:
                continue
            if title.lower()[:15] not in text_clean.lower():
                continue
            results.append(
                self.make_result(
                    self.name,
                    title=text_clean,
                    authors=[],
                    year=None,
                    doi=None,
                    pdf_url=None,
                    landing_page_url=f"{self.base_url}{href}",
                    is_open_access=True,
                    version="published",
                    license=None,
                    confidence=35,
                )
            )
        if not results:
            logger.debug(
                "ACL Anthology title search returned no statically-parseable results for %r "
                "(expected -- see module docstring).",
                title,
            )
        return results[:5]
