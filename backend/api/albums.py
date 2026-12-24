"""Album endpoints."""

from fastapi import APIRouter, HTTPException, status

from backend.db.session import SessionDep
from backend.models import Album
from backend.schemas.album import AlbumDetail

router = APIRouter(tags=["albums"])


@router.get("/albums/{id}")
def read_album(id: int, session: SessionDep) -> AlbumDetail:
    """Return one album, or a 404 when no album has this id."""
    try:
        album = session.get(Album, id)
    except OverflowError:
        # SQLite cannot store an integer this large, so no album has this id.
        album = None
    if album is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Album not found")
    return AlbumDetail.model_validate(album)
