"""Identity context: a user is an email, a display name and the hash of a password."""

from dataclasses import FrozenInstanceError, fields

import pytest
from support import ALICE

from splitpy_core.domain.errors import InvalidEmail
from splitpy_core.domain.user import Email, User

HASH = "$argon2id$v=19$m=65536,t=3,p=4$c2FsdA$aGFzaA"


def alice() -> User:
    return User(ALICE, Email("alice@example.com"), "Alice", HASH)


class TestEmail:
    def test_rf01_address_is_read_in_lowercase_without_surrounding_spaces(self):
        assert Email.parse("  Alice@Example.COM ") == Email("alice@example.com")

    @pytest.mark.parametrize(
        "address",
        ["", "alice", "alice@", "@example.com", "alice@example", "al ice@example.com", "a@b@c.com"],
    )
    def test_rf01_malformed_address_is_rejected(self, address):
        with pytest.raises(InvalidEmail):
            Email.parse(address)

    def test_rf01_address_that_is_not_lowercase_is_rejected(self):
        # Two spellings of one address would register two users.
        with pytest.raises(InvalidEmail):
            Email("Alice@example.com")

    def test_rf01_email_is_immutable(self):
        email = Email("alice@example.com")
        with pytest.raises(FrozenInstanceError):
            email.address = "bob@example.com"


class TestUser:
    def test_rf01_user_has_an_id_an_email_a_display_name_and_a_password_hash(self):
        user = alice()
        assert (user.id, user.email, user.display_name, user.password_hash) == (
            ALICE,
            Email("alice@example.com"),
            "Alice",
            HASH,
        )

    def test_rnf08_user_keeps_no_plain_password(self):
        assert {field.name for field in fields(User)} == {
            "id",
            "email",
            "display_name",
            "password_hash",
        }

    def test_rnf08_password_hash_is_left_out_of_the_repr(self):
        assert HASH not in repr(alice())

    def test_rf01_user_is_immutable(self):
        user = alice()
        with pytest.raises(FrozenInstanceError):
            user.display_name = "Bob"
