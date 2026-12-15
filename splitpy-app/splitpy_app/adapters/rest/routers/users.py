"""The profile of the logged-in user (RF-02)."""

from fastapi import APIRouter

from splitpy_app.adapters.rest.dependencies import AppServices, CurrentUser
from splitpy_app.adapters.rest.schemas.users import UserResponse
from splitpy_app.application.use_cases.users import GetUser

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
def me(by: CurrentUser, services: AppServices) -> UserResponse:
    return UserResponse.from_domain(GetUser(services.units()).execute(user_id=by))
