"""Use cases of the Identity context: register a user and log them in (RF-01, RF-02)."""

from splitpy_app.application.ports import UnitOfWork
from splitpy_core.domain.errors import InvalidCredentials, UserNotFound
from splitpy_core.domain.ids import UserId
from splitpy_core.domain.user import Email, User
from splitpy_core.ports.id_generator import IdGenerator
from splitpy_core.ports.password_hasher import PasswordHasher


class RegisterUser:
    def __init__(self, uow: UnitOfWork, ids: IdGenerator, passwords: PasswordHasher) -> None:
        self._uow = uow
        self._ids = ids
        self._passwords = passwords

    def execute(self, *, email: Email, display_name: str, password: str) -> User:
        user = User(UserId(self._ids.new_id()), email, display_name, self._passwords.hash(password))
        with self._uow:
            self._uow.users.add(user)
            self._uow.commit()
        return user


class Login:
    def __init__(self, uow: UnitOfWork, passwords: PasswordHasher) -> None:
        self._uow = uow
        self._passwords = passwords

    def execute(self, *, email: Email, password: str) -> User:
        """The same error for an unknown email and a wrong password: neither tells which it was."""
        with self._uow:
            try:
                user = self._uow.users.get_by_email(email)
            except UserNotFound:
                # Hashing anyway takes as long as a wrong password would.
                self._passwords.hash(password)
                raise InvalidCredentials("wrong email or password") from None
        if not self._passwords.verify(user.password_hash, password):
            raise InvalidCredentials("wrong email or password")
        return user


class GetUser:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def execute(self, *, user_id: UserId) -> User:
        with self._uow:
            return self._uow.users.get(user_id)
