"""Tests of the Discogs import script, with fake answers and temporary files."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import httpx2
import pytest

from backend.discogs_import import main
from tests.conftest import FAKE_TOKEN

OLD_SEED_FILE = b"old seed file\r\n"

pytestmark = pytest.mark.usefixtures("discogs", "sleep")


def raw_track(position: str, title: str, duration: str = "3:45") -> dict[str, Any]:
    """Return a track as Discogs sends it."""
    return {"type_": "track", "position": position, "title": title, "duration": duration}


def raw_group(title: str, *sub_tracks: dict[str, Any], duration: str = "") -> dict[str, Any]:
    """Return a group of tracks as Discogs sends it."""
    group = {"type_": "index", "position": "", "title": title, "duration": duration}
    return {**group, "sub_tracks": list(sub_tracks)}


def raw_artists(*names_and_joins: tuple[str, str]) -> list[dict[str, str]]:
    """Return the artists of a release as Discogs sends them."""
    return [{"name": name, "anv": "Other Name", "join": join} for name, join in names_and_joins]


def raw_release(release_id: int, **fields: object) -> dict[str, Any]:
    """Return a valid release as Discogs sends it, with any field given by name."""
    return {
        "id": release_id,
        "master_id": 5460,
        "title": f"Album {release_id}",
        "artists": raw_artists(("Fake Artist", "")),
        "year": 1959,
        "genres": ["Jazz"],
        "labels": [{"name": "Fake Label"}],
        "images": [{"type": "primary", "uri": "https://i.discogs.com/cover"}],
        "tracklist": [raw_track("A1", "Fake Track")],
        **fields,
    }


def release_without(field: str) -> dict[str, Any]:
    """Return release 2 without one of its fields."""
    release = raw_release(2)
    del release[field]
    return release


def web_page() -> httpx2.Response:
    """Return the kind of answer that Discogs can give during maintenance."""
    return httpx2.Response(200, html="<h1>Maintenance</h1>")


@pytest.fixture
def list_file(tmp_path: Path) -> Path:
    """List of three albums, with the release ids 1, 2 and 3."""
    file = tmp_path / "album_list.json"
    entries = [
        {"release_id": number, "artist": "Fake Artist", "title": f"Album {number}"}
        for number in (1, 2, 3)
    ]
    file.write_text(json.dumps(entries), encoding="utf-8")
    return file


@pytest.fixture
def seed_file(tmp_path: Path) -> Path:
    """Seed file of an earlier run."""
    file = tmp_path / "albums.json"
    file.write_bytes(OLD_SEED_FILE)
    return file


@pytest.fixture
def import_release(discogs: MagicMock, tmp_path: Path) -> Callable[..., dict[str, Any]]:
    """Function that imports one release, with any raw field given by name."""

    def run(**fields: object) -> dict[str, Any]:
        """Import the release and return the album saved in the seed file."""
        list_file, seed_file = tmp_path / "one_album.json", tmp_path / "one_seed.json"
        list_file.write_text('[{"release_id": 1, "artist": "A", "title": "T"}]', encoding="utf-8")
        discogs.side_effect = [httpx2.Response(200, json=raw_release(1, **fields))]
        assert main(list_file, seed_file) == 0
        [album] = json.loads(seed_file.read_bytes())
        return album

    return run


def test_import_saves_the_fields_of_the_album(
    import_release: Callable[..., dict[str, Any]],
) -> None:
    # Act
    album = import_release()

    # Assert
    assert album == {
        "title": "Album 1",
        "artist": "Fake Artist",
        "year": 1959,
        "genres": ["Jazz"],
        "label": "Fake Label",
        "cover_url": "https://i.discogs.com/cover",
        "tracklist": [{"position": "A1", "title": "Fake Track", "duration": "3:45"}],
        "discogs_id": 1,
    }


def test_import_saves_null_when_year_and_duration_are_unknown(
    import_release: Callable[..., dict[str, Any]],
) -> None:
    # Act
    album = import_release(year=0, tracklist=[raw_track("A1", "Fake Track", duration="")])

    # Assert
    assert album["year"] is None
    assert album["tracklist"][0]["duration"] is None


def test_import_saves_only_real_tracks_in_discogs_order(
    import_release: Callable[..., dict[str, Any]],
) -> None:
    # Arrange
    medley = raw_group("Medley", raw_track("A2.a", "Two"), raw_track("A2.b", "Three", ""))
    heading = {"type_": "heading", "position": "", "title": "Side B", "duration": ""}

    # Act
    album = import_release(
        tracklist=[raw_track("A1", "One"), medley, heading, raw_track("B1", "Four")]
    )

    # Assert
    assert album["tracklist"] == [
        {"position": "A1", "title": "One", "duration": "3:45"},
        {"position": "A2.a", "title": "Medley: Two", "duration": "3:45"},
        {"position": "A2.b", "title": "Medley: Three", "duration": None},
        {"position": "B1", "title": "Four", "duration": "3:45"},
    ]


def test_import_does_not_save_the_duration_of_a_group(
    import_release: Callable[..., dict[str, Any]],
) -> None:
    # Arrange
    group = raw_group("Medley", raw_track("A1.a", "One", ""), duration="9:59")

    # Act
    album = import_release(tracklist=[group])

    # Assert
    assert album["tracklist"] == [{"position": "A1.a", "title": "Medley: One", "duration": None}]


def test_import_adds_no_second_colon_when_group_name_ends_with_one(
    import_release: Callable[..., dict[str, Any]],
) -> None:
    # Act
    album = import_release(tracklist=[raw_group("Midway Scene:", raw_track("A1", "Oh You"))])

    # Assert
    assert album["tracklist"][0]["title"] == "Midway Scene: Oh You"


@pytest.mark.parametrize(
    ("artists", "expected"),
    [
        (raw_artists(("A", ","), ("B", "")), "A, B"),
        (raw_artists(("A", "And"), ("B", "")), "A And B"),
        (raw_artists(("A", ""), ("B", "")), "A, B"),
        (raw_artists(("Name (2)", "")), "Name"),
        (raw_artists(("A (4)", ","), ("B", "")), "A, B"),
        (raw_artists(("A", "&"), ("B (3)", ","), ("C", "And")), "A & B, C"),
    ],
)
def test_import_joins_artists_without_their_numbers(
    import_release: Callable[..., dict[str, Any]], artists: list[dict[str, str]], expected: str
) -> None:
    # Act
    album = import_release(artists=artists)

    # Assert
    assert album["artist"] == expected


@pytest.mark.parametrize(
    ("labels", "expected"),
    [
        (["X (3)", "Y"], "X"),
        (["Not On Label"], None),
        (["Not On Label (Radiohead Self-released)"], None),
        ([], None),
    ],
)
def test_import_saves_the_first_label(
    import_release: Callable[..., dict[str, Any]], labels: list[str], expected: str | None
) -> None:
    # Act
    album = import_release(labels=[{"name": name} for name in labels])

    # Assert
    assert album["label"] == expected


@pytest.mark.parametrize(
    ("image_types", "expected"),
    [
        (["secondary", "primary"], "https://i.discogs.com/1"),
        (["secondary", "secondary"], "https://i.discogs.com/0"),
        ([], None),
    ],
)
def test_import_saves_the_address_of_the_best_cover(
    import_release: Callable[..., dict[str, Any]], image_types: list[str], expected: str | None
) -> None:
    # Arrange
    images = [
        {"type": kind, "uri": f"https://i.discogs.com/{index}", "uri150": "https://small"}
        for index, kind in enumerate(image_types)
    ]

    # Act
    album = import_release(images=images)

    # Assert
    assert album["cover_url"] == expected


def test_import_saves_no_cover_when_discogs_sends_no_images_field(
    discogs: MagicMock, list_file: Path, seed_file: Path
) -> None:
    # Arrange
    discogs.side_effect = [
        httpx2.Response(200, json=raw_release(1)),
        httpx2.Response(200, json=release_without("images")),
        httpx2.Response(200, json=raw_release(3)),
    ]

    # Act
    main(list_file, seed_file)

    # Assert
    assert json.loads(seed_file.read_bytes())[1]["cover_url"] is None


def test_import_removes_spaces_around_texts(
    import_release: Callable[..., dict[str, Any]],
) -> None:
    # Act
    album = import_release(tracklist=[raw_track("A1", "Snap Out Of It ")])

    # Assert
    assert album["tracklist"][0]["title"] == "Snap Out Of It"


def test_import_writes_readable_text_with_unix_line_endings(
    discogs: MagicMock, list_file: Path, seed_file: Path
) -> None:
    # Arrange
    discogs.side_effect = [
        httpx2.Response(200, json=raw_release(number, artists=raw_artists(("Björk", ""))))
        for number in (1, 2, 3)
    ]

    # Act
    main(list_file, seed_file)

    # Assert
    content = seed_file.read_bytes()
    assert '    "artist": "Björk",\n'.encode() in content
    assert b"\r" not in content
    assert content.endswith(b"\n]\n")


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (httpx2.Response(200, json=raw_release(2, genres=["jazz"])), "(found 'jazz')"),
        (
            httpx2.Response(200, json=raw_release(2, tracklist=[raw_track("", "Fake Track")])),
            "tracklist.0.track.position: String should have at least 1 character (found '')",
        ),
        (
            httpx2.Response(200, json=raw_release(2, tracklist=[raw_group("Medley")])),
            "tracklist.0.index.sub_tracks: ",
        ),
        (
            httpx2.Response(
                200, json=raw_release(2, tracklist=[raw_group("Medley", raw_track("A1", " "))])
            ),
            "tracklist.0.index.sub_tracks.0.title: ",
        ),
        (
            httpx2.Response(
                200, json=raw_release(2, tracklist=[raw_group("", raw_track("A1", "One"))])
            ),
            "tracklist.0.index.title: ",
        ),
        (httpx2.Response(200, json=raw_release(2, tracklist=[{"type_": "odd"}])), "'odd'"),
        (httpx2.Response(200, json=release_without("artists")), "artists: Field required"),
        (httpx2.Response(404, json={"message": "Release not found."}), "Release not found."),
        (web_page(), "a body that is not a JSON object"),
        (httpx2.Response(200, json=raw_release(1)), "this release is already in the file"),
    ],
    ids=[
        "unknown genre",
        "track without position",
        "group without tracks",
        "group with an untitled track",
        "group without name",
        "unknown entry type",
        "no artists",
        "not found",
        "web page",
        "repeated release",
    ],
)
def test_import_leaves_out_only_the_album_with_a_problem(
    discogs: MagicMock,
    list_file: Path,
    seed_file: Path,
    capsys: pytest.CaptureFixture[str],
    answer: httpx2.Response,
    reason: str,
) -> None:
    # Arrange
    discogs.side_effect = [
        httpx2.Response(200, json=raw_release(1)),
        answer,
        httpx2.Response(200, json=raw_release(3)),
    ]

    # Act
    status = main(list_file, seed_file)

    # Assert
    assert status == 0
    assert [album["discogs_id"] for album in json.loads(seed_file.read_bytes())] == [1, 3]
    left_out, summary = capsys.readouterr().out.splitlines()
    assert left_out.startswith("Left out: Fake Artist - Album 2 (release 2): ")
    assert reason in left_out
    assert summary == "Saved 2 albums, left out 1."


@pytest.mark.parametrize(
    ("answers", "reason"),
    [
        ([httpx2.Response(401, json={"message": "Invalid token."})], "Invalid token."),
        ([httpx2.ConnectError("no network")] * 4, "Connection problem with Discogs"),
        ([httpx2.Response(500) for _ in range(4)], "Discogs answered 500"),
        ([httpx2.Response(429) for _ in range(4)], "Discogs rate limit reached"),
    ],
    ids=["refused token", "unreachable", "server error", "rate limit"],
)
def test_import_stops_and_keeps_the_seed_file_when_discogs_fails(
    discogs: MagicMock,
    list_file: Path,
    seed_file: Path,
    capsys: pytest.CaptureFixture[str],
    answers: list[httpx2.Response | httpx2.ConnectError],
    reason: str,
) -> None:
    # Arrange
    discogs.side_effect = [httpx2.Response(200, json=raw_release(1)), *answers]

    # Act
    status = main(list_file, seed_file)

    # Assert
    assert status == 1
    assert seed_file.read_bytes() == OLD_SEED_FILE
    output = capsys.readouterr()
    assert "Fake Artist - Album 2 (release 2): " in output.err
    assert reason in output.err
    assert FAKE_TOKEN not in output.out + output.err


def test_import_stops_before_any_request_when_token_is_missing(
    discogs: MagicMock,
    list_file: Path,
    seed_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Arrange
    monkeypatch.setenv("DISKBRO_DISCOGS_TOKEN", "")

    # Act
    status = main(list_file, seed_file)

    # Assert
    assert status == 1
    assert seed_file.read_bytes() == OLD_SEED_FILE
    assert "DISKBRO_DISCOGS_TOKEN is missing" in capsys.readouterr().err
    discogs.assert_not_called()


def test_import_stops_and_keeps_the_seed_file_when_no_album_can_be_saved(
    discogs: MagicMock, list_file: Path, seed_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Arrange
    discogs.side_effect = [web_page() for _ in range(3)]

    # Act
    status = main(list_file, seed_file)

    # Assert
    assert status == 1
    assert seed_file.read_bytes() == OLD_SEED_FILE
    output = capsys.readouterr()
    assert output.out.count("Left out: ") == 3
    assert "There is no album to save." in output.err
    assert FAKE_TOKEN not in output.out + output.err


def test_import_does_not_print_the_token_when_it_succeeds(
    discogs: MagicMock, list_file: Path, seed_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Arrange
    discogs.side_effect = [httpx2.Response(200, json=raw_release(number)) for number in (1, 2, 3)]

    # Act
    main(list_file, seed_file)

    # Assert
    output = capsys.readouterr()
    assert output.out == "Saved 3 albums, left out 0.\n"
    assert FAKE_TOKEN not in output.out + output.err
