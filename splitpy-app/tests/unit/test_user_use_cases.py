"""Registration and login (RF-01, RF-02): the use cases see a password only to hash or check it."""

import pytest
from support import FIRST_ID, PlainHasher, SequentialIds

from splitpy_app.adapters.persistence.in_memory import InMemoryUnitOfWork
from splitpy_app.application.use_cases.users import Login, RegisterUser
from splitpy_core.domain.errors import EmailAlreadyRegistered, InvalidCredentials
from splitpy_core.domain.ids import UserId
from splitpy_core.domain.user import Email, User

EMAIL = Email("alice@example.com")
PASSWORD = "correct horse"


def register(uow: InMemoryUnitOfWork, hasher: PlainHasher) -> User:
    return RegisterUser(uow, SequentialIds(), hasher).execute(
        email=EMAIL, display_name="Alice", password=PASSWORD
    )


class TestRegisterUser:
    def test_rf01_user_is_stored_with_a_new_id_and_the_hash_of_the_password(self):
        uow = InMemoryUnitOfWork()

        user = register(uow, PlainHasher())

        assert user == User(UserId(FIRST_ID), EMAIL, "Alice", f"hashed:{PASSWORD}")
        with uow:
            assert uow.users.get(user.id) == user

    def test_rf01_email_already_registered_is_rejected(self):
        uow = InMemoryUnitOfWork()
        register(uow, PlainHasher())

        with pytest.raises(EmailAlreadyRegistered):
            register(uow, PlainHasher())


class TestLogin:
    @pytest.fixture
    def uow(self) -> InMemoryUnitOfWork:
        uow = InMemoryUnitOfWork()
        register(uow, PlainHasher())
        return uow

    def test_rf02_right_password_logs_the_user_in(self, uow):
        user = Login(uow, PlainHasher()).execute(email=EMAIL, password=PASSWORD)
        assert user.email == EMAIL

    def test_rf02_wrong_password_is_rejected(self, uow):
        with pytest.raises(InvalidCredentials):
            Login(uow, PlainHasher()).execute(email=EMAIL, password="wrong")

    def test_rf02_unknown_email_is_rejected_as_a_wrong_password(self, uow):
        with pytest.raises(InvalidCredentials) as unknown:
            Login(uow, PlainHasher()).execute(email=Email("bob@example.com"), password=PASSWORD)
        with pytest.raises(InvalidCredentials) as wrong:
            Login(uow, PlainHasher()).execute(email=EMAIL, password="wrong")
        assert str(unknown.value) == str(wrong.value)

    def test_rf02_unknown_email_still_costs_a_hash(self, uow):
        # Otherwise how long the answer takes would tell which emails are registered.
        hasher = PlainHasher()
        with pytest.raises(InvalidCredentials):
            Login(uow, hasher).execute(email=Email("bob@example.com"), password=PASSWORD)
        assert hasher.hashed == [PASSWORD]
