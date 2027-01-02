"""Dependencies shared by the routes."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.db.session import SessionDep
from backend.models import User
from backend.repositories.user import get_user
from backend.services.login_limiter import LoginLimiter
from backend.services.similar_albums import TextIndex
from backend.services.tokens import read_user_id


def get_secret_key(request: Request) -> bytes:
    """Return the key that signs the access tokens."""
    return request.app.state.secret_key


def get_login_limiter(request: Request) -> LoginLimiter:
    """Return the app's limiter of failed logins."""
    return request.app.state.login_limiter


def get_text_index(request: Request) -> TextIndex:
    """Return the app's index of the album texts."""
    return request.app.state.text_index


SecretKeyDep = Annotated[bytes, Depends(get_secret_key)]
LoginLimiterDep = Annotated[LoginLimiter, Depends(get_login_limiter)]
TextIndexDep = Annotated[TextIndex, Depends(get_text_index)]


def get_current_user(
    # Without a bearer token, HTTPBearer itself gives the same 401 as below.
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())],
    session: SessionDep,
    secret_key: SecretKeyDep,
) -> User:
    """Return the logged-in user, or answer 401 when the token does not identify one."""
    user_id = read_user_id(credentials.credentials, secret_key)
    user = None if user_id is None else get_user(session, user_id)
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


# A route requires a login by declaring `user: CurrentUserDep`.
CurrentUserDep = Annotated[User, Depends(get_current_user)]
