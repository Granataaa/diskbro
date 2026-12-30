"""Schemas of the rating endpoints."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from pydantic_core import PydanticKnownError

from backend.schemas.request_body import RequestBody

_SCORE_STEP = 0.5


def _check_score_step(score: float) -> float:
    """Require an exact multiple of the step: `multiple_of` also accepts 4.4999999999."""
    if score % _SCORE_STEP != 0:
        raise PydanticKnownError("multiple_of", {"multiple_of": _SCORE_STEP})
    return score


class RatingRequest(RequestBody):
    """Score that the user gives to an album."""

    # frontend/src/rating/StarInput.tsx offers the same values: change them together.
    # strict: "4" and true are rejected, not turned into numbers.
    score: Annotated[
        float,
        Field(strict=True, ge=0.5, le=5, multiple_of=_SCORE_STEP),
        AfterValidator(_check_score_step),
    ]


class RatingResponse(BaseModel):
    """The logged-in user's rating of an album."""

    model_config = ConfigDict(from_attributes=True)

    score: float


class SavedRatingResponse(BaseModel):
    """The score just saved, with the album's updated average and count."""

    album_id: int
    score: float
    average_rating: float | None
    rating_count: int
