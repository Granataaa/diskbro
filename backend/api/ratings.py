"""The logged-in user's rating of an album."""

from fastapi import APIRouter, HTTPException, status

from backend.api.dependencies import CurrentUserDep
from backend.db.session import SessionDep
from backend.schemas.rating import RatingRequest, RatingResponse, SavedRatingResponse
from backend.services.ratings import (
    AlbumNotFoundError,
    RatingNotFoundError,
    find_rating,
    rate_album,
    remove_rating,
)

router = APIRouter(prefix="/albums/{id}/rating", tags=["ratings"])


@router.put("")
def save_my_rating(
    id: int, body: RatingRequest, user: CurrentUserDep, session: SessionDep
) -> SavedRatingResponse:
    """Create the user's rating of the album, or replace it."""
    try:
        album = rate_album(session, id, user.id, body.score)
    except AlbumNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Album not found") from error
    return SavedRatingResponse(
        album_id=album.id,
        score=body.score,
        average_rating=album.average_rating,
        rating_count=album.rating_count,
    )


@router.get("")
def read_my_rating(id: int, user: CurrentUserDep, session: SessionDep) -> RatingResponse:
    """Return the user's rating of the album."""
    try:
        rating = find_rating(session, id, user.id)
    except AlbumNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Album not found") from error
    except RatingNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Rating not found") from error
    return RatingResponse.model_validate(rating)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_rating(id: int, user: CurrentUserDep, session: SessionDep) -> None:
    """Delete the user's rating of the album."""
    try:
        remove_rating(session, id, user.id)
    except AlbumNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Album not found") from error
    except RatingNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Rating not found") from error
