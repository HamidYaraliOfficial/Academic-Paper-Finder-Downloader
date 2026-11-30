"""Dynamically-configured custom REST API provider.

Lets users add arbitrary academic REST APIs from Settings (PART 3.3 of
the master spec) without writing code. Configuration is a plain dict
(normally persisted via ``app.database.models.Provider.configuration``)
shaped like:

    {
        "base_url": "https://example-repo.org/api",
        "search_endpoint": "/search?q={query}&rows={limit}",
        "doi_endpoint": "/works/{doi}",            # optional
        "method": "GET",                            # GET or POST
        "auth": {
            "type": "header" | "query" | "none",
            "name": "Authorization" | "api_key" | ...,
            "value_template": "Bearer {api_key}",    # "{api_key}" is substituted
            "api_key": "..."                          # the actual secret value
        },
        "timeout": 30,
        "response_mapping": {
            "results_path": "data.items",            # dotted path to the list of results
            "title_field": "title",
            "authors_field": "authors",               # may itself be a list of dicts; "name_field" used then
            "authors_name_field": "name",
            "year_field": "year",
            "doi_field": "doi",
            "pdf_url_field": "pdf_url",
            "landing_page_field": "url",
            "is_oa_field": "is_open_access",
            "license_field": "license"
        }
    }

This keeps every custom source fully declarative and sandboxed behind
the same normalized result contract as the built-in adapters.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.providers.base import BaseProvider, get_request_timeout

logger = logging.getLogger("app.providers.custom")


def _get_path(obj: Any, dotted_path: str) -> Any:
    """Resolve a dotted path like 'data.items' against nested dicts/lists."""
    if not dotted_path:
        return obj
    current = obj
    for part in dotted_path.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list):
            try:
                current = current[int(part)]
            except (ValueError, IndexError):
                return None
        else:
            return None
        if current is None:
            return None
    return current


class CustomProvider(BaseProvider):
    """A provider adapter configured entirely from a user-supplied dict."""

    name = "custom"
    base_url = ""

    def __init__(self, config: dict, timeout: Optional[float] = None):
        super().__init__(timeout=timeout or config.get("timeout") or get_request_timeout())
        self.config = config or {}
        self.name = self.config.get("name", "custom")
        self.base_url = self.config.get("base_url", "")

    def _auth_headers_and_params(self) -> tuple[dict, dict]:
        headers: dict = {}
        params: dict = {}
        auth = self.config.get("auth") or {}
        auth_type = (auth.get("type") or "none").lower()
        if auth_type == "none" or not auth.get("api_key"):
            return headers, params

        value_template = auth.get("value_template", "{api_key}")
        value = value_template.replace("{api_key}", auth.get("api_key", ""))

        if auth_type == "header":
            headers[auth.get("name", "Authorization")] = value
        elif auth_type == "query":
            params[auth.get("name", "api_key")] = value
        return headers, params

    def _map_result(self, item: dict) -> Optional[dict]:
        mapping = self.config.get("response_mapping") or {}
        if not isinstance(item, dict):
            return None

        title = _get_path(item, mapping.get("title_field", "title"))

        authors_raw = _get_path(item, mapping.get("authors_field", "authors")) or []
        authors: list = []
        if isinstance(authors_raw, list):
            name_field = mapping.get("authors_name_field")
            for a in authors_raw:
                if isinstance(a, str):
                    authors.append(a)
                elif isinstance(a, dict) and name_field:
                    name = a.get(name_field)
                    if name:
                        authors.append(name)
        elif isinstance(authors_raw, str):
            authors = [a.strip() for a in authors_raw.split(",") if a.strip()]

        year = _get_path(item, mapping.get("year_field", "year"))
        doi = _get_path(item, mapping.get("doi_field", "doi"))
        pdf_url = _get_path(item, mapping.get("pdf_url_field", "pdf_url"))
        landing_page_url = _get_path(item, mapping.get("landing_page_field", "url"))
        is_oa = bool(_get_path(item, mapping.get("is_oa_field", "is_open_access")) or pdf_url)
        license_ = _get_path(item, mapping.get("license_field", "license"))

        if not (title or doi):
            return None

        return self.make_result(
            self.name,
            title=title,
            authors=authors,
            year=int(year) if isinstance(year, (int, str)) and str(year).isdigit() else None,
            doi=doi,
            pdf_url=pdf_url if isinstance(pdf_url, str) else None,
            landing_page_url=landing_page_url if isinstance(landing_page_url, str) else None,
            is_open_access=is_oa,
            version="repository_copy" if pdf_url else "unknown",
            license=license_ if isinstance(license_, str) else None,
            confidence=65 if pdf_url else (35 if title else 0),
        )

    async def _request(self, endpoint_template: str, substitutions: dict) -> Any:
        if not self.base_url or not endpoint_template:
            return None

        path = endpoint_template
        for key, value in substitutions.items():
            path = path.replace(f"{{{key}}}", str(value))

        url = self.base_url.rstrip("/") + "/" + path.lstrip("/") if not path.startswith("http") else path
        headers, params = self._auth_headers_and_params()
        method = (self.config.get("method") or "GET").upper()

        try:
            async with self._client(headers={**self._headers(), **headers}) as client:
                if method == "POST":
                    resp = await client.post(url, params=params, json=substitutions)
                else:
                    resp = await client.get(url, params=params)
            if resp.status_code == 429:
                logger.warning("Custom provider %s rate limit reached.", self.name)
                return None
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            logger.warning("Custom provider %s request failed for %r: %s", self.name, url, exc)
            return None

    async def search_by_title(self, title: str, authors: Optional[list] = None, year: Optional[int] = None) -> list:
        endpoint = self.config.get("search_endpoint")
        if not endpoint or not title:
            return []
        data = await self._request(endpoint, {"query": title, "limit": 5})
        if data is None:
            return []

        mapping = self.config.get("response_mapping") or {}
        items = _get_path(data, mapping.get("results_path", "")) if mapping.get("results_path") else data
        if not isinstance(items, list):
            return []

        results = []
        for item in items:
            try:
                mapped = self._map_result(item)
                if mapped:
                    results.append(mapped)
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("Custom provider %s failed to map result: %s", self.name, exc)
        return results

    async def search_by_doi(self, doi: str) -> Optional[dict]:
        endpoint = self.config.get("doi_endpoint")
        if not endpoint or not doi:
            return None
        data = await self._request(endpoint, {"doi": doi.strip()})
        if data is None:
            return None
        try:
            result = self._map_result(data)
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug("Custom provider %s failed to map DOI result: %s", self.name, exc)
            return None
        if result:
            result["confidence"] = max(result["confidence"], 85)
        return result
