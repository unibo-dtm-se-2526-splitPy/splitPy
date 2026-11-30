"""Registration and login: the only endpoints a caller reaches without being anyone (RF-01, RF-02)."""

import jwt
from api_support import API, SECRET, api_client
from support import FIRST_ID

from splitpy_app.adapters.persistence.in_memory import InMemoryUnitOfWork
from splitpy_app.adapters.rest.tokens import ALGORITHM

REGISTER = f"{API}/auth/register"
LOGIN = f"{API}/auth/login"
PASSWORD = "correct horse"
ALICE = {"email": "alice@example.com", "display_name": "Alice", "password": PASSWORD}


def registered_client():
    client = api_client(InMemoryUnitOfWork())
    client.post(REGISTER, json=ALICE)
    return client


class TestRegister:
    def test_rf01_user_is_registered(self):
        response = api_client(InMemoryUnitOfWork()).post(REGISTER, json=ALICE)

        assert response.status_code == 201
        assert response.json() == {
            "id": str(FIRST_ID),
            "email": "alice@example.com",
            "display_name": "Alice",
        }

    def test_rnf08_password_and_hash_never_appear_in_the_response(self):
        response = api_client(InMemoryUnitOfWork()).post(REGISTER, json=ALICE)

        assert PASSWORD not in response.text
        assert "argon2" not in response.text

    def test_rf01_email_already_registered_in_any_case_is_a_conflict(self):
        response = registered_client().post(
            REGISTER, json=ALICE | {"email": "Alice@Example.com", "display_name": "Other"}
        )

        assert response.status_code == 409
        assert response.json()["code"] == "EMAIL_ALREADY_REGISTERED"

    def test_rf01_malformed_email_is_unprocessable(self):
        response = api_client(InMemoryUnitOfWork()).post(REGISTER, json=ALICE | {"email": "alice"})

        assert response.status_code == 422
        assert response.json()["code"] == "INVALID_EMAIL"

    def test_rf01_short_password_is_unprocessable_and_not_echoed(self):
        response = api_client(InMemoryUnitOfWork()).post(
            REGISTER, json=ALICE | {"password": "secret7"}
        )

        assert response.status_code == 422
        assert response.json()["code"] == "VALIDATION_ERROR"
        assert "secret7" not in response.text

    def test_rf01_display_name_cannot_be_empty(self):
        response = api_client(InMemoryUnitOfWork()).post(
            REGISTER, json=ALICE | {"display_name": ""}
        )

        assert response.status_code == 422


class TestLogin:
    def test_rf02_login_returns_a_bearer_token_for_the_user(self):
        response = registered_client().post(
            LOGIN, json={"email": "alice@example.com", "password": PASSWORD}
        )

        assert response.status_code == 200
        body = response.json()
        assert body["token_type"] == "bearer"
        claims = jwt.decode(
            body["access_token"], SECRET, algorithms=[ALGORITHM], options={"verify_exp": False}
        )
        assert claims["sub"] == str(FIRST_ID)

    def test_rf02_email_is_read_in_any_case(self):
        response = registered_client().post(
            LOGIN, json={"email": " ALICE@example.com", "password": PASSWORD}
        )

        assert response.status_code == 200

    def test_rf02_wrong_password_is_unauthenticated(self):
        response = registered_client().post(
            LOGIN, json={"email": "alice@example.com", "password": "wrong password"}
        )

        assert response.status_code == 401
        assert response.json()["code"] == "INVALID_CREDENTIALS"

    def test_rf02_unknown_email_is_unauthenticated(self):
        response = registered_client().post(
            LOGIN, json={"email": "bob@example.com", "password": PASSWORD}
        )

        assert response.status_code == 401
        assert response.json()["code"] == "INVALID_CREDENTIALS"


class TestMe:
    def test_rf02_logged_in_user_reads_their_profile(self):
        client = registered_client()
        token = client.post(LOGIN, json={"email": "alice@example.com", "password": PASSWORD})

        response = client.get(
            f"{API}/users/me", headers={"Authorization": f"Bearer {token.json()['access_token']}"}
        )

        assert response.status_code == 200
        assert response.json() == {
            "id": str(FIRST_ID),
            "email": "alice@example.com",
            "display_name": "Alice",
        }

    def test_rf02_profile_needs_a_token(self):
        response = registered_client().get(f"{API}/users/me")

        assert response.status_code == 401
