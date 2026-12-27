"""Queries on the albums."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import Album


def get_album(session: Session, album_id: int) -> Album | None:
    """Return the album with this id, if any."""
    try:
        return session.get(Album, album_id)
    except OverflowError:
        # SQLite cannot store an integer this large, so no album has this id.
        return None


def has_albums(session: Session) -> bool:
    """Tell whether the catalogue has at least one album."""
    return session.scalars(select(Album.id).limit(1)).first() is not None


def add_albums(session: Session, albums: list[Album]) -> None:
    """Add the albums and flush, so that an album that cannot be saved fails here."""
    session.add_all(albums)
    session.flush()
