"""Album model: the catalogue's albums, with their genres and tracks."""

from typing import TypedDict

from sqlalchemy import JSON, ColumnElement, exists, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base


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

    @classmethod
    def has_genre(cls, genre: str) -> ColumnElement[bool]:
        """Return the condition that selects the albums with exactly this genre.

        The query must already select from Album: this condition alone does not add the table.
        """
        names = func.json_each(cls.genres).table_valued("value")
        return exists().where(names.c.value == genre)
