"""Creation and reading of the access tokens, which are signed JWTs."""

from datetime import UTC, datetime, timedelta

import jwt

ALGORITHM = "HS256"
TOKEN_LIFETIME = timedelta(days=7)


def create_access_token(user_id: int, secret_key: bytes) -> str:
    """Return a token that identifies the user until it expires."""
    # The JWT standard wants the subject as text, and PyJWT refuses a number.
    claims = {"sub": str(user_id), "exp": datetime.now(UTC) + TOKEN_LIFETIME}
    return jwt.encode(claims, secret_key, algorithm=ALGORITHM)


def read_user_id(token: str, secret_key: bytes) -> int | None:
    """Return the id of the token's user, or None when the token is invalid or expired."""
    try:
        claims = jwt.decode(
            token, secret_key, algorithms=[ALGORITHM], options={"require": ["sub", "exp"]}
        )
    except jwt.InvalidTokenError:
        return None
    return int(claims["sub"])
