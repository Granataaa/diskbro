"""Rankings endpoint."""

from typing import Annotated

from fastapi import APIRouter, Query

from backend.db.session import SessionDep
from backend.schemas.album import AlbumSummary
from backend.schemas.pagination import Page
from backend.schemas.ranking import RankingItem, RankingParams
from backend.services.rankings import list_rankings

router = APIRouter(tags=["rankings"])


@router.get("/rankings")
def read_rankings(
    params: Annotated[RankingParams, Query()], session: SessionDep
) -> Page[RankingItem]:
    """Return one page of the ranked albums that match the filters."""
    ranked, total = list_rankings(session, **params.model_dump())
    return Page(
        items=[
            RankingItem(
                position=entry.position,
                album=AlbumSummary.model_validate(entry.album),
                ranking_score=entry.ranking_score,
                rating_count=entry.rating_count,
            )
            for entry in ranked
        ],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )
