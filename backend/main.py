"""Application factory: run with `uvicorn backend.main:create_app --factory`."""

import secrets
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.api.albums import router as albums_router
from backend.api.auth import router as auth_router
from backend.api.health import router as health_router
from backend.api.users import router as users_router
from backend.config import MIN_SECRET_KEY_BYTES, Settings
from backend.db.session import create_db_engine, create_session_factory
from backend.frontend import serve_frontend
from backend.models import create_tables
from backend.services.login_limiter import LoginLimiter


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI application and wire it to the configured database."""
    settings = settings or Settings()
    engine = create_db_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
        """Create the tables on startup and release the engine's connections on shutdown."""
        create_tables(engine)
        yield
        engine.dispose()

    app = FastAPI(title="diskbro", lifespan=lifespan)
    app.state.session_factory = create_session_factory(engine)
    app.state.secret_key = settings.secret_key.get_secret_value().encode() or secrets.token_bytes(
        MIN_SECRET_KEY_BYTES
    )
    app.state.login_limiter = LoginLimiter()
    app.include_router(health_router, prefix="/api")
    app.include_router(albums_router, prefix="/api")
    app.include_router(auth_router, prefix="/api")
    app.include_router(users_router, prefix="/api")
    serve_frontend(app, settings.frontend_dir)
    return app
