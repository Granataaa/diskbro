"""Tests of the health check endpoint."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def no_discogs_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove the Discogs token from the environment, and leave the folder with the `.env`."""
    monkeypatch.delenv("DISKBRO_DISCOGS_TOKEN", raising=False)
    monkeypatch.chdir(tmp_path)


def test_health_reports_ok_when_database_is_reachable(client: TestClient) -> None:
    # Act
    response = client.get("/api/health")

    # Assert
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.usefixtures("no_discogs_token")
def test_health_reports_ok_when_discogs_token_is_missing(client: TestClient) -> None:
    # Act
    response = client.get("/api/health")

    # Assert
    assert response.status_code == 200
