"""Tests of the ratings of the albums."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from pytest_mock import MockerFixture
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from backend.config import Settings
from backend.db.base import Base
from backend.db.session import create_db_engine, create_session_factory
from backend.main import create_app
from backend.models import Album, Rating, User
from backend.repositories.rating import save_rating
from backend.services.passwords import hash_password

METHODS = ["PUT", "GET", "DELETE"]


def log_in(client: TestClient, user: User, password: str) -> dict[str, str]:
    """Log in and return the header that identifies the user."""
    response = client.post(
        "/api/auth/login", json={"username": user.username, "password": password}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def rate(client: TestClient, album_id: int, headers: dict[str, str], score: float) -> Response:
    """Send the user's rating of the album."""
    return client.put(f"/api/albums/{album_id}/rating", headers=headers, json={"score": score})


def read_rating(client: TestClient, album_id: int, headers: dict[str, str]) -> Response:
    """Ask for the user's rating of the album."""
    return client.get(f"/api/albums/{album_id}/rating", headers=headers)


def delete_rating(client: TestClient, album_id: int, headers: dict[str, str]) -> Response:
    """Delete the user's rating of the album."""
    return client.delete(f"/api/albums/{album_id}/rating", headers=headers)


def call_rating_endpoint(
    client: TestClient, method: str, album_id: int | str, headers: dict[str, str]
) -> Response:
    """Call one of the three endpoints; the body is valid, and only PUT reads it."""
    return client.request(
        method, f"/api/albums/{album_id}/rating", headers=headers, json={"score": 4}
    )


def count_ratings(session_factory: sessionmaker[Session]) -> int:
    """Count the ratings in the database."""
    with session_factory() as session:
        return session.scalars(select(func.count()).select_from(Rating)).one()


def read_rated_at(session_factory: sessionmaker[Session], album_id: int, user_id: int) -> datetime:
    """Read from the database when the user rated the album."""
    with session_factory() as session:
        return session.get_one(Rating, (album_id, user_id)).rated_at


def set_clock(mocker: MockerFixture, now: datetime) -> None:
    """Set the time of the next ratings; the code gets it in the time zone that it asks for."""
    mocker.patch("backend.services.ratings.datetime").now.side_effect = now.astimezone


def test_first_rating_is_saved_and_counted_with_the_earlier_ones(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
    create_user: Callable[..., User],
    user_password: str,
) -> None:
    # Arrange
    album = create_album()
    create_rating(album_id=album.id, score=3)
    headers = log_in(client, create_user(), user_password)

    # Act
    saved = rate(client, album.id, headers, 4.5)
    read = read_rating(client, album.id, headers)

    # Assert
    assert saved.status_code == 200
    assert saved.json() == {
        "album_id": album.id,
        "score": 4.5,
        "average_rating": 3.8,
        "rating_count": 2,
    }
    assert read.status_code == 200
    assert read.json() == {"score": 4.5}


def test_second_rating_replaces_the_first_when_score_is_different(
    client: TestClient,
    create_album: Callable[..., Album],
    create_user: Callable[..., User],
    user_password: str,
) -> None:
    # Arrange
    album = create_album()
    headers = log_in(client, create_user(), user_password)
    rate(client, album.id, headers, 4.5)

    # Act
    saved = rate(client, album.id, headers, 2)
    read = read_rating(client, album.id, headers)

    # Assert
    assert saved.status_code == 200
    assert saved.json() == {
        "album_id": album.id,
        "score": 2,
        "average_rating": 2,
        "rating_count": 1,
    }
    assert read.json() == {"score": 2}


def test_deleted_rating_is_no_longer_found_or_counted(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
    create_user: Callable[..., User],
    user_password: str,
) -> None:
    # Arrange
    album = create_album()
    create_rating(album_id=album.id, score=3)
    user = create_user()
    create_rating(album_id=album.id, user_id=user.id, score=5)
    headers = log_in(client, user, user_password)

    # Act
    deleted = delete_rating(client, album.id, headers)
    read = read_rating(client, album.id, headers)
    album_body = client.get(f"/api/albums/{album.id}").json()

    # Assert
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert read.status_code == 404
    assert read.json() == {"detail": "Rating not found"}
    assert album_body["average_rating"] == 3
    assert album_body["rating_count"] == 1


def test_second_delete_of_a_rating_gives_404(
    client: TestClient,
    create_album: Callable[..., Album],
    create_user: Callable[..., User],
    user_password: str,
) -> None:
    # Arrange
    album = create_album()
    headers = log_in(client, create_user(), user_password)
    rate(client, album.id, headers, 4)
    delete_rating(client, album.id, headers)

    # Act
    response = delete_rating(client, album.id, headers)

    # Assert
    assert response.status_code == 404
    assert response.json() == {"detail": "Rating not found"}


def test_ratings_of_two_users_are_independent_when_album_is_the_same(
    client: TestClient,
    create_album: Callable[..., Album],
    create_user: Callable[..., User],
    user_password: str,
) -> None:
    # Arrange
    album = create_album()
    alice = log_in(client, create_user(username="alice"), user_password)
    bob = log_in(client, create_user(username="bob"), user_password)
    rate(client, album.id, alice, 4.5)

    # Act
    bob_before_rating = read_rating(client, album.id, bob)
    rate(client, album.id, bob, 2)
    alice_after_bob_rated = read_rating(client, album.id, alice)
    bob_after_rating = read_rating(client, album.id, bob)
    delete_rating(client, album.id, bob)
    alice_after_bob_deleted = read_rating(client, album.id, alice)

    # Assert
    assert bob_before_rating.status_code == 404
    assert alice_after_bob_rated.json() == {"score": 4.5}
    assert bob_after_rating.json() == {"score": 2}
    assert alice_after_bob_deleted.json() == {"score": 4.5}


def test_first_rating_leaves_one_row_when_sent_twice_at_the_same_moment(
    client: TestClient,
    create_album: Callable[..., Album],
    create_user: Callable[..., User],
    user_password: str,
    session_factory: sessionmaker[Session],
    mocker: MockerFixture,
) -> None:
    # Arrange
    album = create_album()
    headers = log_in(client, create_user(), user_password)
    barrier = Barrier(2, timeout=10)

    def save_rating_together(
        session: Session, *, album_id: int, user_id: int, score: float, rated_at: datetime
    ) -> None:
        """Save the rating only when both requests have reached this point."""
        barrier.wait()
        save_rating(session, album_id=album_id, user_id=user_id, score=score, rated_at=rated_at)

    mocker.patch("backend.services.ratings.save_rating", save_rating_together)

    # Act
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda score: rate(client, album.id, headers, score), [4, 4.5]))

    # Assert
    assert [response.status_code for response in responses] == [200, 200]
    assert count_ratings(session_factory) == 1


def test_rated_at_is_in_utc_and_moves_forward_when_score_changes(
    client: TestClient,
    create_album: Callable[..., Album],
    create_user: Callable[..., User],
    user_password: str,
    session_factory: sessionmaker[Session],
    mocker: MockerFixture,
) -> None:
    # Arrange
    album = create_album()
    user = create_user()
    headers = log_in(client, user, user_password)

    # Act
    set_clock(mocker, datetime(2026, 1, 15, 12, 30, tzinfo=UTC))
    rate(client, album.id, headers, 4)
    created_at = read_rated_at(session_factory, album.id, user.id)
    set_clock(mocker, datetime(2026, 1, 16, 9, 0, tzinfo=UTC))
    rate(client, album.id, headers, 4.5)
    changed_at = read_rated_at(session_factory, album.id, user.id)

    # Assert
    assert created_at == datetime(2026, 1, 15, 12, 30)
    assert changed_at == datetime(2026, 1, 16, 9, 0)


def test_rated_at_does_not_change_when_the_same_score_is_sent_again(
    client: TestClient,
    create_album: Callable[..., Album],
    create_user: Callable[..., User],
    user_password: str,
    session_factory: sessionmaker[Session],
    mocker: MockerFixture,
) -> None:
    # Arrange
    album = create_album()
    user = create_user()
    headers = log_in(client, user, user_password)
    set_clock(mocker, datetime(2026, 1, 15, 12, 30, tzinfo=UTC))
    rate(client, album.id, headers, 4)
    set_clock(mocker, datetime(2026, 1, 16, 9, 0, tzinfo=UTC))

    # Act
    response = rate(client, album.id, headers, 4)

    # Assert
    assert response.status_code == 200
    assert read_rated_at(session_factory, album.id, user.id) == datetime(2026, 1, 15, 12, 30)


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


@pytest.mark.parametrize("score", [0.5, 4, 4.5, 5])
def test_rating_is_saved_when_score_is_allowed(
    score: float,
    client: TestClient,
    create_album: Callable[..., Album],
    create_user: Callable[..., User],
    user_password: str,
) -> None:
    # Arrange
    album = create_album()
    headers = log_in(client, create_user(), user_password)

    # Act
    response = rate(client, album.id, headers, score)

    # Assert
    assert response.status_code == 200
    assert response.json()["score"] == score
    assert response.json()["average_rating"] == score


# The body is raw text, because the test client cannot write NaN or \ud800.
@pytest.mark.parametrize(
    "body",
    [
        '{"score": "4"}',
        '{"score": true}',
        '{"score": null}',
        '{"score": 0}',
        '{"score": 3.3}',
        '{"score": 4.4999999999}',
        '{"score": 5.5}',
        '{"score": NaN}',
        '{"score": 1e400}',
        '{"score": [NaN]}',
        "{}",
        '{"x": NaN}',
        "NaN",
        '{"score": 4, "x": NaN}',
        r'{"score": "\ud800"}',
        r'{"score": 4, "x": "\ud800"}',
        r'{"score": 4, "\ud800": 1}',
        pytest.param(
            '{"score": 4, "x": ' + "[" * 100 + "]" * 100 + "}",
            id="101 levels in an unused field",
        ),
        pytest.param('{"score": ' + "[" * 1999 + "]" * 1999 + "}", id="2000 levels in score"),
    ],
)
def test_rating_gives_422_and_saves_nothing_when_body_is_not_valid(
    body: str,
    client: TestClient,
    create_album: Callable[..., Album],
    create_user: Callable[..., User],
    user_password: str,
    session_factory: sessionmaker[Session],
) -> None:
    # Arrange
    album = create_album()
    headers = log_in(client, create_user(), user_password)

    # Act
    response = client.put(
        f"/api/albums/{album.id}/rating",
        headers={**headers, "Content-Type": "application/json"},
        content=body,
    )

    # Assert
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert count_ratings(session_factory) == 0


@pytest.mark.parametrize("method", ["GET", "DELETE"])
def test_rating_gives_404_when_user_has_rated_only_another_album(
    method: str,
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
    create_user: Callable[..., User],
    user_password: str,
) -> None:
    # Arrange
    album = create_album()
    user = create_user()
    create_rating(user_id=user.id)
    headers = log_in(client, user, user_password)

    # Act
    response = call_rating_endpoint(client, method, album.id, headers)

    # Assert
    assert response.status_code == 404
    assert response.json() == {"detail": "Rating not found"}


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize(
    "headers", [{}, {"Authorization": "Bearer not-a-token"}], ids=["no token", "invalid token"]
)
def test_rating_gives_401_when_user_is_not_logged_in(
    method: str,
    headers: dict[str, str],
    client: TestClient,
    create_album: Callable[..., Album],
) -> None:
    # Arrange
    album = create_album()

    # Act
    response = call_rating_endpoint(client, method, album.id, headers)

    # Assert
    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize(
    "album_id", [999, 99999999999999999999], ids=["unknown", "too large for SQLite"]
)
def test_rating_gives_404_when_album_does_not_exist(
    method: str,
    album_id: int,
    client: TestClient,
    create_user: Callable[..., User],
    user_password: str,
) -> None:
    # Arrange
    headers = log_in(client, create_user(), user_password)

    # Act
    response = call_rating_endpoint(client, method, album_id, headers)

    # Assert
    assert response.status_code == 404
    assert response.json() == {"detail": "Album not found"}


@pytest.mark.parametrize("method", METHODS)
def test_rating_gives_422_when_album_id_is_not_an_integer(
    method: str,
    client: TestClient,
    create_user: Callable[..., User],
    user_password: str,
) -> None:
    # Arrange
    headers = log_in(client, create_user(), user_password)

    # Act
    response = call_rating_endpoint(client, method, "abc", headers)

    # Assert
    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "int_parsing"


def test_app_keeps_its_data_and_saves_ratings_when_database_had_no_ratings_table(
    database_url: str, tmp_path: Path, user_password: str
) -> None:
    # Arrange
    engine = create_db_engine(database_url)
    Base.metadata.create_all(
        engine, tables=[Base.metadata.tables[name] for name in ("albums", "users")]
    )
    album = Album(title="Kind of Blue", artist="Miles Davis")
    user = User(username="alice", password_hash=hash_password(user_password))
    with create_session_factory(engine)() as session:
        session.add_all([album, user])
        session.commit()
    engine.dispose()
    settings = Settings(
        database_url=database_url, frontend_dir=tmp_path / "no-build", load_seed_data=False
    )

    # Act
    with TestClient(create_app(settings)) as client:
        headers = log_in(client, user, user_password)
        current_user = client.get("/api/users/me", headers=headers)
        saved = rate(client, album.id, headers, 4.5)
        album_after = client.get(f"/api/albums/{album.id}")

    # Assert
    assert current_user.json() == {"id": user.id, "username": "alice"}
    assert saved.status_code == 200
    assert album_after.json()["title"] == "Kind of Blue"
    assert album_after.json()["average_rating"] == 4.5
