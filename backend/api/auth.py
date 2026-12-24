"""Registration and login."""

from fastapi import APIRouter, HTTPException, status

from backend.api.dependencies import LoginLimiterDep, SecretKeyDep
from backend.db.session import SessionDep
from backend.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from backend.schemas.user import UserResponse
from backend.services.auth import (
    InvalidCredentialsError,
    TooManyFailedLoginsError,
    UsernameTakenError,
    authenticate_user,
    register_user,
)
from backend.services.tokens import create_access_token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, session: SessionDep) -> UserResponse:
    """Create a user."""
    try:
        user = register_user(session, body.username, body.password)
    except UsernameTakenError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, "Username already taken") from error
    return UserResponse.model_validate(user)


@router.post("/login")
def log_in(
    body: LoginRequest, session: SessionDep, limiter: LoginLimiterDep, secret_key: SecretKeyDep
) -> TokenResponse:
    """Exchange a username and password for an access token."""
    try:
        user = authenticate_user(session, limiter, body.username, body.password)
    except InvalidCredentialsError as error:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid username or password") from error
    except TooManyFailedLoginsError as error:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed logins",
            headers={"Retry-After": str(error.retry_after)},
        ) from error
    return TokenResponse(access_token=create_access_token(user.id, secret_key))
