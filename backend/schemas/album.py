"""Schemas of the album endpoints."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from backend.schemas.pagination import PageParams


class AlbumTrack(BaseModel):
    """Track of an album."""

    position: str
    title: str
    duration: str | None


class AlbumSummary(BaseModel):
    """Album as it appears in lists."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    artist: str
    year: int | None
    genres: list[str]
    cover_url: str | None
    # Album has no ratings until #13: this default, and the one of rating_count, are what the API
    # contract sets until then.
    average_rating: float | None = None


class AlbumDetail(AlbumSummary):
    """Album with every field, tracklist included."""

    label: str | None
    tracklist: list[AlbumTrack]
    discogs_id: int | None
    rating_count: int = 0


class AlbumListParams(PageParams):
    """Search, filters and page of the album list."""

    # Phone keyboards often add a space after a word. frontend/src/catalogue/filters.ts removes the
    # same spaces: change them together.
    q: Annotated[str, StringConstraints(strip_whitespace=True)] = ""
    genre: str | None = None
    year: int | None = None
    label: str | None = None
