"""Entry point of the server: the services are built from the environment (design §07).

Run with `uvicorn --factory splitpy_app.main:app`, so the environment is read when the server
starts and not when the module is imported.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Self

from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from splitpy_app.adapters.persistence.database import SqlAlchemyUnitOfWork
from splitpy_app.adapters.rest.app import create_app
from splitpy_app.adapters.rest.dependencies import Services
from splitpy_app.adapters.rest.tokens import TokenIssuer
from splitpy_app.adapters.system.clock import SystemClock
from splitpy_app.adapters.system.ids import RandomIds
from splitpy_app.adapters.system.passwords import Argon2PasswordHasher

REQUIRED = ("DATABASE_URL", "JWT_SECRET")
# An HS256 key shorter than the hash is weaker than the signature (RFC 7518, §3.2).
MIN_SECRET_BYTES = 32
DEFAULT_TTL_MINUTES = "60"


class ConfigurationError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str = field(repr=False)
    jwt_secret: str = field(repr=False)
    jwt_ttl: timedelta

    @classmethod
    def from_environ(cls, environ: Mapping[str, str]) -> Self:
        missing = [name for name in REQUIRED if not environ.get(name)]
        if missing:
            raise ConfigurationError(f"missing environment variables: {', '.join(missing)}")
        secret = environ["JWT_SECRET"]
        if len(secret.encode()) < MIN_SECRET_BYTES:
            raise ConfigurationError(f"JWT_SECRET must be at least {MIN_SECRET_BYTES} bytes")
        minutes = environ.get("JWT_TTL_MINUTES", DEFAULT_TTL_MINUTES)
        if not minutes.isdigit() or int(minutes) == 0:
            raise ConfigurationError("JWT_TTL_MINUTES must be a positive number of minutes")
        return cls(environ["DATABASE_URL"], secret, timedelta(minutes=int(minutes)))


def build_services(settings: Settings) -> Services:
    sessions = sessionmaker(create_engine(settings.database_url))
    return Services(
        units=lambda: SqlAlchemyUnitOfWork(sessions),
        clock=SystemClock(),
        ids=RandomIds(),
        passwords=Argon2PasswordHasher(),
        tokens=TokenIssuer(settings.jwt_secret, settings.jwt_ttl),
    )


def app() -> FastAPI:
    return create_app(build_services(Settings.from_environ(os.environ)))
