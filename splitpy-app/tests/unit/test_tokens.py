"""The JWT of a logged-in user is signed in the REST adapter: the domain never sees it (ADR-12)."""

from datetime import timedelta

import jwt
from support import ALICE, NOW

from splitpy_app.adapters.rest.tokens import ALGORITHM, TokenIssuer

SECRET = "a-secret-for-the-tests-of-32-bytes"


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
