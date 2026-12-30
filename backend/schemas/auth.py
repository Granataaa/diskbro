"""Schemas of registration and login."""

from typing import Annotated, Literal
from unicodedata import category

from pydantic import AfterValidator, BaseModel, Field
from pydantic_core import PydanticCustomError

from backend.schemas.request_body import RequestBody

# The registration rules (username and password, in RegisterRequest and check_password_characters)
# are mirrored in frontend/src/auth/rules.ts: change them together.


def _is_special(character: str) -> bool:
    """Tell whether a character is not a letter, an accent, a space or a digit."""
    # M is an accent stored as a character of its own: "é" can also be "e" followed by an accent.
    kind = category(character)
    return kind[0] not in "LMZ" and kind != "Nd"


def check_password_characters(password: str) -> str:
    """Require a capital letter and a special character."""
    # Not ValueError: it would add to the error a `ctx` that the API contract does not describe.
    if not any(category(character) == "Lu" for character in password):
        raise PydanticCustomError(
            "password_no_capital_letter", "Password should have at least one capital letter"
        )
    if not any(_is_special(character) for character in password):
        raise PydanticCustomError(
            "password_no_special_character", "Password should have at least one special character"
        )
    return password


class RegisterRequest(RequestBody):
    """Username and password of a new user."""

    username: Annotated[str, Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")]
    password: Annotated[
        str,
        Field(min_length=8, max_length=64, repr=False),
        AfterValidator(check_password_characters),
    ]


class LoginRequest(RequestBody):
    """Credentials of a user; the registration rules do not apply, a wrong value is just wrong."""

    username: str
    password: Annotated[str, Field(repr=False)]


class TokenResponse(BaseModel):
    """Access token to send in the Authorization header."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
