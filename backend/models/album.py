"""Album model: the catalogue's albums, with their genres, tracks and average rating."""

from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

from sqlalchemy import JSON, ColumnElement, exists, func, select
from sqlalchemy.orm import Mapped, column_property, mapped_column

from backend.db.base import Base
from backend.models.rating import Rating


class Track(TypedDict):
    """Shape of a track stored in Album.tracklist; nothing is validated at runtime."""

    position: str
    title: str
    duration: str | None


class Album(Base):
    """Album of the catalogue.

    To change genres or tracklist, assign a new list: a change made in place, such as
    album.genres.append("Jazz"), is not saved.
    """

    __tablename__ = "albums"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    artist: Mapped[str]
    year: Mapped[int | None]
    # Without none_as_null, None is saved as the JSON text "null", which passes NOT NULL.
    genres: Mapped[list[str]] = mapped_column(JSON(none_as_null=True), default=list)
    label: Mapped[str | None]
    cover_url: Mapped[str | None]
    # none_as_null: same reason as genres.
    tracklist: Mapped[list[Track]] = mapped_column(JSON(none_as_null=True), default=list)
    # Discogs release id, not the master id.
    discogs_id: Mapped[int | None] = mapped_column(unique=True)
    # Read by the same query as the album: refresh them after a change of its ratings.
    rating_count: Mapped[int] = column_property(
        select(func.count()).where(Rating.album_id == id).correlate_except(Rating).scalar_subquery()
    )
    # total, not sum: it is 0.0 and not NULL without ratings.
    rating_sum: Mapped[float] = column_property(
        select(func.total(Rating.score))
        .where(Rating.album_id == id)
        .correlate_except(Rating)
        .scalar_subquery()
    )

    @staticmethod
    def round_average_rating(rating_sum: float, rating_count: int) -> float | None:
        """Average score rounded half up to 1 decimal, or None without ratings."""
        if rating_count == 0:
            return None
        # Not round(): it gives 3.2 for 3.25 and 4.3 for 4.35.
        average = Decimal(rating_sum) / rating_count
        return float(average.quantize(Decimal("0.1"), ROUND_HALF_UP))

    @property
    def average_rating(self) -> float | None:
        """Average score rounded half up to 1 decimal, or None without ratings."""
        return self.round_average_rating(self.rating_sum, self.rating_count)

    @classmethod
    def has_genre(cls, genre: str) -> ColumnElement[bool]:
        """Return the condition that selects the albums with exactly this genre.

        The query must already select from Album: this condition alone does not add the table.
        """
        names = func.json_each(cls.genres).table_valued("value")
        return exists().where(names.c.value == genre)
