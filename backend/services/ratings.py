"""Ratings that the users give to the albums."""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from backend.models import Album, Rating
from backend.repositories.album import get_album
from backend.repositories.rating import delete_rating, get_rating, save_rating


class AlbumNotFoundError(Exception):
    """No album has this id."""


class RatingNotFoundError(Exception):
    """The user has not rated the album."""


def rate_album(session: Session, album_id: int, user_id: int, score: float) -> Album:
    """Save the user's rating of the album, new or changed, and return the updated album.

    Raise AlbumNotFoundError when the album does not exist.
    """
    album = _find_album(session, album_id)
    save_rating(
        session, album_id=album_id, user_id=user_id, score=score, rated_at=datetime.now(UTC)
    )
    session.commit()
    # Without this, the album keeps the numbers from before the rating.
    session.refresh(album, ["rating_count", "rating_sum"])
    return album


def find_rating(session: Session, album_id: int, user_id: int) -> Rating:
    """Return the user's rating of the album.

    Raise AlbumNotFoundError or RatingNotFoundError when one of the two does not exist.
    """
    _find_album(session, album_id)
    rating = get_rating(session, album_id, user_id)
    if rating is None:
        raise RatingNotFoundError
    return rating


def remove_rating(session: Session, album_id: int, user_id: int) -> None:
    """Delete the user's rating of the album.

    Raise AlbumNotFoundError or RatingNotFoundError when one of the two does not exist.
    """
    _find_album(session, album_id)
    if not delete_rating(session, album_id, user_id):
        raise RatingNotFoundError
    session.commit()


def _find_album(session: Session, album_id: int) -> Album:
    """Return the album with this id, or raise AlbumNotFoundError."""
    album = get_album(session, album_id)
    if album is None:
        raise AlbumNotFoundError
    return album
