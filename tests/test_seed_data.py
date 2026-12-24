"""Tests of the committed album list and seed file."""

from collections import Counter
from typing import get_args

import pytest

from backend.genres import Genre
from backend.seed_data import ALBUM_LIST, ALBUM_LIST_FILE, SEED_ALBUMS, SEED_FILE


def test_seed_file_holds_the_albums_of_the_list() -> None:
    # Act
    entries = ALBUM_LIST.validate_json(ALBUM_LIST_FILE.read_bytes())
    albums = SEED_ALBUMS.validate_json(SEED_FILE.read_bytes())

    # Assert
    assert [(album.discogs_id, album.artist, album.title) for album in albums] == [
        (entry.release_id, entry.artist, entry.title) for entry in entries
    ]


def test_seed_file_has_no_repeated_discogs_id() -> None:
    # Act
    albums = SEED_ALBUMS.validate_json(SEED_FILE.read_bytes())

    # Assert
    counts = Counter(album.discogs_id for album in albums)
    assert [discogs_id for discogs_id, count in counts.items() if count > 1] == []


@pytest.mark.parametrize("genre", get_args(Genre))
def test_seed_file_has_at_least_five_albums_of_each_genre(genre: str) -> None:
    # Act
    albums = SEED_ALBUMS.validate_json(SEED_FILE.read_bytes())

    # Assert
    assert sum(genre in album.genres for album in albums) >= 5
