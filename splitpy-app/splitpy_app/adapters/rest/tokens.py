"""The JWT of a logged-in user: signed here, in the REST adapter, never seen by the domain (ADR-12)."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta

import jwt

from splitpy_core.domain.ids import UserId

ALGORITHM = "HS256"


@dataclass(frozen=True, slots=True)
class TokenIssuer:
    secret: str = field(repr=False)
    lifetime: timedelta

    def issue(self, user_id: UserId, *, at: datetime) -> str:
        claims = {"sub": str(user_id), "iat": at, "exp": at + self.lifetime}
        return jwt.encode(claims, self.secret, algorithm=ALGORITHM)
