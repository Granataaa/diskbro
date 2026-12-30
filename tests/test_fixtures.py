"""Tests of the shared fixtures: the app of the client and the fake data."""

from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pwdlib import PasswordHash
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from backend.models import Album, Rating, Track, User


def test_client_app_starts_with_no_albums(client: TestClient) -> None:
    # Arrange
    assert isinstance(client.app, FastAPI)
    app_session_factory: sessionmaker[Session] = client.app.state.session_factory

    # Act
    with app_session_factory() as session:
        albums = session.scalars(select(Album)).all()

    # Assert
    assert albums == []


def test_create_album_saves_album_when_called_without_arguments(
    create_album: Callable[..., Album], session_factory: sessionmaker[Session]
) -> None:
    # Act
    album = create_album()

    # Assert
    assert isinstance(album.id, int)
    with session_factory() as session:
        saved = session.get_one(Album, album.id)
    assert saved.title == album.title
    assert saved.artist == album.artist


def test_create_album_keeps_model_defaults_when_fields_are_not_given(
    create_album: Callable[..., Album],
) -> None:
    # Act
    album = create_album()

    # Assert
    assert album.year is None
    assert album.label is None
    assert album.cover_url is None
    assert album.discogs_id is None
    assert album.genres == []
    assert album.tracklist == []


def test_create_album_saves_every_field_when_all_are_given(
    create_album: Callable[..., Album], session_factory: sessionmaker[Session]
) -> None:
    # Arrange
    tracklist: list[Track] = [
        {"position": "A1", "title": "So What", "duration": "9:22"},
        {"position": "A2", "title": "Freddie Freeloader", "duration": None},
    ]

    # Act
    album = create_album(
        title="Kind of Blue",
        artist="Miles Davis",
        year=1959,
        genres=["Jazz", "Blues"],
        label="Columbia",
        cover_url="https://example.com/kind-of-blue.jpg",
        tracklist=tracklist,
        discogs_id=123,
    )

    # Assert
    with session_factory() as session:
        saved = session.get_one(Album, album.id)
    for result in (album, saved):
        assert result.title == "Kind of Blue"
        assert result.artist == "Miles Davis"
        assert result.year == 1959
        assert result.genres == ["Jazz", "Blues"]
        assert result.label == "Columbia"
        assert result.cover_url == "https://example.com/kind-of-blue.jpg"
        assert result.tracklist == [
            {"position": "A1", "title": "So What", "duration": "9:22"},
            {"position": "A2", "title": "Freddie Freeloader", "duration": None},
        ]
        assert result.discogs_id == 123


def test_create_album_gives_different_titles_when_called_twice(
    create_album: Callable[..., Album],
) -> None:
    # Act
    first = create_album()
    second = create_album()

    # Assert
    assert first.id != second.id
    assert first.title.strip().casefold() != second.title.strip().casefold()


def test_create_album_is_visible_to_the_app_of_the_client(
    create_album: Callable[..., Album], client: TestClient
) -> None:
    # Arrange
    assert isinstance(client.app, FastAPI)
    app_session_factory: sessionmaker[Session] = client.app.state.session_factory

    # Act
    album = create_album()

    # Assert
    with app_session_factory() as session:
        saved = session.get_one(Album, album.id)
    assert saved.title == album.title


def test_create_user_saves_user_with_the_shared_password_when_called_without_arguments(
    create_user: Callable[..., User],
    user_password: str,
    session_factory: sessionmaker[Session],
) -> None:
    # Act
    user = create_user()

    # Assert
    assert isinstance(user.id, int)
    with session_factory() as session:
        saved = session.get_one(User, user.id)
    assert saved.username == user.username
    assert PasswordHash.recommended().verify(user_password, saved.password_hash)


def test_create_user_saves_every_field_when_all_are_given(
    create_user: Callable[..., User], session_factory: sessionmaker[Session]
) -> None:
    # Act
    user = create_user(username="Alice", password_hash="fake-hash")

    # Assert
    with session_factory() as session:
        saved = session.get_one(User, user.id)
    for result in (user, saved):
        assert result.username == "Alice"
        assert result.password_hash == "fake-hash"


def test_create_user_gives_different_usernames_when_called_twice(
    create_user: Callable[..., User],
) -> None:
    # Act
    first = create_user()
    second = create_user()

    # Assert
    assert first.id != second.id
    assert first.username.casefold() != second.username.casefold()


def test_create_rating_saves_rating_of_new_album_and_user_when_called_without_arguments(
    create_rating: Callable[..., Rating], session_factory: sessionmaker[Session]
) -> None:
    # Act
    rating = create_rating()

    # Assert
    with session_factory() as session:
        saved = session.get_one(Rating, (rating.album_id, rating.user_id))
        album = session.get(Album, rating.album_id)
        user = session.get(User, rating.user_id)
    assert saved.score == 4.0
    assert saved.rated_at == datetime(2026, 1, 15, 12, 30)
    assert album is not None
    assert user is not None


def test_create_rating_saves_every_field_when_all_are_given(
    create_rating: Callable[..., Rating],
    create_album: Callable[..., Album],
    create_user: Callable[..., User],
    session_factory: sessionmaker[Session],
) -> None:
    # Arrange
    album = create_album()
    user = create_user()

    # Act
    create_rating(
        album_id=album.id,
        user_id=user.id,
        score=2.5,
        rated_at=datetime(2025, 6, 1, 8, 0, tzinfo=UTC),
    )

    # Assert
    with session_factory() as session:
        saved = session.get_one(Rating, (album.id, user.id))
        album_count = session.scalar(select(func.count()).select_from(Album))
        user_count = session.scalar(select(func.count()).select_from(User))
    assert saved.score == 2.5
    assert saved.rated_at == datetime(2025, 6, 1, 8, 0)
    assert album_count == 1
    assert user_count == 1


def test_create_rating_gives_different_users_when_called_twice_for_the_same_album(
    create_rating: Callable[..., Rating], create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album()

    # Act
    first = create_rating(album_id=album.id)
    second = create_rating(album_id=album.id)

    # Assert
    assert first.album_id == album.id
    assert second.album_id == album.id
    assert first.user_id != second.user_id
