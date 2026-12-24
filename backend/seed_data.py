"""Album list and seed file: where they are and what they hold. See docs/seed-data.md."""

from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, TypeAdapter

from backend.genres import Genre

DATA_DIR = Path(__file__).parent / "data"
ALBUM_LIST_FILE = DATA_DIR / "album_list.json"
SEED_FILE = DATA_DIR / "albums.json"

NonEmptyText = Annotated[str, StringConstraints(min_length=1)]


class _FileItem(BaseModel):
    """Base of what the two files hold: exactly these fields, with exactly these types."""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class AlbumListEntry(_FileItem):
    """Album to import; artist and title are there for the people who read the list."""

    release_id: int
    artist: NonEmptyText
    title: NonEmptyText


class SeedTrack(_FileItem):
    """Track of an album in the seed file."""

    position: NonEmptyText
    title: NonEmptyText
    duration: NonEmptyText | None


class SeedAlbum(_FileItem):
    """Album in the seed file, with the names and types of the Album model."""

    title: NonEmptyText
    artist: NonEmptyText
    year: int | None
    genres: list[Genre]
    label: NonEmptyText | None
    cover_url: NonEmptyText | None
    tracklist: list[SeedTrack]
    # Discogs release id, not the master id.
    discogs_id: int


ALBUM_LIST = TypeAdapter(list[AlbumListEntry])
SEED_ALBUMS = TypeAdapter(list[SeedAlbum])
