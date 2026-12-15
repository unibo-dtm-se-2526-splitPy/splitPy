"""The User aggregate of the Identity context: groups know a user only by their UserId."""

import re
from dataclasses import dataclass, field
from typing import Self

from splitpy_core.domain.errors import InvalidEmail
from splitpy_core.domain.ids import UserId

# Only the shape: whether the address exists is not something the domain can know.
EMAIL_SHAPE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


@dataclass(frozen=True, slots=True)
class Email:
    """Lowercase, so that one address cannot register twice with another spelling."""

    address: str

    def __post_init__(self) -> None:
        if not EMAIL_SHAPE.fullmatch(self.address):
            raise InvalidEmail(f"{self.address!r} is not an email address")
        if self.address != self.address.lower():
            raise InvalidEmail(f"{self.address!r} is not in lowercase")

    @classmethod
    def parse(cls, text: str) -> Self:
        return cls(text.strip().lower())


@dataclass(frozen=True, slots=True)
class User:
    """Only the hash of the password ever reaches the domain (RNF-08)."""

    id: UserId
    email: Email
    display_name: str
    password_hash: str = field(repr=False)
