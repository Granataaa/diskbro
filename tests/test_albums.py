"""Tests of the album endpoints."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from backend.models import Album, Rating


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


def titles(response: Response) -> list[str]:
    """Return the titles of the albums in a page of the list, in order."""
    return [item["title"] for item in response.json()["items"]]


def test_albums_return_the_first_page_of_summaries_when_no_parameter_is_given(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(
        title="Kind of Blue",
        artist="Miles Davis",
        year=1959,
        genres=["Jazz"],
        label="Columbia",
        cover_url="https://example.com/kind-of-blue.jpg",
        discogs_id=1365432,
    )

    # Act
    response = client.get("/api/albums")

    # Assert
    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "id": album.id,
                "title": "Kind of Blue",
                "artist": "Miles Davis",
                "year": 1959,
                "genres": ["Jazz"],
                "cover_url": "https://example.com/kind-of-blue.jpg",
                "average_rating": None,
            }
        ],
        "total": 1,
        "page": 1,
        "page_size": 20,
    }


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("björk", ["Homogenic"]),
        ("BJÖRK", ["Homogenic"]),
        ("bjork", ["Homogenic"]),
        ("Milés", ["Kind of Blue"]),
        ("es dav", ["Kind of Blue"]),
        ("moge", ["Homogenic"]),
        ("%", ["100% Fun"]),
        ("_", ["Snake_Case"]),
        ("  Miles Davis ", ["Kind of Blue"]),
        ("   ", ["100% Fun", "Homogenic", "Kind of Blue", "Snake_Case"]),
        ("nothing like this", []),
    ],
)
def test_albums_are_searched_by_part_of_title_or_artist(
    client: TestClient, create_album: Callable[..., Album], q: str, expected: list[str]
) -> None:
    # Arrange
    create_album(title="Homogenic", artist="Björk")
    create_album(title="Kind of Blue", artist="Miles Davis")
    create_album(title="100% Fun", artist="Matthew Sweet")
    create_album(title="Snake_Case", artist="Nobody")

    # Act
    response = client.get("/api/albums", params={"q": q})

    # Assert
    assert response.status_code == 200
    assert titles(response) == expected
    assert response.json()["total"] == len(expected)


def test_albums_are_empty_when_the_searched_text_is_very_long(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    create_album()

    # Act
    # One character more than SQLite accepts in a LIKE pattern.
    response = client.get("/api/albums", params={"q": "a" * 50_001})

    # Assert
    assert response.status_code == 200
    assert response.json()["items"] == []


def test_albums_are_sorted_by_title_without_capitals_and_accents_then_by_id(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    create_album(id=5, title="abc")
    for title in ["zeta", "África", "Übersee"]:
        create_album(title=title)
    create_album(id=2, title="ABC")

    # Act
    response = client.get("/api/albums")

    # Assert
    assert titles(response) == ["ABC", "abc", "África", "Übersee", "zeta"]


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"genre": "Jazz"}, ["A", "B", "C"]),
        ({"genre": "jazz"}, []),
        ({"year": 1959}, ["A", "B", "D"]),
        ({"label": "Columbia"}, ["A", "C", "D"]),
        ({"label": "Colum"}, []),
        ({"genre": "Jazz", "year": 1959, "label": "Columbia"}, ["A"]),
        ({"q": "b", "genre": "Jazz"}, ["B"]),
    ],
)
def test_albums_match_every_filter(
    client: TestClient,
    create_album: Callable[..., Album],
    params: dict[str, str | int],
    expected: list[str],
) -> None:
    # Arrange
    create_album(title="A", artist="X", genres=["Rock", "Jazz"], year=1959, label="Columbia")
    create_album(title="B", artist="X", genres=["Jazz"], year=1959, label="Blue Note")
    create_album(title="C", artist="X", genres=["Jazz"], year=1960, label="Columbia")
    create_album(title="D", artist="X", genres=["Rock"], year=1959, label="Columbia")

    # Act
    response = client.get("/api/albums", params=params)

    # Assert
    assert response.status_code == 200
    assert titles(response) == expected


@pytest.mark.parametrize(
    ("page_number", "expected"), [(1, ["A", "B"]), (2, ["C", "D"]), (3, ["E"]), (4, [])]
)
def test_albums_are_split_into_pages(
    client: TestClient, create_album: Callable[..., Album], page_number: int, expected: list[str]
) -> None:
    # Arrange
    for title in "ABCDE":
        create_album(title=title)

    # Act
    response = client.get("/api/albums", params={"page": page_number, "page_size": 2})

    # Assert
    assert response.status_code == 200
    assert titles(response) == expected
    assert response.json()["total"] == 5
    assert response.json()["page"] == page_number
    assert response.json()["page_size"] == 2


# hand-written
@pytest.mark.parametrize(
    ("query", "expected_averages"),
    [
        ({"page": 1, "page_size": 2}, [("Blue Train", 4.3), ("Kind of Blue", None)]),
        ({"page": 2, "page_size": 2}, [("Master of Puppets", None), ("Paranoid", 4.0)]),
        ({"genre": "Metal"}, [("Master of Puppets", None), ("Paranoid", 4.0)]),
    ],
    ids=["first page", "second page", "filtered by genre"],
)
def test_albums_include_average_rating_for_each_item(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
    query: dict[str, str | int],
    expected_averages: list[tuple[str, float | None]],
) -> None:
    # Arrange
    blue_train = create_album(title="Blue Train", genres=["Jazz"])
    create_album(title="Kind of Blue", genres=["Jazz"])
    create_album(title="Master of Puppets", genres=["Metal"])
    paranoid = create_album(title="Paranoid", genres=["Metal"])
    create_rating(album_id=blue_train.id, score=4.0)
    create_rating(album_id=blue_train.id, score=4.5)
    create_rating(album_id=paranoid.id, score=4.0)

    # Act
    response = client.get("/api/albums", params=query)

    # Assert
    assert response.status_code == 200
    items = response.json()["items"]
    assert [(item["title"], item["average_rating"]) for item in items] == expected_averages


@pytest.mark.parametrize(
    ("scores_of_b", "scores_of_c"),
    [([], []), ([2, 3], [5])],
    ids=["without ratings", "with ratings"],
)
def test_albums_have_the_same_total_and_order_with_and_without_ratings(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
    scores_of_b: list[float],
    scores_of_c: list[float],
) -> None:
    # Arrange
    create_album(title="A")
    album_b = create_album(title="B")
    album_c = create_album(title="C")
    for score in scores_of_b:
        create_rating(album_id=album_b.id, score=score)
    for score in scores_of_c:
        create_rating(album_id=album_c.id, score=score)

    # Act
    response = client.get("/api/albums")

    # Assert
    assert titles(response) == ["A", "B", "C"]
    assert response.json()["total"] == 3


@pytest.mark.parametrize(
    ("name", "value"),
    [("page", "0"), ("page_size", "0"), ("page_size", "101"), ("year", "abc")],
)
def test_albums_are_rejected_when_a_parameter_is_invalid(
    client: TestClient, name: str, value: str
) -> None:
    # Act
    response = client.get("/api/albums", params={name: value})

    # Assert
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", name]


def test_albums_accept_the_largest_page_size(client: TestClient) -> None:
    # Act
    response = client.get("/api/albums", params={"page_size": 100})

    # Assert
    assert response.status_code == 200


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("year", 99999999999999999999),
        ("year", -99999999999999999999),
        ("page", 99999999999999999999),
        # It fits in a SQLite integer, but the number of albums to skip does not.
        ("page", 9223372036854775807),
    ],
)
def test_albums_are_empty_when_a_number_is_too_large_for_the_database(
    client: TestClient, create_album: Callable[..., Album], name: str, value: int
) -> None:
    # Arrange
    create_album(year=1959)

    # Act
    response = client.get("/api/albums", params={name: value})

    # Assert
    assert response.status_code == 200
    assert response.json()["items"] == []
