"""The JWT of a logged-in user is signed in the REST adapter: the domain never sees it (ADR-12)."""

from datetime import timedelta

import jwt
import pytest
from support import ALICE, NOW

from splitpy_app.adapters.rest.tokens import ALGORITHM, InvalidToken, TokenIssuer

SECRET = "a-secret-for-the-tests-of-32-bytes"
TOKENS = TokenIssuer(SECRET, timedelta(hours=1))


class TestTokenIssuer:
    def test_rf02_token_names_the_user_and_expires_after_its_lifetime(self):
        token = TokenIssuer(SECRET, timedelta(hours=1)).issue(ALICE, at=NOW)

        # The fixed clock of the tests is in the past: only the claims are checked here.
        claims = jwt.decode(token, SECRET, algorithms=[ALGORITHM], options={"verify_exp": False})

        assert claims == {
            "sub": str(ALICE),
            "iat": int(NOW.timestamp()),
            "exp": int((NOW + timedelta(hours=1)).timestamp()),
        }


class TestReadToken:
    def test_rf02_token_gives_back_its_user(self):
        token = TOKENS.issue(ALICE, at=NOW)

        assert TOKENS.subject_of(token, at=NOW + timedelta(minutes=59)) == ALICE

    def test_rf02_token_expires_at_the_end_of_its_lifetime(self):
        token = TOKENS.issue(ALICE, at=NOW)

        with pytest.raises(InvalidToken):
            TOKENS.subject_of(token, at=NOW + timedelta(hours=1))

    def test_rf02_token_signed_with_another_secret_is_refused(self):
        token = TokenIssuer("another-secret-of-at-least-32-bytes", timedelta(hours=1)).issue(
            ALICE, at=NOW
        )

        with pytest.raises(InvalidToken):
            TOKENS.subject_of(token, at=NOW)

    @pytest.mark.parametrize(
        "claims",
        [{"exp": 0}, {"sub": "alice", "exp": 2**40}],
        ids=["without subject", "subject not a uuid"],
    )
    def test_rf02_token_without_a_user_is_refused(self, claims):
        token = jwt.encode(claims, SECRET, algorithm=ALGORITHM)

        with pytest.raises(InvalidToken):
            TOKENS.subject_of(token, at=NOW)

    def test_rf02_text_that_is_not_a_token_is_refused(self):
        with pytest.raises(InvalidToken):
            TOKENS.subject_of("not-a-token", at=NOW)
