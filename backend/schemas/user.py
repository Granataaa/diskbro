"""Schemas of the users."""

from pydantic import BaseModel, ConfigDict


class UserResponse(BaseModel):
    """A user, without anything about the password."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
