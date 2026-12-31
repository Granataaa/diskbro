"""Tests of the rankings endpoint."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from backend.models import Album, Rating


def titles(response: Response) -> list[str]:
    """Return the titles of the albums in a page of rankings, in order."""
    return [item["album"]["title"] for item in response.json()["items"]]


def test_rankings_return_whole_response_body_without_authentication(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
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
    create_rating(album_id=album.id, score=4.0)
    create_rating(album_id=album.id, score=4.5)

    # Act
    response = client.get("/api/rankings")

    # Assert
    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "position": 1,
                "album": {
                    "id": album.id,
                    "title": "Kind of Blue",
                    "artist": "Miles Davis",
                    "year": 1959,
                    "genres": ["Jazz"],
                    "cover_url": "https://example.com/kind-of-blue.jpg",
                    "average_rating": 4.3,
                },
                "ranking_score": 4.25,
                "rating_count": 2,
            }
        ],
        "total": 1,
        "page": 1,
        "page_size": 20,
    }


@pytest.mark.parametrize("album_count", [0, 2], ids=["empty database", "only unrated albums"])
def test_rankings_are_empty_when_there_are_no_ratings(
    client: TestClient, create_album: Callable[..., Album], album_count: int
) -> None:
    # Arrange
    for _ in range(album_count):
        create_album()

    # Act
    response = client.get("/api/rankings")

    # Assert
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "page": 1, "page_size": 20}


def test_rankings_exclude_unrated_albums_when_mixed_with_rated_albums(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
) -> None:
    # Arrange
    rated = create_album(title="Rated")
    create_album(title="Unrated A")
    create_album(title="Unrated B")
    create_rating(album_id=rated.id, score=4.0)

    # Act
    response = client.get("/api/rankings")

    # Assert
    assert response.status_code == 200
    assert titles(response) == ["Rated"]
    assert response.json()["total"] == 1


def test_rankings_order_by_bayesian_score_and_keep_real_average_rating(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
) -> None:
    # Arrange: 20 ratings summing to 70.0 -> site average C = 3.5.
    popular = create_album(title="Popular")
    lucky = create_album(title="Lucky")
    filler = create_album(title="Filler")
    for score in [5.0] * 8 + [4.5] * 2:
        create_rating(album_id=popular.id, score=score)
    create_rating(album_id=lucky.id, score=5.0)
    for score in [2.0] * 5 + [1.5] * 4:
        create_rating(album_id=filler.id, score=score)

    # Act
    response = client.get("/api/rankings")

    # Assert
    assert response.status_code == 200
    items = response.json()["items"]
    assert [
        (item["album"]["title"], item["ranking_score"], item["album"]["average_rating"])
        for item in items
    ] == [
        ("Popular", 4.43, 4.9),
        ("Lucky", 3.75, 5.0),
        ("Filler", 2.39, 1.8),
    ]


def test_rankings_round_half_up_at_two_decimal_midpoint(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
) -> None:
    # Arrange: 27 ratings summing to 94.5 -> C = 3.5.
    # Boundary album: (35.0 + 5 * 3.5) / (15 + 5) = 52.5 / 20 = 2.625 -> 2.63
    # (even hundredths digit: fails under both ROUND_HALF_EVEN and Python's round()).
    boundary = create_album(title="Boundary")
    other = create_album(title="Other")
    for score in [2.5] * 10 + [2.0] * 5:
        create_rating(album_id=boundary.id, score=score)
    for score in [5.0] * 11 + [4.5]:
        create_rating(album_id=other.id, score=score)

    # Act
    response = client.get("/api/rankings")

    # Assert
    assert response.status_code == 200
    items = response.json()["items"]
    assert [
        (item["album"]["title"], item["ranking_score"], item["album"]["average_rating"])
        for item in items
    ] == [
        ("Other", 4.53, 5.0),
        ("Boundary", 2.63, 2.3),
    ]


@pytest.mark.parametrize(
    "params",
    [
        {"genre": "Jazz"},
        {"year_from": 1959},
        {"year_to": 1960},
        {"genre": "Jazz", "year_from": 1959, "year_to": 1960},
    ],
    ids=["genre", "year_from", "year_to", "combined"],
)
def test_rankings_use_site_wide_average_when_filtered(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
    params: dict[str, str | int],
) -> None:
    # Arrange: global C = (1.5 + 5.0 + 1.0) / 3 = 2.5 -> Jazz score = (5.0 + 12.5) / 6 = 2.92.
    older = create_album(title="Elvis Presley", genres=["Rock"], year=1956)
    jazz = create_album(title="Kind of Blue", genres=["Jazz"], year=1959)
    rock = create_album(title="Nevermind", genres=["Rock"], year=1991)
    create_rating(album_id=older.id, score=1.5)
    create_rating(album_id=jazz.id, score=5.0)
    create_rating(album_id=rock.id, score=1.0)

    # Act
    response = client.get("/api/rankings", params=params)

    # Assert
    assert response.status_code == 200
    first = response.json()["items"][0]
    assert first["album"]["title"] == "Kind of Blue"
    assert first["ranking_score"] == 2.92


def test_rankings_break_rounded_score_ties_by_higher_rating_count(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
) -> None:
    # Arrange: 19 ratings summing to 57.0 -> C = 3.0.
    # More Votes: (38.5 + 15.0) / 15 = 3.5666... -> 3.57 (10 ratings).
    # Fewer Votes: (10.0 + 15.0) / 7 = 3.5714... -> 3.57 (2 ratings).
    # More Votes has a lower unrounded score, so it only wins when sorting by the rounded score.
    fewer = create_album(title="A Fewer Votes")
    more = create_album(title="Z More Votes")
    filler = create_album(title="Filler")
    for score in [5.0, 5.0]:
        create_rating(album_id=fewer.id, score=score)
    for score in [4.0] * 7 + [3.5] * 3:
        create_rating(album_id=more.id, score=score)
    for score in [1.5] * 3 + [1.0] * 4:
        create_rating(album_id=filler.id, score=score)

    # Act
    response = client.get("/api/rankings")

    # Assert
    assert response.status_code == 200
    items = response.json()["items"]
    assert [
        (item["album"]["title"], item["ranking_score"], item["rating_count"]) for item in items
    ] == [
        ("Z More Votes", 3.57, 10),
        ("A Fewer Votes", 3.57, 2),
        ("Filler", 1.96, 7),
    ]


def test_rankings_break_remaining_ties_by_title_without_capitals_and_accents_then_id(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
) -> None:
    # Arrange
    album_five = create_album(id=5, title="abc")
    others = [create_album(title=title) for title in ["zeta", "África", "Übersee"]]
    album_two = create_album(id=2, title="ABC")
    for album in [album_five, *others, album_two]:
        create_rating(album_id=album.id, score=4.0)

    # Act
    response = client.get("/api/rankings")

    # Assert
    assert response.status_code == 200
    assert titles(response) == ["ABC", "abc", "África", "Übersee", "zeta"]
    assert [item["album"]["id"] for item in response.json()["items"][:2]] == [2, 5]


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({}, ["A", "B", "C", "D", "No Year"]),
        ({"genre": "Jazz"}, ["A", "B", "No Year"]),
        ({"genre": "jazz"}, []),
        ({"year_from": 1960}, ["B", "C", "D"]),
        ({"year_to": 1960}, ["A", "B"]),
        ({"year_from": 1959, "year_to": 1960}, ["A", "B"]),
        ({"year_from": 1960, "year_to": 1960}, ["B"]),
        ({"genre": "Jazz", "year_from": 1959, "year_to": 1960}, ["A", "B"]),
        ({"genre": "Rock", "year_from": 1961, "year_to": 1970}, ["C"]),
    ],
    ids=[
        "no filters includes null year",
        "exact genre",
        "genre is case-sensitive",
        "year_from inclusive excludes null year",
        "year_to inclusive excludes null year",
        "year range inclusive",
        "single year range",
        "genre and year range",
        "all filters combined",
    ],
)
def test_rankings_match_genre_and_year_filters(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
    params: dict[str, str | int],
    expected: list[str],
) -> None:
    # Arrange
    albums = [
        create_album(title="A", genres=["Jazz"], year=1959),
        create_album(title="B", genres=["Jazz", "Rock"], year=1960),
        create_album(title="C", genres=["Rock"], year=1965),
        create_album(title="D", genres=["Electronic"], year=1980),
        create_album(title="No Year", genres=["Jazz"], year=None),
    ]
    for album in albums:
        create_rating(album_id=album.id, score=4.0)

    # Act
    response = client.get("/api/rankings", params=params)

    # Assert
    assert response.status_code == 200
    assert titles(response) == expected
    assert response.json()["total"] == len(expected)


@pytest.mark.parametrize(
    ("year_from", "year_to"),
    [(1970, 1960), (2**63 + 5, 2**63 + 1)],
    ids=["normal years", "both above sqlite max int"],
)
def test_rankings_are_empty_when_year_from_exceeds_year_to(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
    year_from: int,
    year_to: int,
) -> None:
    # Arrange
    album = create_album(title="Kind of Blue", year=1965)
    create_rating(album_id=album.id, score=4.0)

    # Act
    response = client.get("/api/rankings", params={"year_from": year_from, "year_to": year_to})

    # Assert
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"year_from": 2**63}, []),
        ({"year_to": -(2**63) - 1}, []),
        ({"year_from": -(2**63) - 1}, ["Max Year", "Min Year"]),
        ({"year_to": 2**63}, ["Max Year", "Min Year"]),
    ],
    ids=[
        "year_from above sqlite max",
        "year_to below sqlite min",
        "year_from below sqlite min excludes null year",
        "year_to above sqlite max excludes null year",
    ],
)
def test_rankings_handle_sqlite_integer_bounds_for_years(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
    params: dict[str, int],
    expected: list[str],
) -> None:
    # Arrange
    for title, year in [
        ("Max Year", 2**63 - 1),
        ("Min Year", -(2**63)),
        ("No Year", None),
    ]:
        album = create_album(title=title, year=year)
        create_rating(album_id=album.id, score=4.0)

    # Act
    response = client.get("/api/rankings", params=params)

    # Assert
    assert response.status_code == 200
    assert titles(response) == expected
    assert response.json()["total"] == len(expected)


@pytest.mark.parametrize(
    "page_number",
    [99999999999999999999, 9223372036854775807],
    ids=["above sqlite max", "sqlite max offset overflow"],
)
def test_rankings_return_empty_page_when_page_is_too_large_for_sqlite(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
    page_number: int,
) -> None:
    # Arrange
    album = create_album(title="Kind of Blue", year=1959)
    create_rating(album_id=album.id, score=4.0)

    # Act
    response = client.get("/api/rankings", params={"page": page_number})

    # Assert
    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "total": 1,
        "page": page_number,
        "page_size": 20,
    }


@pytest.mark.parametrize(
    ("page_number", "expected_positions", "expected_titles"),
    [
        (1, [1, 2], ["A", "B"]),
        (2, [3, 4], ["C", "D"]),
        (3, [5], ["E"]),
        (4, [], []),
    ],
)
def test_rankings_split_into_pages_with_continuous_positions(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
    page_number: int,
    expected_positions: list[int],
    expected_titles: list[str],
) -> None:
    # Arrange
    for title in "ABCDE":
        album = create_album(title=title)
        create_rating(album_id=album.id, score=4.0)

    # Act
    response = client.get("/api/rankings", params={"page": page_number, "page_size": 2})

    # Assert
    assert response.status_code == 200
    body = response.json()
    assert [item["position"] for item in body["items"]] == expected_positions
    assert titles(response) == expected_titles
    assert body["total"] == 5
    assert body["page"] == page_number
    assert body["page_size"] == 2


def test_rankings_start_second_default_page_at_position_21(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
) -> None:
    # Arrange
    for number in range(1, 22):
        album = create_album(title=f"Album {number:02d}")
        create_rating(album_id=album.id, score=4.0)

    # Act
    response = client.get("/api/rankings", params={"page": 2})

    # Assert
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 21
    assert len(body["items"]) == 1
    assert body["items"][0]["position"] == 21
    assert body["items"][0]["album"]["title"] == "Album 21"


def test_rankings_accept_the_largest_page_size(client: TestClient) -> None:
    # Act
    response = client.get("/api/rankings", params={"page_size": 100})

    # Assert
    assert response.status_code == 200


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("year_from", "abc"),
        ("year_to", "abc"),
        ("page", "0"),
        ("page", "abc"),
        ("page_size", "0"),
        ("page_size", "101"),
        ("page_size", "abc"),
    ],
)
def test_rankings_are_rejected_when_a_parameter_is_invalid(
    client: TestClient, name: str, value: str
) -> None:
    # Act
    response = client.get("/api/rankings", params={name: value})

    # Assert
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", name]
