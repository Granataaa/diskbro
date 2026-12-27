"""Query parameters and response shape of the endpoints that return one page of a list."""

from pydantic import BaseModel, Field


class PageParams(BaseModel):
    """Which page of a list to return."""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class Page[T](BaseModel):
    """One page of a list; total counts the items of every page."""

    items: list[T]
    total: int
    page: int
    page_size: int
