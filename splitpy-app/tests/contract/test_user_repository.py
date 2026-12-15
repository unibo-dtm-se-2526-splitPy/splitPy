"""Contract every UserRepository implementation must pass, in memory and on a database alike."""

from uuid import UUID

import pytest

from splitpy_app.adapters.persistence.database import SqlAlchemyUserRepository
from splitpy_app.adapters.persistence.in_memory import InMemoryUserRepository
from splitpy_core.domain.errors import EmailAlreadyRegistered, UserNotFound
from splitpy_core.domain.ids import UserId
from splitpy_core.domain.user import Email, User

ALICE = UserId(UUID(int=1))
BOB = UserId(UUID(int=2))
ALICE_EMAIL = Email("alice@example.com")
HASH = "$argon2id$v=19$m=65536,t=3,p=4$c2FsdA$aGFzaA"


def alice() -> User:
    return User(ALICE, ALICE_EMAIL, "Alice", HASH)


@pytest.fixture(params=["in_memory", "sqlite", "postgres"])
def repository(request):
    if request.param == "in_memory":
        yield InMemoryUserRepository()
        return
    with request.getfixturevalue("database")(request.param)() as session:
        yield SqlAlchemyUserRepository(session)


class TestGet:
    def test_rf01_unknown_user_is_not_found(self, repository):
        with pytest.raises(UserNotFound):
            repository.get(ALICE)

    def test_rf01_added_user_is_loaded_with_everything_it_holds(self, repository):
        repository.add(alice())
        assert repository.get(ALICE) == alice()


class TestGetByEmail:
    def test_rf02_user_is_found_by_email(self, repository):
        repository.add(alice())
        assert repository.get_by_email(ALICE_EMAIL) == alice()

    def test_rf02_unknown_email_is_not_found(self, repository):
        repository.add(alice())
        with pytest.raises(UserNotFound):
            repository.get_by_email(Email("bob@example.com"))


class TestAdd:
    def test_rf01_email_already_registered_is_rejected(self, repository):
        repository.add(alice())
        with pytest.raises(EmailAlreadyRegistered):
            repository.add(User(BOB, ALICE_EMAIL, "Bob", HASH))

    def test_rf01_users_with_different_emails_are_both_stored(self, repository):
        repository.add(alice())
        repository.add(User(BOB, Email("bob@example.com"), "Bob", HASH))
        assert repository.get(BOB).display_name == "Bob"
