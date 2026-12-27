"""Tests of the endpoints with the values of the catalogue filters."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from backend.models import Album


def test_genres_are_distinct_and_sorted(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    create_album(genres=["Rock", "Jazz"])
    create_album(genres=["Jazz", "Electronic"])
    create_album(genres=[])

    # Act
    response = client.get("/api/genres")

    # Assert
    assert response.status_code == 200
    assert response.json() == ["Electronic", "Jazz", "Rock"]


def test_labels_are_distinct_and_sorted_without_capitals_and_accents(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    for label in ["Warp", "Éditions", "columbia", "Warp", None]:
        create_album(label=label)

    # Act
    response = client.get("/api/labels")

    # Assert
    assert response.status_code == 200
    assert response.json() == ["columbia", "Éditions", "Warp"]


def test_years_are_distinct_and_newest_first(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    for year in [1959, 2023, None, 1997, 1959]:
        create_album(year=year)

    # Act
    response = client.get("/api/years")

    # Assert
    assert response.status_code == 200
    assert response.json() == [2023, 1997, 1959]


@pytest.mark.parametrize("path", ["/api/genres", "/api/labels", "/api/years"])
def test_filter_values_are_empty_when_there_are_no_albums(client: TestClient, path: str) -> None:
    # Act
    response = client.get(path)

    # Assert
    assert response.status_code == 200
    assert response.json() == []
