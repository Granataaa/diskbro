"""Queries on the albums."""

from dataclasses import dataclass

from sqlalchemy import ColumnElement, func, or_, select, true
from sqlalchemy.orm import Session

from backend.models import Album, Rating
from backend.text import search_key

_SQLITE_MIN_INT = -(2**63)
_SQLITE_MAX_INT = 2**63 - 1


@dataclass(frozen=True, slots=True)
class RatedAlbumRow:
    """Summary fields and rating totals of one rated album from a single query."""

    album_id: int
    title: str
    artist: str
    year: int | None
    genres: list[str]
    cover_url: str | None
    rating_count: int
    rating_sum: float


def get_album(session: Session, album_id: int) -> Album | None:
    """Return the album with this id, if any."""
    try:
        return session.get(Album, album_id)
    except OverflowError:
        # SQLite cannot store an integer this large, so no album has this id.
        return None


def find_albums(
    session: Session,
    *,
    q: str,
    genre: str | None,
    year: int | None,
    label: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Album], int]:
    """Return one page of the albums that match every filter, and how many match in total.

    `q` is a part of the title or of the artist, without looking at capitals and accents.
    """
    conditions: list[ColumnElement[bool]] = []
    if q:
        # Not LIKE: "%" and "_" would match any text, and a very long text would raise an error.
        key = search_key(q)
        conditions.append(
            or_(
                func.instr(func.search_key(Album.title), key) > 0,
                func.instr(func.search_key(Album.artist), key) > 0,
            )
        )
    if genre is not None:
        conditions.append(Album.has_genre(genre))
    if year is not None:
        conditions.append(Album.year == year)
    if label is not None:
        conditions.append(Album.label == label)

    try:
        total = session.scalars(select(func.count()).select_from(Album).where(*conditions)).one()
    except OverflowError:
        # SQLite cannot store a year this large, so no album has it.
        return [], 0
    offset = (page - 1) * page_size
    if offset >= total:
        # Also the way out for an offset too large for SQLite.
        return [], total
    albums = session.scalars(
        select(Album)
        .where(*conditions)
        .order_by(func.search_key(Album.title), Album.id)
        .limit(page_size)
        .offset(offset)
    )
    return list(albums), total


def list_genres(session: Session) -> list[str]:
    """Return the distinct genres of the albums, A to Z."""
    name = func.json_each(Album.genres).table_valued("value").c.value
    query = select(name).select_from(Album).join(name.table, true()).distinct()
    return list(session.scalars(query.order_by(func.search_key(name))))


def list_labels(session: Session) -> list[str]:
    """Return the distinct labels of the albums, A to Z without looking at capitals and accents."""
    query = select(Album.label).where(Album.label.is_not(None)).distinct()
    labels = session.scalars(query.order_by(func.search_key(Album.label), Album.label))
    return [label for label in labels if label is not None]


def list_years(session: Session) -> list[int]:
    """Return the distinct release years of the albums, newest first."""
    query = select(Album.year).where(Album.year.is_not(None)).distinct()
    years = session.scalars(query.order_by(Album.year.desc()))
    return [year for year in years if year is not None]


def has_albums(session: Session) -> bool:
    """Tell whether the catalogue has at least one album."""
    return session.scalars(select(Album.id).limit(1)).first() is not None


def add_albums(session: Session, albums: list[Album]) -> None:
    """Add the albums and flush, so that an album that cannot be saved fails here."""
    session.add_all(albums)
    session.flush()


def list_rated_albums_with_totals(
    session: Session,
    *,
    genre: str | None,
    year_from: int | None,
    year_to: int | None,
) -> tuple[list[RatedAlbumRow], float, int]:
    """Return matching rated albums and the site-wide rating totals from one query."""
    if year_from is not None and year_to is not None and year_from > year_to:
        return [], 0.0, 0
    if year_from is not None and year_from > _SQLITE_MAX_INT:
        return [], 0.0, 0
    if year_to is not None and year_to < _SQLITE_MIN_INT:
        return [], 0.0, 0

    conditions: list[ColumnElement[bool]] = []
    if genre is not None:
        conditions.append(Album.has_genre(genre))
    if year_from is not None:
        conditions.append(Album.year >= max(year_from, _SQLITE_MIN_INT))
    if year_to is not None:
        conditions.append(Album.year <= min(year_to, _SQLITE_MAX_INT))

    # One statement keeps album fields, per-album counts and site-wide totals on the same snapshot.
    site_totals = (
        select(
            func.total(Rating.score).label("total_sum"),
            func.count().label("total_count"),
        )
        .select_from(Rating)
        .subquery()
    )
    rows = session.execute(
        select(
            Album.id,
            Album.title,
            Album.artist,
            Album.year,
            Album.genres,
            Album.cover_url,
            func.count(Rating.score),
            func.total(Rating.score),
            site_totals.c.total_sum,
            site_totals.c.total_count,
        )
        .join(Rating, Rating.album_id == Album.id)
        .join(site_totals, true())
        .where(*conditions)
        .group_by(Album.id, site_totals.c.total_sum, site_totals.c.total_count)
    ).all()
    if not rows:
        return [], 0.0, 0

    total_sum = float(rows[0][8])
    total_count = int(rows[0][9])
    albums = [
        RatedAlbumRow(
            album_id=album_id,
            title=title,
            artist=artist,
            year=year,
            genres=genres,
            cover_url=cover_url,
            rating_count=int(rating_count),
            rating_sum=float(rating_sum),
        )
        for (
            album_id,
            title,
            artist,
            year,
            genres,
            cover_url,
            rating_count,
            rating_sum,
            _,
            _,
        ) in rows
    ]
    return albums, total_sum, total_count
