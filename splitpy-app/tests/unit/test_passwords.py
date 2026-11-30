"""Argon2id password hashes (RNF-08): salted, and never the password itself."""

from splitpy_app.adapters.system.passwords import Argon2PasswordHasher

PASSWORD = "correct horse"
HASHER = Argon2PasswordHasher()


class TestArgon2PasswordHasher:
    def test_rnf08_hash_is_argon2id_and_does_not_hold_the_password(self):
        password_hash = HASHER.hash(PASSWORD)
        assert password_hash.startswith("$argon2id$")
        assert PASSWORD not in password_hash

    def test_rnf08_same_password_hashes_differently_each_time(self):
        assert HASHER.hash(PASSWORD) != HASHER.hash(PASSWORD)

    def test_rf02_right_password_is_verified(self):
        assert HASHER.verify(HASHER.hash(PASSWORD), PASSWORD)

    def test_rf02_wrong_password_is_not_verified(self):
        assert not HASHER.verify(HASHER.hash(PASSWORD), "wrong")

    def test_rf02_malformed_hash_verifies_nothing(self):
        assert not HASHER.verify("not a hash", PASSWORD)
