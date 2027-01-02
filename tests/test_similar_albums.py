"""Tests of the similar albums: the compared text, the endpoint, and the app without a model."""

import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event
from unittest.mock import MagicMock

import chromadb
import numpy as np
import pytest
from chromadb.api.types import Embeddings
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx2 import Response
from pytest_mock import MockerFixture
from sqlalchemy.orm import Session, sessionmaker

from backend.config import Settings
from backend.main import create_app
from backend.models import Album, Rating
from backend.services.similar_albums import describe_album
from backend.similarity_model import save_model
from tests.conftest import FakeModel

NOT_AVAILABLE = {"detail": "Similar albums not available"}
WAIT_SECONDS = 5


@pytest.fixture
def settings(database_url: str, tmp_path: Path) -> Settings:
    """Settings of an app on the temporary database, for a test that starts the app itself."""
    return Settings(
        database_url=database_url, frontend_dir=tmp_path / "no-build", load_seed_data=False
    )


@pytest.fixture
def equal_model(mocker: MockerFixture) -> None:
    """Replace the model with one that finds every text equally similar."""

    def embed(texts: list[str]) -> Embeddings:
        """Return the same vector for each text."""
        return [np.ones(4, dtype=np.float32) for _ in texts]

    mocker.patch("backend.similarity_model.load_model", return_value=embed)


@pytest.fixture
def missing_model(mocker: MockerFixture) -> MagicMock:
    """Make the model impossible to load; gives the mock of `save_model`, which changes nothing."""
    mocker.patch("backend.similarity_model.load_model", side_effect=FileNotFoundError)
    return mocker.patch("backend.similarity_model.save_model")


@pytest.fixture
def endless_download(missing_model: MagicMock) -> Iterator[Event]:
    """Make the download last until the test is over; gives the event set when it ends."""
    release = Event()
    ended = Event()

    def download() -> None:
        """Wait for the end of the test. The limit is for an app that waits for the download."""
        release.wait(2 * WAIT_SECONDS)
        ended.set()

    missing_model.side_effect = download
    yield ended
    release.set()


def get_similar(client: TestClient, album_id: object, **params: object) -> Response:
    """Ask for the albums similar to one."""
    return client.get(
        f"/api/albums/{album_id}/similar", params={key: str(params[key]) for key in params}
    )


def read_ids(response: Response) -> list[int]:
    """Return the ids of the albums in a good answer."""
    assert response.status_code == 200
    return [album["id"] for album in response.json()]


def wait_for_success(client: TestClient, album_id: int) -> Response:
    """Repeat the request while it gives a 503, for a few seconds."""
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        response = get_similar(client, album_id)
        if response.status_code != 503 or time.monotonic() > deadline:
            return response
        time.sleep(0.01)


def run_in_new_process(code: str) -> subprocess.CompletedProcess[str]:
    """Run Python code in a process of its own, or raise TimeoutExpired when it does not end.

    The limit leaves time for the imports on a slow computer.
    """
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=Path(__file__).parents[1],
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.mark.parametrize(
    ("genres", "year", "expected"),
    [
        (["Rock"], 1969, "Rock music from the 1960s"),
        (["Rock"], 1970, "Rock music from the 1970s"),
        (["Rock", "Blues"], 1970, "Blues, Rock music from the 1970s"),
        (["Blues", "Rock"], 1970, "Blues, Rock music from the 1970s"),
        (["Jazz"], None, "Jazz music"),
        ([], 1959, "Music from the 1950s"),
        ([], None, None),
    ],
)
def test_description_has_sorted_genres_and_decade(
    genres: list[str], year: int | None, expected: str | None
) -> None:
    # Arrange
    album = Album(title="Any", artist="Any", genres=genres, year=year)

    # Act
    text = describe_album(album)

    # Assert
    assert text == expected


def test_model_gets_only_genres_and_decades_when_albums_have_every_field(
    client: TestClient, create_album: Callable[..., Album], similarity_model: FakeModel
) -> None:
    # Arrange
    other_fields = {
        "label": "Columbia",
        "tracklist": [{"position": "A1", "title": "So What", "duration": "9:22"}],
    }
    album = create_album(
        title="Kind of Blue", artist="Miles Davis", genres=["Jazz"], year=1959, **other_fields
    )
    create_album(title="Abbey Road", artist="Beatles", genres=["Rock"], year=1969, **other_fields)

    # Act
    response = get_similar(client, album.id)

    # Assert
    assert response.status_code == 200
    assert set(similarity_model.texts) == {"Jazz music from the 1950s", "Rock music from the 1960s"}


@pytest.mark.usefixtures("equal_model")
def test_similar_albums_go_by_year_gap_then_id_when_equally_similar(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    without_year = create_album(genres=["Jazz"], year=None)
    ten_years = create_album(genres=["Jazz"], year=1969)
    album = create_album(genres=["Jazz"], year=1959)
    two_years_after = create_album(genres=["Jazz"], year=1961)
    two_years_before = create_album(genres=["Jazz"], year=1957)
    same_year = create_album(genres=["Jazz"], year=1959)
    by_closeness = [same_year, two_years_after, two_years_before, ten_years, without_year]

    # Act
    all_albums = get_similar(client, album.id, limit=5)
    first_albums = get_similar(client, album.id, limit=3)

    # Assert
    expected = [similar.id for similar in by_closeness]
    assert read_ids(all_albums) == expected
    assert read_ids(first_albums) == expected[:3]


def test_similar_albums_go_by_year_gap_when_genres_are_in_another_order(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(genres=["Jazz", "Blues"], year=1959)
    far = create_album(genres=["Jazz", "Blues"], year=1950)
    close = create_album(genres=["Blues", "Jazz"], year=1958)

    # Act
    response = get_similar(client, album.id)

    # Assert
    assert read_ids(response) == [close.id, far.id]


@pytest.mark.usefixtures("equal_model")
def test_similar_albums_go_by_id_when_the_album_has_no_year(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"], year=None)
    others = [create_album(genres=["Jazz"], year=year) for year in (1990, None, 1959, 1975)]

    # Act
    response = get_similar(client, album.id)

    # Assert
    assert read_ids(response) == [other.id for other in others]


def test_similar_albums_put_a_closer_text_before_a_closer_year(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"], year=1959)
    close_year = create_album(genres=["Rock"], year=1960)
    close_text = create_album(genres=["Jazz"], year=1950)

    # Act
    response = get_similar(client, album.id)

    # Assert
    assert read_ids(response) == [close_text.id, close_year.id]


def test_similar_albums_are_empty_when_the_album_has_neither_genres_nor_year(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(genres=[], year=None)
    create_album(genres=["Jazz"], year=1959)

    # Act
    response = get_similar(client, album.id)

    # Assert
    assert response.status_code == 200
    assert response.json() == []


def test_similar_albums_leave_out_albums_with_neither_genres_nor_year(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"], year=1959)
    create_album(genres=[], year=None)
    other = create_album(genres=["Rock"], year=None)

    # Act
    response = get_similar(client, album.id, limit=20)

    # Assert
    assert read_ids(response) == [other.id]


def test_similar_albums_are_empty_when_the_catalogue_has_one_album(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"], year=1959)

    # Act
    response = get_similar(client, album.id)

    # Assert
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    ("params", "expected_count"), [({}, 5), ({"limit": 1}, 1), ({"limit": 20}, 20)]
)
def test_similar_albums_are_as_many_as_the_limit(
    params: dict[str, int],
    expected_count: int,
    client: TestClient,
    create_album: Callable[..., Album],
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"])
    for _ in range(21):
        create_album(genres=["Jazz"])

    # Act
    response = get_similar(client, album.id, **params)

    # Assert
    assert len(read_ids(response)) == expected_count


@pytest.mark.parametrize("limit", ["0", "21", "abc"])
def test_similar_albums_refuse_a_wrong_limit(
    limit: str, client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"])

    # Act
    response = get_similar(client, album.id, limit=limit)

    # Assert
    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["query", "limit"]]


@pytest.mark.parametrize("album_id", ["999", "9223372036854775808"])
def test_similar_albums_give_404_when_the_album_does_not_exist(
    album_id: str, client: TestClient
) -> None:
    # Act
    response = get_similar(client, album_id)

    # Assert
    assert response.status_code == 404
    assert response.json() == {"detail": "Album not found"}


def test_similar_albums_give_422_when_the_id_is_not_an_integer(client: TestClient) -> None:
    # Act
    response = get_similar(client, "abc")

    # Assert
    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["path", "id"]]


def test_similar_albums_return_only_the_summary_fields_without_login(
    client: TestClient, create_album: Callable[..., Album], create_rating: Callable[..., Rating]
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"], year=1959)
    other = create_album(
        title="Somethin' Else",
        artist="Cannonball Adderley",
        year=1958,
        genres=["Jazz"],
        label="Blue Note",
        cover_url="https://example.com/somethin-else.jpg",
        tracklist=[{"position": "A1", "title": "Autumn Leaves", "duration": "10:58"}],
        discogs_id=1234,
    )
    create_rating(album_id=other.id, score=4.5)

    # Act
    response = get_similar(client, album.id)

    # Assert
    assert "authorization" not in response.request.headers
    assert response.status_code == 200
    assert response.json() == [
        {
            "id": other.id,
            "title": "Somethin' Else",
            "artist": "Cannonball Adderley",
            "year": 1958,
            "genres": ["Jazz"],
            "cover_url": "https://example.com/somethin-else.jpg",
            "average_rating": 4.5,
        }
    ]


def test_similar_albums_include_an_album_saved_after_the_first_request(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"], year=1959)
    other = create_album(genres=["Rock"], year=1969)
    assert read_ids(get_similar(client, album.id)) == [other.id]
    new = create_album(genres=["Jazz"], year=1969)

    # Act
    of_new = get_similar(client, new.id)
    of_old = get_similar(client, album.id)

    # Assert
    assert sorted(read_ids(of_new)) == [album.id, other.id]
    assert read_ids(of_old) == [new.id, other.id]


def test_similar_albums_show_the_new_average_after_a_rating(
    client: TestClient,
    create_album: Callable[..., Album],
    create_rating: Callable[..., Rating],
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"])
    other = create_album(genres=["Jazz"])
    create_rating(album_id=other.id, score=4.0)
    assert get_similar(client, album.id).json()[0]["average_rating"] == 4.0
    create_rating(album_id=other.id, score=2.0)

    # Act
    response = get_similar(client, album.id)

    # Assert
    assert response.json()[0]["average_rating"] == 3.0


def test_similar_albums_are_right_when_the_first_requests_come_together(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    albums = [create_album(genres=["Jazz"], year=year) for year in range(1900, 2020, 10)]
    barrier = Barrier(8)

    def send(_number: int) -> Response:
        """Send a request at the same moment as the others."""
        barrier.wait(WAIT_SECONDS)
        return get_similar(client, albums[0].id, limit=20)

    # Act
    with ThreadPoolExecutor(8) as executor:
        responses = list(executor.map(send, range(8)))

    # Assert
    expected = sorted(album.id for album in albums[1:])
    assert [sorted(read_ids(response)) for response in responses] == [expected] * 8


def test_first_requests_work_when_several_apps_send_them_together() -> None:
    # Arrange: a process of its own, because only the first use of ChromaDB in a process can fail.
    code = """
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

import numpy as np

from backend.services.similar_albums import TextIndex


def embed(texts):
    return [np.ones(4, dtype=np.float32) for _ in texts]


def measure(text_index):
    barrier.wait()
    return sorted(text_index.measure_distances("Jazz music", {"Rock music"}))


patch("backend.similarity_model.load_model", return_value=embed).start()
barrier = Barrier(8)
with ThreadPoolExecutor(8) as executor:
    results = list(executor.map(measure, [TextIndex() for _ in range(8)]))
print(results == [["Rock music"]] * 8)
"""

    # Act
    result = run_in_new_process(code)

    # Assert
    assert (result.returncode, result.stdout.strip()) == (0, "True"), result.stderr


def test_similar_albums_come_from_the_own_database_when_two_apps_run(tmp_path: Path) -> None:
    # Arrange
    def build_app(name: str) -> TestClient:
        """Return the client of an app on its own database."""
        return TestClient(
            create_app(
                Settings(
                    database_url=f"sqlite:///{tmp_path / name}.db",
                    frontend_dir=tmp_path / "no-build",
                    load_seed_data=False,
                )
            )
        )

    def save(client: TestClient, *genres: str) -> None:
        """Save one album of 1959 for each genre, with ids from 1."""
        assert isinstance(client.app, FastAPI)
        session_factory: sessionmaker[Session] = client.app.state.session_factory
        with session_factory() as session:
            for genre in genres:
                session.add(Album(title=genre, artist="Fake Artist", genres=[genre], year=1959))
                session.flush()
            session.commit()

    # Act
    with build_app("first") as first, build_app("second") as second:
        save(first, "Jazz", "Rock", "Jazz")
        save(second, "Pop", "Pop", "Blues", "Jazz")
        first_response = get_similar(first, 1)
        second_response = get_similar(second, 1)

    # Assert
    assert [album["title"] for album in first_response.json()] == ["Jazz", "Rock"]
    assert [album["title"] for album in second_response.json()] == ["Pop", "Blues", "Jazz"]


@pytest.mark.usefixtures("missing_model")
def test_similar_albums_give_503_when_the_model_cannot_be_loaded(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"])
    create_album(genres=["Jazz"])

    # Act
    response = get_similar(client, album.id)

    # Assert
    assert response.status_code == 503
    assert response.json() == NOT_AVAILABLE


@pytest.mark.usefixtures("missing_model")
@pytest.mark.parametrize("path", ["/api/health", "/api/albums"])
def test_other_endpoints_work_when_the_model_cannot_be_loaded(
    path: str, client: TestClient
) -> None:
    # Act
    response = client.get(path)

    # Assert
    assert response.status_code == 200


@pytest.mark.usefixtures("missing_model")
@pytest.mark.parametrize(
    ("album_id", "limit", "expected_status"),
    [("999", "5", 404), ("9223372036854775808", "5", 404), ("abc", "5", 422), ("1", "21", 422)],
)
def test_similar_albums_give_the_same_errors_when_the_model_cannot_be_loaded(
    album_id: str,
    limit: str,
    expected_status: int,
    client: TestClient,
    create_album: Callable[..., Album],
) -> None:
    # Arrange
    create_album(genres=["Jazz"])
    create_album(genres=["Jazz"])

    # Act
    response = get_similar(client, album_id, limit=limit)

    # Assert
    assert response.status_code == expected_status


@pytest.mark.usefixtures("missing_model")
def test_similar_albums_are_empty_without_genres_and_year_when_the_model_cannot_be_loaded(
    client: TestClient, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(genres=[], year=None)
    create_album(genres=["Jazz"], year=1959)

    # Act
    response = get_similar(client, album.id)

    # Assert
    assert response.status_code == 200
    assert response.json() == []


def test_model_download_starts_with_the_app_when_the_model_is_missing(
    settings: Settings, missing_model: MagicMock
) -> None:
    # Arrange
    started = Event()
    missing_model.side_effect = started.set

    # Act
    with TestClient(create_app(settings)):
        has_started = started.wait(WAIT_SECONDS)

    # Assert
    assert has_started


def test_app_does_not_wait_when_the_model_download_never_ends(
    settings: Settings, endless_download: Event, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"])
    create_album(genres=["Jazz"])

    # Act
    with TestClient(create_app(settings)) as client:
        similar = get_similar(client, album.id)
        albums = client.get("/api/albums")

    # Assert
    assert not endless_download.is_set()
    assert similar.status_code == 503
    assert albums.status_code == 200


def test_process_ends_when_the_model_download_never_ends() -> None:
    # Arrange: a process of its own, because stopping an app in a test does not end the process.
    code = """
from threading import Event
from unittest.mock import patch

from backend.services.similar_albums import TextIndex

started = Event()


def download():
    started.set()
    Event().wait()


patch("backend.similarity_model.load_model", side_effect=FileNotFoundError).start()
patch("backend.similarity_model.save_model", download).start()
TextIndex().start()
print("started" if started.wait(5) else "not started")
"""

    # Act
    result = run_in_new_process(code)

    # Assert
    assert (result.returncode, result.stdout.strip()) == (0, "started"), result.stderr


def test_app_leaves_no_texts_in_memory_when_it_stops(
    settings: Settings, create_album: Callable[..., Album]
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"])
    create_album(genres=["Rock"])
    chromadb_client = chromadb.EphemeralClient()
    before = chromadb_client.count_collections()

    # Act
    with TestClient(create_app(settings)) as client:
        get_similar(client, album.id)
        running = chromadb_client.count_collections()

    # Assert
    assert running == before + 1
    assert chromadb_client.count_collections() == before


def test_similar_albums_request_downloads_the_model_again_after_a_failure(
    settings: Settings,
    mocker: MockerFixture,
    similarity_model: FakeModel,
    create_album: Callable[..., Album],
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"])
    other = create_album(genres=["Jazz"])
    load = mocker.patch("backend.similarity_model.load_model", side_effect=FileNotFoundError)

    def download() -> None:
        """Fail the first time, then make the model available."""
        if save.call_count == 1:
            raise OSError("No network")
        load.side_effect = None
        load.return_value = similarity_model

    save = mocker.patch("backend.similarity_model.save_model", side_effect=download)

    # Act
    with TestClient(create_app(settings)) as client:
        response = wait_for_success(client, album.id)

    # Assert
    assert read_ids(response) == [other.id]
    assert save.call_count == 2


@pytest.mark.real_similarity_model
def test_similar_albums_work_again_by_themselves_when_the_saved_model_is_cut(
    settings: Settings,
    write_model_files: Callable[[str], None],
    chromadb_model: MagicMock,
    create_album: Callable[..., Album],
) -> None:
    # Arrange
    album = create_album(genres=["Jazz"])
    other = create_album(genres=["Jazz"])
    write_model_files("cut")

    # Act
    with TestClient(create_app(settings)) as client:
        response = wait_for_success(client, album.id)

    # Assert
    assert read_ids(response) == [other.id]
    chromadb_model.assert_called_once_with()


@pytest.mark.real_similarity_model
def test_similar_albums_put_the_same_genre_first_with_the_real_model(
    settings: Settings, create_album: Callable[..., Album]
) -> None:
    # Arrange
    jazz = create_album(genres=["Jazz"], year=1959)
    # A closer year and a lower id: only the model can put it last.
    hip_hop = create_album(genres=["Hip Hop"], year=1959)
    later_jazz = create_album(genres=["Jazz"], year=1975)
    save_model()

    # Act
    with TestClient(create_app(settings)) as client:
        response = get_similar(client, jazz.id)

    # Assert
    assert read_ids(response) == [later_jazz.id, hip_hop.id]
