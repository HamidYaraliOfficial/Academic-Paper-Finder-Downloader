"""CRUD routes for Projects."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.models import Download, Project, Reference
from app.database.session import get_db
from app.schemas.project import ProjectCreate, ProjectRead, ProjectUpdate, ProjectWithStats

router = APIRouter()


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> Project:
    """Create a new research project.

    If ``output_directory`` is relative, it is resolved under ``data/projects``.
    """
    output_dir = Path(payload.output_directory)
    if not output_dir.is_absolute():
        output_dir = settings.projects_dir / payload.output_directory

    project = Project(
        name=payload.name,
        description=payload.description,
        output_directory=str(output_dir),
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    output_dir.mkdir(parents=True, exist_ok=True)

    return project


@router.get("", response_model=list[ProjectWithStats])
def list_projects(db: Session = Depends(get_db)) -> list[ProjectWithStats]:
    """List all projects with aggregate reference/download statistics."""
    projects = db.query(Project).order_by(Project.updated_at.desc()).all()
    results: list[ProjectWithStats] = []

    for project in projects:
        reference_count = db.query(func.count(Reference.id)).filter(
            Reference.project_id == project.id
        ).scalar() or 0

        downloaded_count = (
            db.query(func.count(Download.id))
            .join(Reference, Download.reference_id == Reference.id)
            .filter(Reference.project_id == project.id, Download.status == "completed")
            .scalar()
            or 0
        )
        failed_count = (
            db.query(func.count(Download.id))
            .join(Reference, Download.reference_id == Reference.id)
            .filter(Reference.project_id == project.id, Download.status == "failed")
            .scalar()
            or 0
        )
        pending_count = db.query(func.count(Reference.id)).filter(
            Reference.project_id == project.id, Reference.status == "pending"
        ).scalar() or 0

        results.append(
            ProjectWithStats(
                **ProjectRead.model_validate(project).model_dump(),
                reference_count=reference_count,
                downloaded_count=downloaded_count,
                failed_count=failed_count,
                pending_count=pending_count,
            )
        )

    return results


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(project_id: str, db: Session = Depends(get_db)) -> Project:
    """Retrieve a single project by ID."""
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.put("/{project_id}", response_model=ProjectRead)
def update_project(project_id: str, payload: ProjectUpdate, db: Session = Depends(get_db)) -> Project:
    """Update an existing project's fields."""
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(project, field, value)

    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_project(project_id: str, db: Session = Depends(get_db)) -> None:
    """Delete a project and all of its references (cascades to search results/downloads/history)."""
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    db.delete(project)
    db.commit()
    return None
