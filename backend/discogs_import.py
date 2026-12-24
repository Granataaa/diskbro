"""Script that writes the seed file from the album list. See docs/seed-data.md.

Run it from the repo root: `uv run python -m backend.discogs_import`.
"""

import re
import reprlib
import sys
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from backend.discogs import (
    DiscogsClient,
    DiscogsError,
    DiscogsNotFoundError,
    DiscogsResponseError,
)
from backend.seed_data import (
    ALBUM_LIST,
    ALBUM_LIST_FILE,
    SEED_ALBUMS,
    SEED_FILE,
    AlbumListEntry,
    NonEmptyText,
    SeedAlbum,
    SeedTrack,
)


class ImportStoppedError(Exception):
    """A problem of the whole run: it cannot produce a complete seed file."""


class _DiscogsData(BaseModel):
    """Base of the parts of a raw release that the import reads; it ignores the other fields."""

    model_config = ConfigDict(strict=True, str_strip_whitespace=True)


class _Artist(_DiscogsData):
    """Artist, with the word or sign that joins it to the next one."""

    name: NonEmptyText
    join: str


class _Label(_DiscogsData):
    """Record label."""

    name: NonEmptyText


class _Image(_DiscogsData):
    """Image, with the address of its full-size version."""

    type: str
    uri: NonEmptyText


class _Track(_DiscogsData):
    """Tracklist entry that is a real track."""

    type_: Literal["track"]
    position: NonEmptyText
    title: NonEmptyText
    duration: str


class _Heading(_DiscogsData):
    """Tracklist entry that is a section title, such as `Side Uno`."""

    type_: Literal["heading"]


class _Group(_DiscogsData):
    """Tracklist entry that groups several tracks under one name."""

    type_: Literal["index"]
    title: NonEmptyText
    sub_tracks: Annotated[list[_Track], Field(min_length=1)]


class _Release(_DiscogsData):
    """Raw release."""

    id: int
    title: NonEmptyText
    artists: Annotated[list[_Artist], Field(min_length=1)]
    year: int
    genres: list[str]
    labels: list[_Label]
    images: list[_Image] = []
    tracklist: list[Annotated[_Track | _Heading | _Group, Field(discriminator="type_")]]


def main(list_file: Path = ALBUM_LIST_FILE, seed_file: Path = SEED_FILE) -> int:
    """Import the albums of the list, print a summary and return the exit status."""
    entries = ALBUM_LIST.validate_json(list_file.read_bytes())
    try:
        albums, left_out = _read_albums(entries)
    except (DiscogsError, ImportStoppedError) as error:
        return _stop(str(error))

    for line in left_out:
        print(f"Left out: {line}")
    if not albums:
        return _stop("There is no album to save.")

    _write_seed_file(albums, seed_file)
    print(f"Saved {len(albums)} albums, left out {len(left_out)}.")
    return 0


def _stop(reason: str) -> int:
    """Explain why the run stopped and return its exit status."""
    print(f"Import stopped, the seed file is unchanged. {reason}", file=sys.stderr)
    return 1


def _write_seed_file(albums: list[SeedAlbum], seed_file: Path) -> None:
    """Replace the seed file in one go, so that a crash never leaves half of it."""
    new_file = seed_file.with_suffix(".tmp")
    # Bytes, because writing text would change the line endings on Windows.
    new_file.write_bytes(SEED_ALBUMS.dump_json(albums, indent=2) + b"\n")
    new_file.replace(seed_file)


def _read_albums(entries: list[AlbumListEntry]) -> tuple[list[SeedAlbum], list[str]]:
    """Return the albums to save, and one line with name and reason for each one left out."""
    client = DiscogsClient()
    albums: dict[int, SeedAlbum] = {}
    left_out: list[str] = []
    for entry in entries:
        name = f"{entry.artist} - {entry.title} (release {entry.release_id})"
        try:
            album = _to_seed_album(client.read_release(entry.release_id))
        except (DiscogsNotFoundError, DiscogsResponseError) as error:
            left_out.append(f"{name}: {error}")
        except ValidationError as error:
            left_out.append(f"{name}: {_describe(error)}")
        except DiscogsError as error:
            raise ImportStoppedError(f"{name}: {error}") from error
        else:
            if album.discogs_id in albums:
                left_out.append(f"{name}: this release is already in the file")
            else:
                albums[album.discogs_id] = album
    return list(albums.values()), left_out


def _describe(error: ValidationError) -> str:
    """Return where each problem is, what it is and the value found, shortened."""
    return "; ".join(
        f"{'.'.join(map(str, problem['loc']))}: {problem['msg']}"
        f" (found {reprlib.repr(problem['input'])})"
        for problem in error.errors()
    )


def _to_seed_album(data: dict[str, Any]) -> SeedAlbum:
    """Convert a raw release, or raise a ValidationError when it does not pass the checks."""
    release = _Release.model_validate(data)
    return SeedAlbum.model_validate(
        {
            "title": release.title,
            "artist": _join_artists(release.artists),
            "year": release.year or None,
            "genres": release.genres,
            "label": _first_label(release.labels),
            "cover_url": _cover_url(release.images),
            "tracklist": _real_tracks(release.tracklist),
            "discogs_id": release.id,
        }
    )


def _remove_number(name: str) -> str:
    """Remove the number that Discogs adds to tell apart equal names: `Laufey (2)`."""
    return re.sub(r" \(\d+\)$", "", name)


def _join_artists(artists: list[_Artist]) -> str:
    """Return the artists as one text, such as `Ry Cooder, Manuel Galbán`."""
    text = ""
    for artist in artists[:-1]:
        separator = ", " if artist.join in ("", ",") else f" {artist.join} "
        text += _remove_number(artist.name) + separator
    return text + _remove_number(artists[-1].name)


def _first_label(labels: list[_Label]) -> str | None:
    """Return the name of the first label, or None for a self-released record."""
    if not labels or labels[0].name.startswith("Not On Label"):
        return None
    return _remove_number(labels[0].name)


def _cover_url(images: list[_Image]) -> str | None:
    """Return the address of the primary image, or of the first one when none is primary."""
    if not images:
        return None
    return next((image for image in images if image.type == "primary"), images[0]).uri


def _real_tracks(entries: list[_Track | _Heading | _Group]) -> list[SeedTrack]:
    """Return the tracks in order, without section titles and with each group's own tracks."""
    tracks: list[SeedTrack] = []
    for entry in entries:
        if isinstance(entry, _Track):
            tracks.append(_to_seed_track(entry))
        elif isinstance(entry, _Group):
            group = f"{entry.title.removesuffix(':')}: "
            tracks += [_to_seed_track(track, group) for track in entry.sub_tracks]
    return tracks


def _to_seed_track(track: _Track, group: str = "") -> SeedTrack:
    """Convert a track, with the name of its group in front of the title."""
    return SeedTrack(
        position=track.position, title=group + track.title, duration=track.duration or None
    )


if __name__ == "__main__":
    sys.exit(main())
