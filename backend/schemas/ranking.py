"""Schemas of the rankings endpoint."""

from pydantic import BaseModel

from backend.schemas.album import AlbumSummary
from backend.schemas.pagination import PageParams


class RankingParams(PageParams):
    """Filters and page of the rankings list."""

    genre: str | None = None
    year_from: int | None = None
    year_to: int | None = None


class RankingItem(BaseModel):
    """One ranked album with its position, Bayesian score and rating count."""

    position: int
    album: AlbumSummary
    ranking_score: float
    rating_count: int
