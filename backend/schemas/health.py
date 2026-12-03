"""Schemas of the health check endpoint."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Status of the application."""

    status: str
