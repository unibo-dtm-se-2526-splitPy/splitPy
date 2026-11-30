"""Hashing port: the domain never sees which algorithm protects the passwords (RNF-08)."""

from typing import Protocol


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password_hash: str, password: str) -> bool:
        """False for a wrong password; never raises for one."""
        ...
