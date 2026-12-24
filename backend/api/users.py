"""Users: for now, only the logged-in one."""

from fastapi import APIRouter

from backend.api.dependencies import CurrentUserDep
from backend.schemas.user import UserResponse

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
def read_current_user(user: CurrentUserDep) -> UserResponse:
    """Return the logged-in user."""
    return UserResponse.model_validate(user)
