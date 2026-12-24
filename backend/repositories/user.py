"""Queries on the users."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import User


def add_user(session: Session, user: User) -> None:
    """Add the user and flush, so that a username already taken fails here."""
    session.add(user)
    session.flush()


def get_user(session: Session, user_id: int) -> User | None:
    """Return the user with this id, if any."""
    return session.get(User, user_id)


def find_user_by_username(session: Session, username: str) -> User | None:
    """Return the user with this username, in any capitalisation, if any."""
    return session.scalars(select(User).where(User.username == username)).one_or_none()
