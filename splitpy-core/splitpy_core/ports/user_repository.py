"""Storage port for the User aggregate of the Identity context."""

from typing import Protocol

from splitpy_core.domain.ids import UserId
from splitpy_core.domain.user import Email, User


class UserRepository(Protocol):
    def get(self, user_id: UserId) -> User:
        """Raises UserNotFound."""
        ...

    def get_by_email(self, email: Email) -> User:
        """Raises UserNotFound."""
        ...

    def add(self, user: User) -> None:
        """Raises EmailAlreadyRegistered if another user has the same email."""
        ...
