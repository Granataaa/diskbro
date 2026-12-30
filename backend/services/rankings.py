"""Public album rankings scored with a Bayesian average."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from backend.models import Album
from backend.repositories.album import get_albums_by_ids, list_rated_album_stats
from backend.repositories.rating import get_rating_totals
from backend.text import search_key

_BAYESIAN_M = 5
_SCORE_PRECISION = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class RankedAlbum:
    """One ranked album with its 1-based position, Bayesian score and rating count."""

    position: int
    album: Album
    ranking_score: float
    rating_count: int


def _compute_ranking_score(
    rating_sum: float, rating_count: int, total_sum: float, total_count: int
) -> float:
    """Return the Bayesian score rounded half up to 2 decimal places."""
    numerator = Decimal(rating_sum) * total_count + Decimal(_BAYESIAN_M) * Decimal(total_sum)
    denominator = Decimal(rating_count + _BAYESIAN_M) * total_count
    return float((numerator / denominator).quantize(_SCORE_PRECISION, ROUND_HALF_UP))


def list_rankings(
    session: Session,
    *,
    genre: str | None,
    year_from: int | None,
    year_to: int | None,
    page: int,
    page_size: int,
) -> tuple[list[RankedAlbum], int]:
    """Return one page of the ranked albums matching the filters, and how many match in total."""
    total_sum, total_count = get_rating_totals(session)
    if total_count == 0:
        return [], 0

    stats = list_rated_album_stats(session, genre=genre, year_from=year_from, year_to=year_to)
    total = len(stats)
    offset = (page - 1) * page_size
    if offset >= total:
        return [], total

    scored = [
        (
            item,
            _compute_ranking_score(item.rating_sum, item.rating_count, total_sum, total_count),
        )
        for item in stats
    ]
    scored.sort(
        key=lambda entry: (
            -entry[1],
            -entry[0].rating_count,
            search_key(entry[0].title),
            entry[0].album_id,
        )
    )
    page_entries = scored[offset : offset + page_size]
    albums_by_id = get_albums_by_ids(session, [item.album_id for item, _ in page_entries])
    ranked = [
        RankedAlbum(
            position=offset + index + 1,
            album=albums_by_id[item.album_id],
            ranking_score=score,
            rating_count=item.rating_count,
        )
        for index, (item, score) in enumerate(page_entries)
    ]
    return ranked, total
