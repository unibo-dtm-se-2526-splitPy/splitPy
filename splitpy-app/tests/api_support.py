"""The API on an in-memory unit of work, for the tests of the routers."""

from collections.abc import Callable
from datetime import timedelta

from fastapi.testclient import TestClient
from support import NOW, FixedClock, SequentialIds

from splitpy_app.adapters.persistence.in_memory import InMemoryUnitOfWork
from splitpy_app.adapters.rest.app import Services, create_app
from splitpy_app.adapters.rest.tokens import TokenIssuer
from splitpy_app.adapters.system.passwords import Argon2PasswordHasher
from splitpy_app.application.ports import UnitOfWork
from splitpy_core.domain.ids import UserId

API = "/api/v1"
SECRET = "a-secret-for-the-tests-of-32-bytes"
TOKEN_LIFETIME = timedelta(hours=1)


def services(units: Callable[[], UnitOfWork]) -> Services:
    """Fixed clock and sequential ids, as in the tests of the use cases."""
    return Services(
        units=units,
        clock=FixedClock(),
        ids=SequentialIds(),
        passwords=Argon2PasswordHasher(),
        tokens=TokenIssuer(SECRET, TOKEN_LIFETIME),
    )


def api_client(uow: InMemoryUnitOfWork) -> TestClient:
    return TestClient(create_app(services(lambda: uow)))


def as_user(user: UserId) -> dict[str, str]:
    """The header of a user logged in at the instant of the fixed clock."""
    token = TokenIssuer(SECRET, TOKEN_LIFETIME).issue(user, at=NOW)
    return {"Authorization": f"Bearer {token}"}
