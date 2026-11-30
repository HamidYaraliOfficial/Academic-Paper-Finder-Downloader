"""Interrupted-job state persistence (PART 5.3/11.8 of the spec).

Simple JSON-file-backed helpers so a download session can be resumed
after an application restart: before/during a batch download run, the
caller periodically calls ``save_job_state`` with enough information to
reconstruct progress (e.g. which reference IDs are done/pending/failed);
on next launch, ``load_job_state`` lets the caller detect and offer to
resume an interrupted job; ``clear_job_state`` removes the state once a
job completes successfully.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile

logger = logging.getLogger("app.services.recovery_manager")


def _state_path(project_id: str, state_dir: str) -> str:
    safe_id = str(project_id).strip().replace("/", "_").replace("\\", "_")
    return os.path.join(state_dir, f"job_state_{safe_id}.json")


def save_job_state(project_id: str, state: dict, state_dir: str) -> bool:
    """Persist a project's in-progress job state as JSON.

    Writes atomically (write to a temp file in the same directory, then
    rename) so a crash mid-write never leaves a corrupted/partial state
    file that ``load_job_state`` would fail to parse.

    Args:
        project_id: Stable identifier for the project/job.
        state: Arbitrary JSON-serializable dict describing progress
            (e.g. {"completed_ids": [...], "pending_ids": [...],
            "failed_ids": [...], "started_at": ..., "updated_at": ...}).
        state_dir: Directory to store state files in (created if missing).

    Returns:
        True on success, False if the state could not be persisted
        (logged, never raises).
    """
    try:
        os.makedirs(state_dir, exist_ok=True)
        target_path = _state_path(project_id, state_dir)

        fd, tmp_path = tempfile.mkstemp(prefix="job_state_", suffix=".json.tmp", dir=state_dir)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(state, fh, ensure_ascii=False, indent=2, default=str)
            os.replace(tmp_path, target_path)
        except Exception:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            raise
        return True
    except Exception as exc:
        logger.error("Failed to save job state for project %r: %s", project_id, exc)
        return False


def load_job_state(project_id: str, state_dir: str) -> dict | None:
    """Load a previously-saved job state, if one exists.

    Args:
        project_id: Stable identifier for the project/job.
        state_dir: Directory where state files are stored.

    Returns:
        The saved state dict, or ``None`` if no state file exists or it
        could not be parsed (corrupt file is logged and treated as "no
        resumable state" rather than raising).
    """
    path = _state_path(project_id, state_dir)
    if not os.path.exists(path):
        return None

    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception as exc:
        logger.warning("Failed to load job state for project %r (treating as none): %s", project_id, exc)
        return None


def clear_job_state(project_id: str, state_dir: str) -> bool:
    """Remove a project's saved job state (e.g. after successful completion).

    Args:
        project_id: Stable identifier for the project/job.
        state_dir: Directory where state files are stored.

    Returns:
        True if a state file was removed or none existed; False only if
        removal was attempted and failed (logged).
    """
    path = _state_path(project_id, state_dir)
    if not os.path.exists(path):
        return True
    try:
        os.remove(path)
        return True
    except OSError as exc:
        logger.error("Failed to clear job state for project %r: %s", project_id, exc)
        return False


def list_interrupted_jobs(state_dir: str) -> list:
    """List all persisted job states found in ``state_dir``.

    Useful on application startup to detect and offer to resume
    interrupted sessions across every project, not just one.

    Args:
        state_dir: Directory where state files are stored.

    Returns:
        A list of dicts, each with keys "project_id" (best-effort,
        parsed back out of the filename) and "state" (the loaded JSON).
        Unreadable files are skipped (logged), never raise.
    """
    if not os.path.isdir(state_dir):
        return []

    jobs = []
    try:
        filenames = sorted(os.listdir(state_dir))
    except OSError as exc:
        logger.error("Failed to list job state directory %r: %s", state_dir, exc)
        return []

    for filename in filenames:
        if not (filename.startswith("job_state_") and filename.endswith(".json")):
            continue
        project_id = filename[len("job_state_"):-len(".json")]
        state = load_job_state(project_id, state_dir)
        if state is not None:
            jobs.append({"project_id": project_id, "state": state})
    return jobs
