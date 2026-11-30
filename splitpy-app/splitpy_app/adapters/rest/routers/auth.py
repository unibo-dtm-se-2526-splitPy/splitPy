"""Registration and login (RF-01, RF-02): the only endpoints reached without a token."""

from fastapi import APIRouter

from splitpy_app.adapters.rest.dependencies import AppServices
from splitpy_app.adapters.rest.schemas.users import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from splitpy_app.application.use_cases.users import Login, RegisterUser

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201)
def register(request: RegisterRequest, services: AppServices) -> UserResponse:
    user = RegisterUser(services.units(), services.ids, services.passwords).execute(
        **request.command()
    )
    return UserResponse.from_domain(user)


@router.post("/login")
def login(request: LoginRequest, services: AppServices) -> TokenResponse:
    user = Login(services.units(), services.passwords).execute(**request.command())
    return TokenResponse(access_token=services.tokens.issue(user.id, at=services.clock.now()))
