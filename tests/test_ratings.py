"""Tests of the ratings of the albums."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from backend.models import Album, Rating


# hand-written
@pytest.mark.parametrize(
    ("scores", "average"),
    [
        ([3, 3.5], 3.3),
        ([4.5] * 14 + [4] * 6, 4.4),
        ([4, 4.5, 4.5], 4.3),
    ],
    ids=["3.25", "4.35", "4.333"],
)
def test_album_average_rating_is_rounded_half_up(
    scores: list[float],
    average: float,
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
) -> None:
    # Arrange
    album = create_album()
    for score in scores:
        create_rating(album_id=album.id, score=score)

    # Act
    response = client.get(f"/api/albums/{album.id}")

    # Assert
    assert response.json()["average_rating"] == average


# hand-written
def test_album_has_no_average_rating_when_nobody_has_rated_it(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album()

    # Act
    response = client.get(f"/api/albums/{album.id}")

    # Assert
    body = response.json()
    assert body["average_rating"] is None
    assert body["rating_count"] == 0


# hand-written
def test_album_rating_count_includes_only_its_own_ratings_when_another_album_is_rated(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
) -> None:
    # Arrange
    album = create_album()
    other_album = create_album()
    create_rating(album_id=album.id)
    create_rating(album_id=album.id)
    create_rating(album_id=other_album.id)

    # Act
    response = client.get(f"/api/albums/{album.id}")

    # Assert
    assert response.json()["rating_count"] == 2
