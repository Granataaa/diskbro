"""Tests of the health check endpoint."""

from fastapi.testclient import TestClient


def test_health_reports_ok_when_database_is_reachable(client: TestClient) -> None:
    # Act
    response = client.get("/api/health")

    # Assert
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
