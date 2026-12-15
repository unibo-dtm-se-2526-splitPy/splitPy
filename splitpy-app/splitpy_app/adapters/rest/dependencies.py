"""What the routers receive from FastAPI: the acting user and the services of the use cases."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, Request

from splitpy_app.adapters.rest.problems import Unauthenticated
from splitpy_app.adapters.rest.tokens import InvalidToken, TokenIssuer
from splitpy_app.application.ports import UnitOfWork
from splitpy_core.domain.ids import UserId
from splitpy_core.ports.clock import Clock
from splitpy_core.ports.id_generator import IdGenerator
from splitpy_core.ports.password_hasher import PasswordHasher


@dataclass(frozen=True, slots=True)
class Services:
    """units builds the unit of work of one request: a database session cannot be shared."""

    units: Callable[[], UnitOfWork]
    clock: Clock
    ids: IdGenerator
    passwords: PasswordHasher
    tokens: TokenIssuer


def services(request: Request) -> Services:
    return request.app.state.services


AppServices = Annotated[Services, Depends(services)]


def current_user(
    services: AppServices, authorization: Annotated[str | None, Header()] = None
) -> UserId:
    """The user of the bearer token issued at login (RF-02)."""
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise Unauthenticated("missing bearer token")
    try:
        return services.tokens.subject_of(token, at=services.clock.now())
    except InvalidToken as error:
        raise Unauthenticated(str(error)) from None


CurrentUser = Annotated[UserId, Depends(current_user)]
