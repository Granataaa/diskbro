"""Queries on the ratings."""

from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from backend.models import Rating


def get_rating_totals(session: Session) -> tuple[float, int]:
    """Return the sum and count of every rating in the database."""
    total_sum, total_count = session.execute(
        select(func.total(Rating.score), func.count()).select_from(Rating)
    ).one()
    return float(total_sum), int(total_count)


def get_rating(session: Session, album_id: int, user_id: int) -> Rating | None:
    """Return the user's rating of the album, if any."""
    return session.get(Rating, (album_id, user_id))


def save_rating(
    session: Session, *, album_id: int, user_id: int, score: float, rated_at: datetime
) -> None:
    """Create the user's rating of the album, or replace it when the score is another one."""
    # One statement: two first ratings sent at the same moment leave one row and raise no error.
    new = insert(Rating).values(album_id=album_id, user_id=user_id, score=score, rated_at=rated_at)
    session.execute(
        new.on_conflict_do_update(
            index_elements=[Rating.album_id, Rating.user_id],
            set_={"score": new.excluded.score, "rated_at": new.excluded.rated_at},
            # The same score sent again keeps the old rated_at.
            where=Rating.score != new.excluded.score,
        )
    )


def delete_rating(session: Session, album_id: int, user_id: int) -> bool:
    """Delete the user's rating of the album, and tell whether there was one."""
    query = (
        delete(Rating)
        .where(Rating.album_id == album_id, Rating.user_id == user_id)
        .returning(Rating.album_id)
    )
    return session.scalars(query).one_or_none() is not None
