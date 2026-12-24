"""Queries on the albums."""

from sqlalchemy.orm import Session

from backend.models import Album


def get_album(session: Session, album_id: int) -> Album | None:
    """Return the album with this id, if any."""
    try:
        return session.get(Album, album_id)
    except OverflowError:
        # SQLite cannot store an integer this large, so no album has this id.
        return None
