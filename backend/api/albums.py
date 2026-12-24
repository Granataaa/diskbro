"""Album endpoints."""

from fastapi import APIRouter, HTTPException, status

from backend.db.session import SessionDep
from backend.repositories.album import get_album
from backend.schemas.album import AlbumDetail

router = APIRouter(tags=["albums"])


@router.get("/albums/{id}")
def read_album(id: int, session: SessionDep) -> AlbumDetail:
    """Return one album, or a 404 when no album has this id."""
    album = get_album(session, id)
    if album is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Album not found")
    return AlbumDetail.model_validate(album)
