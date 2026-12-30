"""Rating model: the score that a user gives to an album."""

from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base


class Rating(Base):
    """Rating of an album by a user, who has at most one per album."""

    __tablename__ = "ratings"

    # album_id comes first so that the index of the primary key also finds the ratings of an album.
    album_id: Mapped[int] = mapped_column(ForeignKey("albums.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    # From 0.5 to 5 in steps of 0.5: a float stores these values exactly.
    score: Mapped[float]
    # In UTC, but SQLite returns it without a time zone.
    rated_at: Mapped[datetime]
