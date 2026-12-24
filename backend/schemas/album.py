"""Schemas of the album endpoints."""

from pydantic import BaseModel, ConfigDict


class AlbumTrack(BaseModel):
    """Track of an album."""

    position: str
    title: str
    duration: str | None


class AlbumDetail(BaseModel):
    """Album with every field, tracklist included."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    artist: str
    year: int | None
    genres: list[str]
    label: str | None
    cover_url: str | None
    tracklist: list[AlbumTrack]
    discogs_id: int | None
    # Album has no ratings until #13: these defaults are what the API contract sets until then.
    average_rating: float | None = None
    rating_count: int = 0
