"""Album endpoints."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from backend.api.dependencies import TextIndexDep
from backend.db.session import SessionDep
from backend.repositories.album import find_albums, get_album
from backend.schemas.album import AlbumDetail, AlbumListParams, AlbumSummary
from backend.schemas.pagination import Page
from backend.services.similar_albums import SimilarAlbumsNotAvailableError, list_similar_albums

router = APIRouter(tags=["albums"])


@router.get("/albums")
def read_albums(
    params: Annotated[AlbumListParams, Query()], session: SessionDep
) -> Page[AlbumSummary]:
    """Return one page of the albums that match the search and the filters."""
    albums, total = find_albums(session, **params.model_dump())
    return Page(
        items=[AlbumSummary.model_validate(album) for album in albums],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/albums/{id}")
def read_album(id: int, session: SessionDep) -> AlbumDetail:
    """Return one album, or a 404 when no album has this id."""
    album = get_album(session, id)
    if album is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Album not found")
    return AlbumDetail.model_validate(album)


@router.get("/albums/{id}/similar")
def read_similar_albums(
    id: int,
    session: SessionDep,
    text_index: TextIndexDep,
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> list[AlbumSummary]:
    """Return the albums most similar to one, or a 503 while the language model is missing."""
    album = get_album(session, id)
    if album is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Album not found")
    try:
        albums = list_similar_albums(session, text_index, album, limit)
    except SimilarAlbumsNotAvailableError as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Similar albums not available"
        ) from error
    return [AlbumSummary.model_validate(similar) for similar in albums]
