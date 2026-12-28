"""Album endpoints."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from backend.db.session import SessionDep
from backend.repositories.album import find_albums, get_album
from backend.schemas.album import AlbumDetail, AlbumListParams, AlbumSummary
from backend.schemas.pagination import Page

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
