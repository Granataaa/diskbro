"""Health check, used to verify that the app and its database are reachable."""

from fastapi import APIRouter
from sqlalchemy import text

from backend.db.session import SessionDep
from backend.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health")
def read_health(session: SessionDep) -> HealthResponse:
    """Return "ok" when the database answers a trivial query."""
    session.execute(text("SELECT 1"))
    return HealthResponse(status="ok")
