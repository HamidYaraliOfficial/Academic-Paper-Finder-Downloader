"""Provider management routes: list, enable/disable, and test connectivity."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.models import Provider
from app.database.session import get_db
from app.schemas.provider import ProviderCreate, ProviderRead, ProviderTestResult, ProviderUpdate

router = APIRouter()

# Canonical list of providers this application supports (PART 3 of the master
# prompt). Used to seed the Providers table on first use so the Search Sources
# page always has something meaningful to display, even before any search has
# run.
KNOWN_PROVIDERS = [
    "OpenAlex",
    "Unpaywall",
    "Crossref",
    "Semantic Scholar",
    "CORE",
    "OpenAIRE",
    "Europe PMC",
    "PubMed Central",
    "arXiv",
    "Zenodo",
    "DOAJ",
    "DataCite",
    "HAL",
    "ACL Anthology",
]


def _ensure_seeded(db: Session) -> None:
    """Make sure every known provider has a row in the database."""
    existing_names = {name for (name,) in db.query(Provider.name).all()}
    created = False
    for name in KNOWN_PROVIDERS:
        if name not in existing_names:
            db.add(Provider(name=name, enabled=True, status="unknown"))
            created = True
    if created:
        db.commit()


@router.get("", response_model=list[ProviderRead])
def list_providers(db: Session = Depends(get_db)) -> list[Provider]:
    """List all known providers with their current configuration/status."""
    _ensure_seeded(db)
    return db.query(Provider).order_by(Provider.name.asc()).all()


@router.get("/{provider_id}", response_model=ProviderRead)
def get_provider(provider_id: str, db: Session = Depends(get_db)) -> Provider:
    """Retrieve a single provider by ID."""
    provider = db.get(Provider, provider_id)
    if provider is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")
    return provider


@router.patch("/{provider_id}", response_model=ProviderRead)
@router.put("/{provider_id}", response_model=ProviderRead)
def update_provider(provider_id: str, payload: ProviderUpdate, db: Session = Depends(get_db)) -> Provider:
    """Enable/disable a provider or update its configuration."""
    provider = db.get(Provider, provider_id)
    if provider is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(provider, field, value)

    db.commit()
    db.refresh(provider)
    return provider


@router.post("/custom", response_model=ProviderRead, status_code=status.HTTP_201_CREATED)
def add_custom_provider(payload: ProviderCreate, db: Session = Depends(get_db)) -> Provider:
    """Register a new fully-custom REST provider (PART 3.3 / Custom Sources page)."""
    existing = db.query(Provider).filter(Provider.name == payload.name).first()
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A provider with this name already exists")

    provider = Provider(name=payload.name, enabled=payload.enabled, configuration=payload.configuration, status="configuration_incomplete")
    db.add(provider)
    db.commit()
    db.refresh(provider)
    return provider


@router.delete("/{provider_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_provider(provider_id: str, db: Session = Depends(get_db)) -> None:
    """Remove a (typically custom) provider."""
    provider = db.get(Provider, provider_id)
    if provider is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")
    db.delete(provider)
    db.commit()
    return None

@router.post("/{provider_id}/test", response_model=ProviderTestResult)
def test_provider_connectivity(provider_id: str, db: Session = Depends(get_db)) -> ProviderTestResult:
    """Test connectivity to a provider's API.

    Delegates to the provider adapter's ``test_connection()`` (from
    ``app.providers``, built in parallel) when available. Falls back to a
    simple reachability note when the adapter is not yet implemented, rather
    than fabricating a successful result.
    """
    provider = db.get(Provider, provider_id)
    if provider is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")

    start = time.monotonic()
    try:
        from app import providers as provider_adapters  # type: ignore

        module_name = provider.name.lower().replace(" ", "_")
        adapter_module = getattr(provider_adapters, module_name, None)
        if adapter_module is None or not hasattr(adapter_module, "test_connection"):
            raise ImportError(f"No adapter with test_connection() for provider '{provider.name}'")

        reachable, message = adapter_module.test_connection()
        latency_ms = (time.monotonic() - start) * 1000
        new_status = "working" if reachable else "unavailable"

        provider.status = new_status
        from datetime import datetime

        provider.last_checked = datetime.utcnow()
        db.commit()

        return ProviderTestResult(
            provider_id=provider.id,
            name=provider.name,
            reachable=reachable,
            status=new_status,
            latency_ms=latency_ms,
            message=message,
        )
    except ImportError as exc:
        return ProviderTestResult(
            provider_id=provider.id,
            name=provider.name,
            reachable=False,
            status="configuration_incomplete",
            latency_ms=None,
            message=f"Provider adapter not yet available: {exc}",
        )
