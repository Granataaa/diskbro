"""Tests of the seed albums loaded when the app starts."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from pytest_mock import MockerFixture
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from backend.config import Settings
from backend.main import create_app
from backend.models import Album, User
from backend.seed_data import SEED_FILE

VALID_ALBUM = {
    "title": "Kind of Blue",
    "artist": "Miles Davis",
    "year": 1959,
    "genres": ["Jazz"],
    "label": "Columbia",
    "cover_url": "https://example.com/kind-of-blue.jpg",
    "tracklist": [{"position": "A1", "title": "So What", "duration": "9:22"}],
    "discogs_id": 1365432,
}


@pytest.fixture
def seed_settings(database_url: str, tmp_path: Path) -> Settings:
    """Settings of an app on the temporary database that loads the seed data."""
    return Settings(
        database_url=database_url, frontend_dir=tmp_path / "no-build", load_seed_data=True
    )


def read_seed_file() -> list[dict[str, object]]:
    """Return the entries of the seed file, without the models under test."""
    return json.loads(SEED_FILE.read_bytes())


def read_albums(session_factory: sessionmaker[Session]) -> list[dict[str, object]]:
    """Return every saved album with all its fields, ordered by id."""
    with session_factory() as session:
        albums = session.scalars(select(Album).order_by(Album.id)).all()
    return [
        {
            "id": album.id,
            "title": album.title,
            "artist": album.artist,
            "year": album.year,
            "genres": album.genres,
            "label": album.label,
            "cover_url": album.cover_url,
            "tracklist": album.tracklist,
            "discogs_id": album.discogs_id,
        }
        for album in albums
    ]


def test_startup_saves_every_seed_album_when_database_is_empty(
    seed_settings: Settings, session_factory: sessionmaker[Session]
) -> None:
    # Act
    with TestClient(create_app(seed_settings)):
        albums = read_albums(session_factory)

    # Assert
    assert len(albums) == 100
    assert albums == [
        {"id": album_id, **entry} for album_id, entry in enumerate(read_seed_file(), start=1)
    ]


def test_album_returns_first_seed_album_when_database_was_empty(seed_settings: Settings) -> None:
    # Act
    with TestClient(create_app(seed_settings)) as client:
        response = client.get("/api/albums/1")

    # Assert
    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        **read_seed_file()[0],
        "average_rating": None,
        "rating_count": 0,
    }


def test_startup_changes_no_album_when_seed_was_already_loaded(
    seed_settings: Settings, session_factory: sessionmaker[Session]
) -> None:
    # Arrange
    with TestClient(create_app(seed_settings)):
        pass
    # A missing album also shows whether a later start adds back what is not there.
    with session_factory() as session:
        session.delete(session.get_one(Album, 50))
        session.commit()
    albums_before = read_albums(session_factory)

    # Act
    with TestClient(create_app(seed_settings)):
        albums = read_albums(session_factory)

    # Assert
    assert len(albums) == 99
    assert albums == albums_before


def test_startup_adds_no_album_when_a_user_already_added_one(
    seed_settings: Settings,
    create_album: Callable[..., Album],
    session_factory: sessionmaker[Session],
) -> None:
    # Arrange
    create_album(title="Homemade", discogs_id=None)

    # Act
    with TestClient(create_app(seed_settings)):
        albums = read_albums(session_factory)

    # Assert
    assert [album["title"] for album in albums] == ["Homemade"]


def test_startup_saves_every_seed_album_when_there_are_only_users(
    seed_settings: Settings,
    create_user: Callable[..., User],
    session_factory: sessionmaker[Session],
) -> None:
    # Arrange
    create_user()

    # Act
    with TestClient(create_app(seed_settings)):
        albums = read_albums(session_factory)

    # Assert
    assert len(albums) == 100


def test_startup_fails_and_saves_no_album_when_seed_file_is_missing(
    seed_settings: Settings,
    session_factory: sessionmaker[Session],
    tmp_path: Path,
    mocker: MockerFixture,
) -> None:
    # Arrange
    mocker.patch("backend.main.SEED_FILE", tmp_path / "missing.json")

    # Act
    with pytest.raises(FileNotFoundError), TestClient(create_app(seed_settings)):
        pass

    # Assert
    assert read_albums(session_factory) == []


def test_startup_closes_database_connections_when_it_fails(
    seed_settings: Settings, tmp_path: Path, mocker: MockerFixture
) -> None:
    # Arrange
    mocker.patch("backend.main.SEED_FILE", tmp_path / "missing.json")
    dispose = mocker.spy(Engine, "dispose")

    # Act
    with pytest.raises(FileNotFoundError), TestClient(create_app(seed_settings)):
        pass

    # Assert
    dispose.assert_called_once()


def test_startup_fails_and_saves_no_album_when_a_seed_album_lacks_a_field(
    seed_settings: Settings,
    session_factory: sessionmaker[Session],
    tmp_path: Path,
    mocker: MockerFixture,
) -> None:
    # Arrange
    album_without_title = {
        "artist": "John Coltrane",
        "year": 1965,
        "genres": ["Jazz"],
        "label": "Impulse!",
        "cover_url": None,
        "tracklist": [],
        "discogs_id": 2,
    }
    seed_file = tmp_path / "albums.json"
    seed_file.write_text(json.dumps([VALID_ALBUM, album_without_title]))
    mocker.patch("backend.main.SEED_FILE", seed_file)

    # Act
    with pytest.raises(ValidationError), TestClient(create_app(seed_settings)):
        pass

    # Assert
    assert read_albums(session_factory) == []


def test_startup_fails_and_saves_no_album_when_saving_stops_partway(
    seed_settings: Settings,
    session_factory: sessionmaker[Session],
    tmp_path: Path,
    mocker: MockerFixture,
) -> None:
    # Arrange
    # The format allows the same album twice; the database refuses the second discogs_id.
    seed_file = tmp_path / "albums.json"
    seed_file.write_text(json.dumps([VALID_ALBUM, VALID_ALBUM]))
    mocker.patch("backend.main.SEED_FILE", seed_file)

    # Act
    with pytest.raises(IntegrityError), TestClient(create_app(seed_settings)):
        pass

    # Assert
    assert read_albums(session_factory) == []


def test_startup_saves_no_album_when_load_seed_data_is_off(
    database_url: str, tmp_path: Path, session_factory: sessionmaker[Session]
) -> None:
    # Arrange
    settings = Settings(
        database_url=database_url, frontend_dir=tmp_path / "no-build", load_seed_data=False
    )

    # Act
    with TestClient(create_app(settings)):
        albums = read_albums(session_factory)

    # Assert
    assert albums == []


def test_startup_ignores_a_missing_seed_file_when_there_are_albums(
    seed_settings: Settings,
    create_album: Callable[..., Album],
    session_factory: sessionmaker[Session],
    tmp_path: Path,
    mocker: MockerFixture,
) -> None:
    # Arrange
    create_album(title="Homemade")
    mocker.patch("backend.main.SEED_FILE", tmp_path / "missing.json")

    # Act
    with TestClient(create_app(seed_settings)):
        albums = read_albums(session_factory)

    # Assert
    assert [album["title"] for album in albums] == ["Homemade"]
