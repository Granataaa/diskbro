"""Tests of the album endpoints."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from backend.models import Album


def test_album_returns_every_field_when_all_are_saved(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(
        title="Kind of Blue",
        artist="Miles Davis",
        year=1959,
        genres=["Jazz", "Folk, World, & Country"],
        label="Columbia",
        cover_url="https://example.com/kind-of-blue.jpg",
        tracklist=[
            {"position": "A1", "title": "So What", "duration": "9:22"},
            {"position": "A2", "title": "Freddie Freeloader", "duration": None},
        ],
        discogs_id=1365432,
    )

    # Act
    response = client.get(f"/api/albums/{album.id}")

    # Assert
    assert response.status_code == 200
    assert response.json() == {
        "id": album.id,
        "title": "Kind of Blue",
        "artist": "Miles Davis",
        "year": 1959,
        "genres": ["Jazz", "Folk, World, & Country"],
        "label": "Columbia",
        "cover_url": "https://example.com/kind-of-blue.jpg",
        "tracklist": [
            {"position": "A1", "title": "So What", "duration": "9:22"},
            {"position": "A2", "title": "Freddie Freeloader", "duration": None},
        ],
        "discogs_id": 1365432,
        "average_rating": None,
        "rating_count": 0,
    }


def test_album_returns_empty_values_when_optional_fields_are_not_saved(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(title="Homemade", artist="Nobody")

    # Act
    response = client.get(f"/api/albums/{album.id}")

    # Assert
    assert response.status_code == 200
    assert response.json() == {
        "id": album.id,
        "title": "Homemade",
        "artist": "Nobody",
        "year": None,
        "genres": [],
        "label": None,
        "cover_url": None,
        "tracklist": [],
        "discogs_id": None,
        "average_rating": None,
        "rating_count": 0,
    }


@pytest.mark.parametrize("album_id", [999, 99999999999999999999, -99999999999999999999])
def test_album_is_not_found_when_no_album_has_the_id(client: TestClient, album_id: int) -> None:
    # Act
    response = client.get(f"/api/albums/{album_id}")

    # Assert
    assert response.status_code == 404
    assert response.json() == {"detail": "Album not found"}


def test_album_is_rejected_when_id_is_not_an_integer(client: TestClient) -> None:
    # Act
    response = client.get("/api/albums/abc")

    # Assert
    assert response.status_code == 422
