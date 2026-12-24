"""Shared fixtures: an app and fake albums on a temporary SQLite database, and a fake Discogs."""

from collections.abc import Callable, Iterator
from itertools import count
from pathlib import Path
from unittest.mock import MagicMock

import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_mock import MockerFixture
from sqlalchemy.orm import Session, sessionmaker

from backend.config import Settings
from backend.db.session import create_db_engine, create_session_factory
from backend.main import create_app
from backend.models import Album, create_tables

FAKE_TOKEN = "fake-token-123"


@pytest.fixture
def database_url(tmp_path: Path) -> str:
    """URL of an empty SQLite database that lives only for one test."""
    return f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture
def client(database_url: str, tmp_path: Path) -> Iterator[TestClient]:
    """HTTP client of an app on the temporary database, without a frontend build."""
    app = create_app(Settings(database_url=database_url, frontend_dir=tmp_path / "no-build"))
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def session_factory(database_url: str) -> Iterator[sessionmaker[Session]]:
    """Session factory of a temporary database with every table created."""
    engine = create_db_engine(database_url)
    create_tables(engine)
    yield create_session_factory(engine)
    engine.dispose()


@pytest.fixture
def create_album(session_factory: sessionmaker[Session]) -> Callable[..., Album]:
    """Function that saves a fake album, with any field given by name."""
    numbers = count(1)

    def create(**fields: object) -> Album:
        """Save an album with a title unique within the test, unless one is given."""
        album = Album(**{"title": f"Album {next(numbers)}", "artist": "Fake Artist", **fields})
        with session_factory() as session:
            session.add(album)
            session.commit()
        return album

    return create


@pytest.fixture
def discogs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> MagicMock:
    """Fake Discogs: replaces the network, with a fake token and no `.env`."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DISKBRO_DISCOGS_TOKEN", FAKE_TOKEN)
    return mocker.patch.object(httpx2.HTTPTransport, "handle_request")


@pytest.fixture
def sleep(mocker: MockerFixture) -> MagicMock:
    """Fake `time.sleep`, so that no test really waits."""
    return mocker.patch("backend.discogs.time.sleep")
