"""Dependencies shared by the routes."""

from typing import Annotated

from fastapi import Depends, Request

from backend.services.login_limiter import LoginLimiter


def get_secret_key(request: Request) -> bytes:
    """Return the key that signs the access tokens."""
    return request.app.state.secret_key


def get_login_limiter(request: Request) -> LoginLimiter:
    """Return the app's limiter of failed logins."""
    return request.app.state.login_limiter


SecretKeyDep = Annotated[bytes, Depends(get_secret_key)]
LoginLimiterDep = Annotated[LoginLimiter, Depends(get_login_limiter)]
