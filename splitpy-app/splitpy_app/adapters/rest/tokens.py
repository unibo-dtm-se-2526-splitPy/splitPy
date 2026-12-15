"""The JWT of a logged-in user: signed and read in the REST adapter only (ADR-12)."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from uuid import UUID

import jwt

from splitpy_core.domain.ids import UserId

ALGORITHM = "HS256"


class InvalidToken(Exception):
    pass


@dataclass(frozen=True, slots=True)
class TokenIssuer:
    secret: str = field(repr=False)
    lifetime: timedelta

    def issue(self, user_id: UserId, *, at: datetime) -> str:
        claims = {"sub": str(user_id), "iat": at, "exp": at + self.lifetime}
        return jwt.encode(claims, self.secret, algorithm=ALGORITHM)

    def subject_of(self, token: str, *, at: datetime) -> UserId:
        """The user the token was issued to. Expiry is checked against the clock of the app."""
        try:
            claims = jwt.decode(
                token,
                self.secret,
                algorithms=[ALGORITHM],
                options={"require": ["sub", "exp"], "verify_exp": False, "verify_iat": False},
            )
            user = UserId(UUID(claims["sub"]))
        except (jwt.InvalidTokenError, ValueError):
            raise InvalidToken("not a token of this server") from None
        if at.timestamp() >= claims["exp"]:
            raise InvalidToken("expired token")
        return user
