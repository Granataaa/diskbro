"""Schemas of the rating endpoints."""

from math import isfinite
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator
from pydantic_core import PydanticKnownError

_SCORE_STEP = 0.5


def _name_non_finite_numbers(value: object) -> object:
    """Replace every NaN and infinity in a JSON value with its name as text."""
    if isinstance(value, float) and not isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {key: _name_non_finite_numbers(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_name_non_finite_numbers(item) for item in value]
    return value


def _check_score_step(score: float) -> float:
    """Require an exact multiple of the step: `multiple_of` also accepts 4.4999999999."""
    if score % _SCORE_STEP != 0:
        raise PydanticKnownError("multiple_of", {"multiple_of": _SCORE_STEP})
    return score


class RatingRequest(BaseModel):
    """Score that the user gives to an album."""

    # frontend/src/rating/StarInput.tsx offers the same values: change them together.
    # strict: "4" and true are rejected, not turned into numbers.
    score: Annotated[
        float,
        Field(strict=True, ge=0.5, le=5, multiple_of=_SCORE_STEP),
        AfterValidator(_check_score_step),
    ]

    @model_validator(mode="before")
    @classmethod
    def name_non_finite_numbers(cls, body: object) -> object:
        """Replace every NaN and infinity in the body with text, which `score` then rejects.

        Python's JSON parser accepts NaN and 1e400 (infinity), but JSON cannot contain them: the
        422, which repeats the wrong input, would crash with a 500. Any part of the body can end up
        in that input, not only `score`.
        """
        return _name_non_finite_numbers(body)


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
