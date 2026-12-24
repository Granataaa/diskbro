"""Registration and login."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models import User
from backend.repositories.user import add_user, find_user_by_username
from backend.services.login_limiter import LoginLimiter
from backend.services.passwords import hash_password, verify_password


class UsernameTakenError(Exception):
    """Another user already has this username, in any capitalisation."""


class InvalidCredentialsError(Exception):
    """The username does not exist or the password is wrong."""


class TooManyFailedLoginsError(Exception):
    """The user has no login attempts left for now."""

    def __init__(self, retry_after: int) -> None:
        """Keep the seconds to wait before the next attempt."""
        super().__init__(f"Too many failed logins, retry after {retry_after} seconds")
        self.retry_after = retry_after


def register_user(session: Session, username: str, password: str) -> User:
    """Save a new user, or raise UsernameTakenError."""
    user = User(username=username, password_hash=hash_password(password))
    # No check that the username is free: another request could take it between check and save.
    try:
        add_user(session, user)
        session.commit()
    except IntegrityError as error:
        raise UsernameTakenError from error
    return user


def authenticate_user(
    session: Session, limiter: LoginLimiter, username: str, password: str
) -> User:
    """Return the user with these credentials.

    Raise InvalidCredentialsError when they are wrong, and TooManyFailedLoginsError, even when they
    are right, after too many failures.
    """
    user = find_user_by_username(session, username)
    if user is None:
        # Not counted, so that the limiter only keeps users that exist.
        raise InvalidCredentialsError
    retry_after = limiter.start_attempt(user.id)
    if retry_after is not None:
        raise TooManyFailedLoginsError(retry_after)
    if not verify_password(password, user.password_hash):
        raise InvalidCredentialsError
    limiter.reset(user.id)
    return user
