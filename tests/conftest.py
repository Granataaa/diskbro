"""Shared fixtures: an app and fake data on a temporary database, and fake outside services."""

import re
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from hashlib import sha256
from itertools import count
from pathlib import Path
from unittest.mock import MagicMock

import httpx2
import numpy as np
import pytest
from chromadb.api.types import Embeddings
from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2
from fastapi.testclient import TestClient
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from pytest_mock import MockerFixture
from sqlalchemy.orm import Session, sessionmaker

from backend.config import Settings
from backend.db.session import create_db_engine, create_session_factory
from backend.main import create_app
from backend.models import Album, Rating, User, create_tables

FAKE_TOKEN = "fake-token-123"


class FakeModel:
    """Stands for the language model: texts that share more words are closer."""

    def __init__(self) -> None:
        """Start with no words."""
        self.texts: list[str] = []
        self._positions: dict[str, int] = {}

    def __call__(self, texts: list[str]) -> Embeddings:
        """Return one vector per text, in which each different word has its own position."""
        self.texts.extend(texts)
        vectors: Embeddings = []
        for text in texts:
            vector = np.zeros(64, dtype=np.float32)
            for word in re.findall(r"\w+", text):
                vector[self._positions.setdefault(word, len(self._positions))] = 1
            vectors.append(vector)
        return vectors


@pytest.fixture(autouse=True)
def similarity_model(request: pytest.FixtureRequest, mocker: MockerFixture) -> FakeModel:
    """Fake language model, used by every app unless the test is marked real_similarity_model.

    Without it, each test that starts an app would load the real model, or download it.
    """
    model = FakeModel()
    if request.node.get_closest_marker("real_similarity_model") is None:
        mocker.patch("backend.similarity_model.load_model", return_value=model)
        mocker.patch("backend.similarity_model.save_model")
    return model


@pytest.fixture
def database_url(tmp_path: Path) -> str:
    """URL of an empty SQLite database that lives only for one test."""
    return f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture
def client(database_url: str, tmp_path: Path) -> Iterator[TestClient]:
    """HTTP client of an app on the temporary database, without a frontend build.

    The catalogue starts empty: the app does not load the seed data.
    """
    app = create_app(
        Settings(
            database_url=database_url, frontend_dir=tmp_path / "no-build", load_seed_data=False
        )
    )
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
def user_password() -> str:
    """Password of every user saved by create_user, unless a password_hash is given."""
    return "Bluetrain!"


@pytest.fixture
def create_user(session_factory: sessionmaker[Session], user_password: str) -> Callable[..., User]:
    """Function that saves a fake user, with any field given by name."""
    numbers = count(1)
    # Cheap settings keep the tests fast; a real login still works, as it reads them from the hash.
    hasher = PasswordHash((Argon2Hasher(time_cost=1, memory_cost=8, parallelism=1),))
    password_hash = hasher.hash(user_password)

    def create(**fields: object) -> User:
        """Save a user with a username unique within the test, unless one is given."""
        user = User(
            **{"username": f"user-{next(numbers)}", "password_hash": password_hash, **fields}
        )
        with session_factory() as session:
            session.add(user)
            session.commit()
        return user

    return create


@pytest.fixture
def create_rating(
    session_factory: sessionmaker[Session],
    create_album: Callable[..., Album],
    create_user: Callable[..., User],
) -> Callable[..., Rating]:
    """Function that saves a fake rating, with any field given by name."""

    def create(**fields: object) -> Rating:
        """Save a rating of a new album by a new user, unless album_id or user_id is given."""
        if "album_id" not in fields:
            fields["album_id"] = create_album().id
        if "user_id" not in fields:
            fields["user_id"] = create_user().id
        rating = Rating(
            **{"score": 4.0, "rated_at": datetime(2026, 1, 15, 12, 30, tzinfo=UTC), **fields}
        )
        with session_factory() as session:
            session.add(rating)
            session.commit()
        return rating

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


@pytest.fixture
def write_model_files(tmp_path: Path, mocker: MockerFixture) -> Callable[[str], None]:
    """Function that writes the files of the language model, all with the same content.

    Files with the content "good" are right, any other content is damaged.
    The model is looked for in a temporary folder, empty until the function is called.
    """
    download_path = tmp_path / "model"
    model_dir = download_path / "onnx"
    mocker.patch.object(ONNXMiniLM_L6_V2, "DOWNLOAD_PATH", download_path)
    mocker.patch("backend.similarity_model._MODEL_DIR", model_dir)
    good = sha256(b"good").hexdigest()
    mocker.patch(
        "backend.similarity_model._MODEL_SHA256", {"model.onnx": good, "tokenizer.json": good}
    )

    def write(content: str) -> None:
        """Write the six files that ChromaDB looks for."""
        model_dir.mkdir(parents=True, exist_ok=True)
        for name in (
            "config.json",
            "model.onnx",
            "special_tokens_map.json",
            "tokenizer_config.json",
            "tokenizer.json",
            "vocab.txt",
        ):
            (model_dir / name).write_text(content)

    return write


@pytest.fixture
def chromadb_model(
    write_model_files: Callable[[str], None], tmp_path: Path, mocker: MockerFixture
) -> MagicMock:
    """Fake of ChromaDB's own model, which downloads missing files but not damaged ones.

    The mock is called once for each download.
    """
    download = mocker.MagicMock(side_effect=lambda: write_model_files("good"))
    model_file = tmp_path / "model" / "onnx" / "model.onnx"
    model = FakeModel()

    def call(_self: ONNXMiniLM_L6_V2, texts: list[str]) -> Embeddings:
        """Download the files when they are missing, and raise when they are damaged."""
        if not model_file.exists():
            download()
        if model_file.read_text() != "good":
            raise RuntimeError("Damaged model")
        return model(texts)

    mocker.patch.object(ONNXMiniLM_L6_V2, "__call__", call)
    return download
