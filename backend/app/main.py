"""FastAPI application entry point for Academic Paper Finder & Downloader.

Responsibilities:
- Create the FastAPI app, configure CORS.
- Mount all API routers under ``/api/*``.
- Serve the built frontend (``../frontend/dist``) as static files at ``/``,
  when present.
- Expose a health check at ``/api/health``.
- On startup: initialize the SQLite database and create required data
  directories.
- Listen on a configurable host/port, falling back to the next free port if
  the configured one is busy.
"""

from __future__ import annotations

import socket
import sys

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import downloads, filesystem, projects, providers, references, reports, search, settings as settings_routes
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.database.session import init_db

logger = get_logger("main")


def create_app() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    setup_logging(settings.LOG_LEVEL, settings.logs_dir)

    app = FastAPI(
        title="Academic Paper Finder & Downloader",
        description=(
            "Smart multi-source research paper discovery, retrieval, "
            "organization, and reporting system."
        ),
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    @app.get("/api/health", tags=["health"])
    def health_check() -> dict:
        """Simple health check endpoint."""
        return {"status": "ok", "service": "academic-paper-finder-backend"}

    app.include_router(projects.router, prefix="/api/projects", tags=["projects"])
    app.include_router(references.router, prefix="/api", tags=["references"])
    app.include_router(search.router, prefix="/api", tags=["search"])
    app.include_router(downloads.router, prefix="/api", tags=["downloads"])
    app.include_router(reports.router, prefix="/api", tags=["reports"])
    app.include_router(providers.router, prefix="/api/providers", tags=["providers"])
    app.include_router(settings_routes.router, prefix="/api/settings", tags=["settings"])
    app.include_router(filesystem.router, prefix="/api", tags=["filesystem"])

    # The frontend connects to the download-progress WebSocket at the root
    # path "/ws/downloads/{project_id}" (not under /api). Re-register just
    # the websocket endpoint at that root path too (sharing the same module-
    # level broadcaster instance), so both the dev-server proxy config and
    # the production same-origin build work without changes.
    @app.websocket("/ws/downloads/{project_id}")
    async def download_progress_ws_root(websocket: WebSocket, project_id: str) -> None:
        await downloads.broadcaster.connect(project_id, websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            await downloads.broadcaster.disconnect(project_id, websocket)

    @app.on_event("startup")
    def on_startup() -> None:
        """Initialize the database and required data directories."""
        for directory in settings.required_data_directories():
            directory.mkdir(parents=True, exist_ok=True)
            logger.info("Ensured data directory exists: %s", directory)

        init_db()
        logger.info("Database initialized at %s", settings.DATABASE_URL)

    # Serve the built frontend, if present. API routes (including the
    # WebSocket route under /api/ws/...) are registered above and always
    # take precedence over the static/catch-all routes below.
    frontend_dist = settings.project_root / "frontend" / "dist"
    if frontend_dist.exists():
        assets_dir = frontend_dist / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        index_file = frontend_dist / "index.html"

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa_fallback(full_path: str):  # noqa: ANN001, ANN201
            """Serve the built SPA for any non-API path, including deep links.

            A direct browser request/refresh on e.g. /dashboard or /references
            must still return the SPA's index.html (client-side routing takes
            over from there) rather than a 404. Any other static file that
            exists directly under frontend/dist (favicon.ico, logo.svg, ...)
            is served as-is.
            """
            candidate = frontend_dist / full_path
            if full_path and candidate.is_file():
                return FileResponse(str(candidate))
            if index_file.exists():
                return FileResponse(str(index_file))
            return JSONResponse(status_code=404, content={"detail": "Not Found"})

        logger.info("Serving frontend static files from %s", frontend_dist)
    else:
        logger.info("Frontend build not found at %s; skipping static mount.", frontend_dist)

    return app


app = create_app()


def _port_is_free(host: str, port: int) -> bool:
    """Return True if ``port`` can be bound on ``host`` right now."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def find_available_port(host: str, preferred_port: int, max_attempts: int = 20) -> int:
    """Return ``preferred_port`` if free, otherwise the next free port found.

    Tries ``preferred_port``, ``preferred_port + 1``, ... up to ``max_attempts``
    times before giving up.
    """
    for offset in range(max_attempts):
        candidate = preferred_port + offset
        if _port_is_free(host, candidate):
            return candidate
    raise RuntimeError(
        f"Could not find a free port starting from {preferred_port} after {max_attempts} attempts."
    )


def run() -> None:
    """Run the application with uvicorn, gracefully handling a busy port."""
    import uvicorn

    host = settings.HOST
    try:
        port = find_available_port(host, settings.PORT)
    except RuntimeError as exc:
        logger.error(str(exc))
        sys.exit(1)

    if port != settings.PORT:
        logger.warning(
            "Configured port %s is busy; using %s instead.", settings.PORT, port
        )

    url = f"http://{host}:{port}"
    logger.info("Starting Academic Paper Finder backend at %s", url)
    print(f"Academic Paper Finder backend running at {url}")

    uvicorn.run(app, host=host, port=port, log_level=settings.LOG_LEVEL.lower())


if __name__ == "__main__":
    run()
