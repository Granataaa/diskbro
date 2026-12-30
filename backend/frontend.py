"""Serving of the built React app from the same origin as the API."""

import mimetypes
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, status

# On Windows Python reads these from the registry, where they can be wrong.
CONTENT_TYPES = {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml"}


def reject_api_paths(request: Request) -> None:
    """Answer 404 for an unknown API address, which would otherwise get the React app."""
    path = request.url.path
    if path == "/api" or path.startswith("/api/"):
        raise HTTPException(status.HTTP_404_NOT_FOUND)


def is_build_complete(build_dir: Path) -> bool:
    """Tell whether the folder holds a frontend build that the app can serve."""
    return (build_dir / "index.html").is_file() and (build_dir / "assets").is_dir()


def serve_frontend(app: FastAPI, build_dir: Path) -> None:
    """Serve the frontend build, if there is a complete one when the app is created."""
    if not is_build_complete(build_dir):
        return

    for extension, content_type in CONTENT_TYPES.items():
        mimetypes.add_type(content_type, extension)

    router = APIRouter(dependencies=[Depends(reject_api_paths)])
    # A path with no build file gets the app when a browser opens it (it accepts text/html): the app
    # shows the right page or "Page not found". Other clients get a 404.
    router.frontend("/", directory=build_dir, fallback="index.html")
    # A missing build file must be a 404, not the app's HTML.
    router.frontend("/assets", directory=build_dir / "assets", fallback=None)
    app.include_router(router)
