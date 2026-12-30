"""Application factory: run with `uvicorn backend.main:create_app --factory`."""

import secrets
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.api.albums import router as albums_router
from backend.api.auth import router as auth_router
from backend.api.filters import router as filters_router
from backend.api.health import router as health_router
from backend.api.rankings import router as rankings_router
from backend.api.ratings import router as ratings_router
from backend.api.users import router as users_router
from backend.config import MIN_SECRET_KEY_BYTES, Settings
from backend.db.session import create_db_engine, create_session_factory
from backend.frontend import serve_frontend
from backend.models import create_tables
from backend.seed_data import SEED_FILE
from backend.services.login_limiter import LoginLimiter
from backend.services.seed_loader import load_seed_albums


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI application and wire it to the configured database."""
    settings = settings or Settings()
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
        """Create the tables and load the seed on startup, release the connections on shutdown."""
        try:
            create_tables(engine)
            if settings.load_seed_data:
                with session_factory() as session:
                    load_seed_albums(session, SEED_FILE)
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="diskbro", lifespan=lifespan)
    app.state.session_factory = session_factory
    app.state.secret_key = settings.secret_key.get_secret_value().encode() or secrets.token_bytes(
        MIN_SECRET_KEY_BYTES
    )
    app.state.login_limiter = LoginLimiter()
    app.include_router(health_router, prefix="/api")
    app.include_router(albums_router, prefix="/api")
    app.include_router(rankings_router, prefix="/api")
    app.include_router(ratings_router, prefix="/api")
    app.include_router(filters_router, prefix="/api")
    app.include_router(auth_router, prefix="/api")
    app.include_router(users_router, prefix="/api")
    serve_frontend(app, settings.frontend_dir)
    return app
