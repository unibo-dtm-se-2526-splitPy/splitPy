"""Registration and login on the wire: the password goes in, never out (RNF-08)."""

from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, SecretStr

from splitpy_app.adapters.rest.schemas.base import Schema
from splitpy_core.domain.user import Email, User

# Secret, so that the password never shows in a repr or a log line.
Password = Annotated[SecretStr, Field(min_length=8)]


class RegisterRequest(Schema):
    email: str
    display_name: Annotated[str, Field(min_length=1)]
    password: Password

    def command(self) -> dict[str, object]:
        return {
            "email": Email.parse(self.email),
            "display_name": self.display_name,
            "password": self.password.get_secret_value(),
        }


class LoginRequest(Schema):
    email: str
    password: SecretStr

    def command(self) -> dict[str, object]:
        return {"email": Email.parse(self.email), "password": self.password.get_secret_value()}


class UserResponse(Schema):
    id: UUID
    email: str
    display_name: str

    @classmethod
    def from_domain(cls, user: User) -> Self:
        return cls(id=user.id.value, email=user.email.address, display_name=user.display_name)


class TokenResponse(Schema):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
