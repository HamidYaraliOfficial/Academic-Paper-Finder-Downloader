"""Search routes: trigger provider searches for references and retrieve results."""

from __future__ import annotations

import json as json_module

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.models import Project, Reference, SearchResult
from app.database.session import get_db
from app.schemas.provider import ProviderRead  # noqa: F401 (re-exported for consumers)
from app.schemas.reference import ReferenceRead

router = APIRouter()


class TriggerSearchRequest(BaseModel):
    reference_ids: list[str] | None = Field(
        default=None,
        description="Specific reference IDs to search. Omit to search all references in the project.",
    )


class SearchResultRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    reference_id: str
    provider_id: str | None = None
    title: str | None = None
    url: str | None = None
    pdf_url: str | None = None
    access_type: str | None = None
    version: str | None = None
    license: str | None = None
    confidence: float | None = None


class TriggerSearchResponse(BaseModel):
    project_id: str
    references_searched: int
    results_found: int
    errors: list[str] = Field(default_factory=list)


def _get_project_or_404(project_id: str, db: Session) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


def _reference_to_search_dict(reference: Reference) -> dict:
    authors = reference.authors
    if isinstance(authors, str):
        try:
            parsed = json_module.loads(authors)
            authors = parsed if isinstance(parsed, list) else [authors]
        except Exception:
            authors = [a.strip() for a in authors.split(";") if a.strip()] or [authors]
    return {
        "id": reference.id,
        "title": reference.title,
        "authors": authors or [],
        "year": reference.year,
        "journal": reference.journal,
        "doi": reference.doi,
    }


def _persist_search_results(reference_id: str, results: list[dict], db: Session) -> int:
    """Store the orchestrator's ranked results as ``SearchResult`` rows,
    replacing any previous results for this reference."""
    from app.database.models import Provider

    db.query(SearchResult).filter(SearchResult.reference_id == reference_id).delete(synchronize_session=False)

    stored = 0
    for r in results:
        provider_name = r.get("source")
        provider = None
        if provider_name:
            provider = db.query(Provider).filter(Provider.name.ilike(provider_name)).first()
            if provider is None:
                # Provider adapter name (e.g. "openalex") may differ in
                # casing/spacing from the seeded display name; try a
                # normalized match before giving up and leaving it unlinked.
                normalized = provider_name.replace("_", " ").strip().lower()
                provider = (
                    db.query(Provider)
                    .filter(Provider.name.ilike(f"%{normalized}%"))
                    .first()
                )

        db.add(
            SearchResult(
                reference_id=reference_id,
                provider_id=provider.id if provider else None,
                title=r.get("title"),
                url=r.get("landing_page_url"),
                pdf_url=r.get("pdf_url"),
                access_type="open" if r.get("is_open_access") else "closed",
                version=r.get("version"),
                license=r.get("license"),
                confidence=r.get("match_confidence") or r.get("confidence") or 0,
            )
        )
        stored += 1

    db.commit()
    return stored


async def _search_one_reference(reference: Reference, db: Session) -> int:
    from app.services.search_orchestrator import search_reference

    ref_dict = _reference_to_search_dict(reference)
    results = await search_reference(ref_dict)
    stored = _persist_search_results(reference.id, results, db)

    if results:
        best_confidence = max((r.get("match_confidence") or 0) for r in results)
        reference.status = "found" if best_confidence >= 70 else "needs_review"
        reference.matching_confidence = best_confidence
    else:
        reference.status = "not_found"
    db.commit()

    return len(results)


async def _search_many_in_background(project_id: str, reference_ids: list[str]) -> None:
    """Run a potentially large batch of per-reference searches sequentially,
    using its own DB session (for use with BackgroundTasks, after the
    triggering HTTP response has already been sent)."""
    from app.database.session import SessionLocal

    session = SessionLocal()
    try:
        for reference_id in reference_ids:
            reference = session.get(Reference, reference_id)
            if reference is None:
                continue
            try:
                await _search_one_reference(reference, session)
            except Exception:
                reference.status = "not_found"
                session.commit()
    finally:
        session.close()


@router.post(
    "/projects/{project_id}/search",
    tags=["search"],
)
async def trigger_search(
    project_id: str,
    payload: TriggerSearchRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict:
    """Trigger a real multi-provider search for one or all references in a project.

    For a SMALL explicit selection (<= 5 references) this runs synchronously
    and returns the actual results-found count. For larger batches (e.g.
    "search all" on a project with hundreds of references) the work is
    scheduled in the background so the request returns immediately; poll
    ``GET /search/jobs/{project_id}`` or just reload the reference list to
    see statuses update as they complete.
    """
    _get_project_or_404(project_id, db)

    query = db.query(Reference).filter(Reference.project_id == project_id)
    if payload.reference_ids:
        query = query.filter(Reference.id.in_(payload.reference_ids))
    references = query.all()

    if not references:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No matching references found")

    reference_ids = [r.id for r in references]

    if len(references) <= 5:
        results_found = 0
        errors: list[str] = []
        for reference in references:
            try:
                results_found += await _search_one_reference(reference, db)
            except Exception as exc:  # noqa: BLE001 - provider failures must not crash the batch
                errors.append(f"{reference.id}: {exc}")
        return TriggerSearchResponse(
            project_id=project_id, references_searched=len(references), results_found=results_found, errors=errors
        ).model_dump()

    for r in references:
        r.status = "searching"
    db.commit()
    background_tasks.add_task(_search_many_in_background, project_id, reference_ids)
    return {"project_id": project_id, "references_searched": len(references), "results_found": 0, "scheduled": True}


@router.post("/search/references/{reference_id}/start", tags=["search"])
async def start_reference_search(reference_id: str, db: Session = Depends(get_db)) -> dict:
    """Start a search for a single reference (the frontend's per-row 'Search' action)."""
    reference = db.get(Reference, reference_id)
    if reference is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reference not found")

    count = await _search_one_reference(reference, db)
    return {"job_id": reference_id, "results_found": count}


@router.post("/search/projects/{project_id}/start", tags=["search"])
async def start_project_search(
    project_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)
) -> dict:
    """Start a search for every reference in a project (flat route alias)."""
    response = await trigger_search(project_id, TriggerSearchRequest(), background_tasks, db)
    return {"job_id": project_id, "results_found": response["results_found"]}


@router.get("/search/jobs/{job_id}", tags=["search"])
def get_search_job_status(job_id: str, db: Session = Depends(get_db)) -> dict:
    """Report whether a project still has references in the 'searching' state."""
    still_running = (
        db.query(Reference).filter(Reference.project_id == job_id, Reference.status == "searching").count()
    )
    total = db.query(Reference).filter(Reference.project_id == job_id).count()
    return {
        "job_id": job_id,
        "status": "in_progress" if still_running else "completed",
        "processed": total - still_running,
        "total": total,
    }


@router.get(
    "/references/{reference_id}/search-results",
    response_model=list[SearchResultRead],
    tags=["search"],
)
def get_search_results(reference_id: str, db: Session = Depends(get_db)) -> list[SearchResult]:
    """Retrieve all stored search results for a reference."""
    reference = db.get(Reference, reference_id)
    if reference is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reference not found")

    return (
        db.query(SearchResult)
        .filter(SearchResult.reference_id == reference_id)
        .order_by(SearchResult.confidence.desc())
        .all()
    )


@router.get("/search/references/{reference_id}/results", response_model=list[SearchResultRead], tags=["search"])
def get_search_results_flat(reference_id: str, db: Session = Depends(get_db)) -> list[SearchResult]:
    """Flat-route alias for ``get_search_results`` (matches the frontend's apiClient path)."""
    return get_search_results(reference_id, db)


@router.post("/search/references/{reference_id}/confirm", response_model=ReferenceRead, tags=["search"])
def confirm_search_match(reference_id: str, payload: dict, db: Session = Depends(get_db)) -> Reference:
    """Confirm a specific search result as the chosen match for a reference."""
    reference = db.get(Reference, reference_id)
    if reference is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reference not found")

    result_id = payload.get("result_id")
    result = db.get(SearchResult, result_id) if result_id else None
    if result is not None:
        reference.matching_confidence = result.confidence
        reference.status = "found"
        db.commit()
        db.refresh(reference)

    return reference
