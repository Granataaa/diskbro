"""Shared fixtures: an app wired to a temporary SQLite database."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app


@pytest.fixture
def database_url(tmp_path: Path) -> str:
    """URL of an empty SQLite database that lives only for one test."""
    return f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture
def client(database_url: str) -> Iterator[TestClient]:
    """HTTP client of an app started on the temporary database."""
    app = create_app(Settings(database_url=database_url))
    with TestClient(app) as test_client:
        yield test_client
