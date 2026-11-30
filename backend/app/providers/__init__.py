"""Providers package.

Each module implements ``BaseProvider`` for a specific academic source.
``PROVIDER_REGISTRY`` maps a stable provider name (matching
``app.database.models.Provider.name`` once persisted) to its adapter
class, so services (notably ``app.services.search_orchestrator``) can
look providers up dynamically / instantiate only the enabled ones.
"""

from app.providers.base import BaseProvider
from app.providers.openalex import OpenAlexProvider
from app.providers.unpaywall import UnpaywallProvider
from app.providers.crossref import CrossrefProvider
from app.providers.semantic_scholar import SemanticScholarProvider
from app.providers.core import CoreProvider
from app.providers.openaire import OpenAireProvider
from app.providers.europe_pmc import EuropePmcProvider
from app.providers.pubmed_central import PubMedCentralProvider
from app.providers.arxiv import ArxivProvider
from app.providers.zenodo import ZenodoProvider
from app.providers.doaj import DoajProvider
from app.providers.datacite import DataCiteProvider
from app.providers.hal import HalProvider
from app.providers.acl_anthology import AclAnthologyProvider
from app.providers.custom_provider import CustomProvider

PROVIDER_REGISTRY: dict[str, type[BaseProvider]] = {
    "openalex": OpenAlexProvider,
    "unpaywall": UnpaywallProvider,
    "crossref": CrossrefProvider,
    "semantic_scholar": SemanticScholarProvider,
    "core": CoreProvider,
    "openaire": OpenAireProvider,
    "europe_pmc": EuropePmcProvider,
    "pubmed_central": PubMedCentralProvider,
    "arxiv": ArxivProvider,
    "zenodo": ZenodoProvider,
    "doaj": DoajProvider,
    "datacite": DataCiteProvider,
    "hal": HalProvider,
    "acl_anthology": AclAnthologyProvider,
}

#: Providers queried by default when the caller doesn't specify a subset.
DEFAULT_ENABLED_PROVIDERS: list[str] = list(PROVIDER_REGISTRY.keys())

__all__ = [
    "BaseProvider",
    "OpenAlexProvider",
    "UnpaywallProvider",
    "CrossrefProvider",
    "SemanticScholarProvider",
    "CoreProvider",
    "OpenAireProvider",
    "EuropePmcProvider",
    "PubMedCentralProvider",
    "ArxivProvider",
    "ZenodoProvider",
    "DoajProvider",
    "DataCiteProvider",
    "HalProvider",
    "AclAnthologyProvider",
    "CustomProvider",
    "PROVIDER_REGISTRY",
    "DEFAULT_ENABLED_PROVIDERS",
]
