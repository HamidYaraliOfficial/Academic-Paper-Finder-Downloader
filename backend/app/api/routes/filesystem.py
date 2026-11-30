"""Server-side folder browser used by the New Project page's "Browse..."
button to let the user pick an output directory on their own machine.

Since the backend runs locally on the user's own computer, it can safely
list real filesystem directories here (there is no multi-tenant risk).
"""

from __future__ import annotations

import os
import string
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

router = APIRouter()


class FolderEntry(BaseModel):
    name: str
    path: str


class BrowseFoldersResponse(BaseModel):
    current_path: str
    parent_path: str | None
    folders: list[FolderEntry]
    drives: list[FolderEntry] = []


def _default_start_path() -> Path:
    home = Path.home()
    return home if home.exists() else Path(os.getcwd())


def _list_windows_drives() -> list[FolderEntry]:
    if os.name != "nt":
        return []
    drives = []
    for letter in string.ascii_uppercase:
        drive = f"{letter}:\\"
        if os.path.exists(drive):
            drives.append(FolderEntry(name=drive, path=drive))
    return drives


@router.get("/browse-folders", response_model=BrowseFoldersResponse, tags=["filesystem"])
def browse_folders(path: str | None = Query(default=None)) -> BrowseFoldersResponse:
    """List subdirectories of ``path`` (or the user's home directory if omitted).

    Used by the frontend's output-directory "Browse..." picker so users can
    navigate their own computer's real folders instead of typing a path by
    hand. Only directory *listing* is performed here — no files are read or
    modified.
    """
    target = Path(path) if path else _default_start_path()

    try:
        target = target.expanduser().resolve()
    except (OSError, RuntimeError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid path")

    if not target.exists() or not target.is_dir():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Directory not found: {target}")

    try:
        entries = sorted(
            (p for p in target.iterdir() if p.is_dir() and not p.name.startswith(".")),
            key=lambda p: p.name.lower(),
        )
    except PermissionError:
        entries = []

    folders = [FolderEntry(name=p.name, path=str(p)) for p in entries]
    parent = target.parent
    parent_path = str(parent) if parent != target else None

    return BrowseFoldersResponse(
        current_path=str(target),
        parent_path=parent_path,
        folders=folders,
        drives=_list_windows_drives(),
    )


class CreateFolderRequest(BaseModel):
    parent_path: str
    name: str


@router.post("/browse-folders/create", response_model=FolderEntry, tags=["filesystem"])
def create_folder(payload: CreateFolderRequest) -> FolderEntry:
    """Create a new subfolder under ``parent_path`` (the picker's 'New folder' action)."""
    safe_name = "".join(c for c in payload.name.strip() if c not in '<>:"/\\|?*').strip()
    if not safe_name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid folder name")

    parent = Path(payload.parent_path).expanduser().resolve()
    if not parent.exists() or not parent.is_dir():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parent directory not found")

    new_dir = parent / safe_name
    new_dir.mkdir(exist_ok=True)
    return FolderEntry(name=new_dir.name, path=str(new_dir))
