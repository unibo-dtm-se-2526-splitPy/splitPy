"""The entry point of the server: services built from the environment (design §07)."""

from datetime import timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from splitpy_app.main import ConfigurationError, Settings, app

ALEMBIC_INI = Path(__file__).parents[2] / "alembic.ini"
SECRET = "a-secret-for-the-tests-of-32-bytes"
ENVIRON = {"DATABASE_URL": "sqlite:///splitpy.db", "JWT_SECRET": SECRET}


class TestSettings:
    def test_rnf07_settings_are_read_from_the_environment(self):
        settings = Settings.from_environ({**ENVIRON, "JWT_TTL_MINUTES": "15"})
        assert settings.database_url == "sqlite:///splitpy.db"
        assert settings.jwt_secret == SECRET
        assert settings.jwt_ttl == timedelta(minutes=15)

    def test_rnf07_token_lifetime_defaults_to_one_hour(self):
        assert Settings.from_environ(ENVIRON).jwt_ttl == timedelta(hours=1)

    def test_rnf07_missing_variables_are_all_named(self):
        with pytest.raises(ConfigurationError, match="DATABASE_URL, JWT_SECRET"):
            Settings.from_environ({"DATABASE_URL": ""})

    def test_rnf07_secret_shorter_than_32_bytes_is_refused(self):
        with pytest.raises(ConfigurationError, match="JWT_SECRET"):
            Settings.from_environ({**ENVIRON, "JWT_SECRET": "too-short"})

    @pytest.mark.parametrize("minutes", ["0", "-5", "an hour"])
    def test_rnf07_token_lifetime_must_be_a_positive_number_of_minutes(self, minutes):
        with pytest.raises(ConfigurationError, match="JWT_TTL_MINUTES"):
            Settings.from_environ({**ENVIRON, "JWT_TTL_MINUTES": minutes})

    def test_rnf08_secret_is_not_in_the_repr(self):
        assert SECRET not in repr(Settings.from_environ(ENVIRON))


def test_rnf07_server_built_from_the_environment_registers_and_logs_in(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'splitpy.db'}"
    config = Config(ALEMBIC_INI)
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("JWT_SECRET", SECRET)
    client = TestClient(app())
    credentials = {"email": "alice@example.com", "password": "correct horse"}

    registered = client.post("/api/v1/auth/register", json={**credentials, "display_name": "Alice"})
    token = client.post("/api/v1/auth/login", json=credentials).json()["access_token"]
    me = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})

    assert registered.status_code == 201
    assert me.status_code == 200
    assert me.json()["id"] == registered.json()["id"]
