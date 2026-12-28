"""Endpoints with the values that the catalogue can be filtered by."""

from fastapi import APIRouter

from backend.db.session import SessionDep
from backend.repositories.album import list_genres, list_labels, list_years

router = APIRouter(tags=["filters"])


@router.get("/genres")
def read_genres(session: SessionDep) -> list[str]:
    """Return the genres of the albums, A to Z."""
    return list_genres(session)


@router.get("/labels")
def read_labels(session: SessionDep) -> list[str]:
    """Return the labels of the albums, A to Z."""
    return list_labels(session)


@router.get("/years")
def read_years(session: SessionDep) -> list[int]:
    """Return the release years of the albums, newest first."""
    return list_years(session)
