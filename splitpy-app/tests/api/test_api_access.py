"""Access to every endpoint family: 401 without a valid token, 403 outside the group."""

import pytest
from api_support import API, SECRET, TOKEN_LIFETIME, api_client, as_user
from fastapi.testclient import TestClient
from support import ALICE, BOB, CAROL, FIRST_ID, GROUP_ID, T0, stored_group

from splitpy_app.adapters.persistence.in_memory import InMemoryUnitOfWork
from splitpy_app.adapters.rest.tokens import TokenIssuer

GROUP = f"{API}/groups/{GROUP_ID}"
EXPENSE = f"{GROUP}/expenses/{FIRST_ID}"
A, B, C = str(ALICE), str(BOB), str(CAROL)

DINNER = {
    "description": "Dinner",
    "amount": {"cents": 3000, "currency": "EUR"},
    "paid_by": A,
    "category": "FOOD",
    "occurred_on": "2026-01-15",
    "split": {"type": "EQUAL", "participants": [A, B]},
}
PAYMENT = {
    "debtor": B,
    "creditor": A,
    "amount": {"cents": 1500, "currency": "EUR"},
    "occurred_on": "2026-01-15",
}

# Every route of a group, with a body the use case would accept from a member.
GROUP_READS = [
    ("GET", GROUP, None),
    ("GET", f"{GROUP}/expenses", None),
    ("GET", EXPENSE, None),
    ("GET", f"{GROUP}/payments", None),
    ("GET", f"{GROUP}/balances", None),
    ("GET", f"{GROUP}/settlement", None),
    ("GET", f"{GROUP}/report?from=2026-01-01&to=2026-01-31", None),
    ("GET", f"{GROUP}/activity", None),
]
GROUP_WRITES = [
    ("PATCH", GROUP, {"status": "ARCHIVED"}),
    ("POST", f"{GROUP}/members", {"user_id": C}),
    ("DELETE", f"{GROUP}/members/{B}", None),
    ("POST", f"{GROUP}/expenses", DINNER),
    ("PATCH", EXPENSE, {"description": "Lunch"}),
    ("DELETE", EXPENSE, None),
    ("POST", f"{GROUP}/payments", PAYMENT),
]
GROUP_ROUTES = GROUP_READS + GROUP_WRITES
USER_ROUTES = [
    ("GET", f"{API}/groups", None),
    ("POST", f"{API}/groups", {"name": "Trip", "currency": "EUR"}),
    ("GET", f"{API}/users/me", None),
]


def route_id(route: tuple[str, str, object]) -> str:
    method, path, _ = route
    return f"{method} {path.removeprefix(API)}"


def flat_with_a_dinner() -> TestClient:
    """Alice and Bob share a group with one expense, whose id is FIRST_ID."""
    uow = InMemoryUnitOfWork()
    stored_group(uow, BOB)
    client = api_client(uow)
    client.post(f"{GROUP}/expenses", json=DINNER, headers=as_user(ALICE))
    return client


def send(client: TestClient, route: tuple[str, str, object], headers: dict[str, str]):
    method, path, body = route
    return client.request(method, path, json=body, headers=headers)


def what_alice_sees(client: TestClient) -> list[object]:
    reads = [route for route in GROUP_READS if route[1] != EXPENSE]
    return [send(client, route, as_user(ALICE)).json() for route in reads]


@pytest.mark.parametrize("route", GROUP_ROUTES + USER_ROUTES, ids=route_id)
def test_rf02_every_endpoint_refuses_a_request_without_a_token(route):
    client = flat_with_a_dinner()

    response = send(client, route, headers={})

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["code"] == "UNAUTHENTICATED"


@pytest.mark.parametrize("route", GROUP_ROUTES + USER_ROUTES, ids=route_id)
@pytest.mark.parametrize(
    "token",
    [
        "not-a-token",
        TokenIssuer(SECRET, TOKEN_LIFETIME).issue(ALICE, at=T0),
        TokenIssuer("another-secret-of-at-least-32-bytes", TOKEN_LIFETIME).issue(ALICE, at=T0),
    ],
    ids=["not a token", "expired", "foreign signature"],
)
def test_rf02_every_endpoint_refuses_an_invalid_token(route, token):
    client = flat_with_a_dinner()

    response = send(client, route, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("route", GROUP_ROUTES, ids=route_id)
def test_rf03_outsider_is_forbidden_on_every_group_endpoint(route):
    client = flat_with_a_dinner()
    before = what_alice_sees(client)

    response = send(client, route, as_user(CAROL))

    assert response.status_code == 403
    assert response.json()["code"] == "NOT_A_GROUP_MEMBER"
    assert what_alice_sees(client) == before


@pytest.mark.parametrize("route", GROUP_ROUTES, ids=route_id)
def test_rf03_former_member_is_forbidden_on_every_group_endpoint(route):
    client = flat_with_a_dinner()
    client.post(f"{GROUP}/payments", json=PAYMENT, headers=as_user(BOB))
    removed = client.delete(f"{GROUP}/members/{B}", headers=as_user(ALICE))
    assert removed.status_code == 204
    before = what_alice_sees(client)

    response = send(client, route, as_user(BOB))

    assert response.status_code == 403
    assert response.json()["code"] == "NOT_A_GROUP_MEMBER"
    assert what_alice_sees(client) == before
