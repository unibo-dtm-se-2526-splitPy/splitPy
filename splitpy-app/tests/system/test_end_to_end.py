"""End-to-end scenarios on the REST API, one class per requirement (RF-01, RF-02, RF-04 to RF-16).

Every fact goes through a request, as a client would record it: nothing is stored behind the API.
The token check and the membership guard (rest of RF-02, RF-03) come with the authentication.
"""

import pytest
from api_support import API, api_client, as_user
from fastapi.testclient import TestClient
from support import ALICE, BOB, CAROL, DAVE

from splitpy_app.adapters.persistence.in_memory import InMemoryUnitOfWork
from splitpy_core.domain.ids import UserId
from splitpy_core.domain.user import Email

GROUPS = f"{API}/groups"
A, B, C, D = (str(user) for user in (ALICE, BOB, CAROL, DAVE))


def euros(cents: int) -> dict[str, object]:
    return {"cents": cents, "currency": "EUR"}


def equally(*users: UserId) -> dict[str, object]:
    return {"type": "EQUAL", "participants": [str(user) for user in users]}


def expense(
    cents: int,
    paid_by: UserId,
    split: dict[str, object],
    *,
    category: str = "FOOD",
    on: str = "2026-01-15",
) -> dict[str, object]:
    return {
        "description": "Dinner",
        "amount": euros(cents),
        "paid_by": str(paid_by),
        "category": category,
        "occurred_on": on,
        "split": split,
    }


def payment(debtor: str, creditor: str, cents: int) -> dict[str, object]:
    return {
        "debtor": debtor,
        "creditor": creditor,
        "amount": euros(cents),
        "occurred_on": "2026-01-20",
    }


@pytest.fixture
def client() -> TestClient:
    return api_client(InMemoryUnitOfWork())


def new_group(client: TestClient, *members: UserId) -> str:
    """Alice founds a group in euros and adds the members; returns the path of the group."""
    created = client.post(GROUPS, json={"name": "Flat", "currency": "EUR"}, headers=as_user(ALICE))
    group = f"{GROUPS}/{created.json()['id']}"
    for member in members:
        client.post(f"{group}/members", json={"user_id": str(member)}, headers=as_user(ALICE))
    return group


def register(client: TestClient, group: str, body: dict[str, object]) -> dict[str, object]:
    response = client.post(f"{group}/expenses", json=body, headers=as_user(ALICE))
    assert response.status_code == 201
    return response.json()


def balances(client: TestClient, group: str) -> dict[str, int]:
    response = client.get(f"{group}/balances", headers=as_user(ALICE))
    return {user: amount["cents"] for user, amount in response.json()["by_member"].items()}


class TestRf01Register:
    def test_rf01_user_registers_once_and_only_the_hash_is_stored(self):
        uow = InMemoryUnitOfWork()
        client = api_client(uow)
        body = {"email": "alice@example.com", "display_name": "Alice", "password": "correct horse"}

        registered = client.post(f"{API}/auth/register", json=body)
        again = client.post(f"{API}/auth/register", json=body)

        assert registered.status_code == 201
        assert again.status_code == 409
        with uow:
            stored = uow.users.get_by_email(Email("alice@example.com"))
        assert stored.password_hash.startswith("$argon2id$")
        assert "correct horse" not in stored.password_hash


class TestRf02Login:
    def test_rf02_registered_user_gets_a_token_and_a_wrong_password_does_not(self, client):
        body = {"email": "alice@example.com", "display_name": "Alice", "password": "correct horse"}
        client.post(f"{API}/auth/register", json=body)

        logged_in = client.post(
            f"{API}/auth/login", json={"email": "alice@example.com", "password": "correct horse"}
        )
        refused = client.post(
            f"{API}/auth/login", json={"email": "alice@example.com", "password": "wrong horse"}
        )

        assert logged_in.status_code == 200
        assert logged_in.json()["access_token"]
        assert refused.status_code == 401


class TestRf04CreateGroup:
    def test_rf04_founder_is_the_admin_and_finds_the_group_in_their_list(self, client):
        group = new_group(client)

        detail = client.get(group, headers=as_user(ALICE)).json()
        listed = client.get(GROUPS, headers=as_user(ALICE)).json()

        assert [(m["user_id"], m["role"]) for m in detail["members"]] == [(A, "ADMIN")]
        assert [g["id"] for g in listed] == [detail["id"]]

    def test_rf04_currency_cannot_change_after_creation(self, client):
        group = new_group(client)

        response = client.patch(group, json={"currency": "USD"}, headers=as_user(ALICE))

        assert response.status_code == 422
        assert client.get(group, headers=as_user(ALICE)).json()["currency"] == "EUR"


class TestRf05Members:
    def test_rf05_only_the_admin_adds_members(self, client):
        group = new_group(client, BOB)

        response = client.post(f"{group}/members", json={"user_id": D}, headers=as_user(BOB))

        assert response.status_code == 403
        assert response.json()["code"] == "NOT_AN_ADMINISTRATOR"

    def test_rf05_member_is_removed_only_once_settled_and_history_stays(self, client):
        group = new_group(client, BOB, CAROL)
        dinner = register(client, group, expense(3000, ALICE, equally(ALICE, BOB, CAROL)))

        refused = client.delete(f"{group}/members/{B}", headers=as_user(ALICE))
        client.post(f"{group}/payments", json=payment(B, A, 1000), headers=as_user(BOB))
        removed = client.delete(f"{group}/members/{B}", headers=as_user(ALICE))

        assert refused.status_code == 422
        assert refused.json()["code"] == "MEMBER_HAS_NON_ZERO_BALANCE"
        assert removed.status_code == 204
        members = client.get(group, headers=as_user(ALICE)).json()["members"]
        assert [m["left_at"] is not None for m in members] == [False, True, False]
        kept = client.get(f"{group}/expenses/{dinner['id']}", headers=as_user(ALICE)).json()
        assert kept["shares"] == {A: 1000, B: 1000, C: 1000}
        assert balances(client, group) == {A: 1000, C: -1000}


class TestRf06RegisterExpense:
    def test_rf06_expense_is_registered_with_its_shares_and_moves_the_balances(self, client):
        group = new_group(client, BOB)

        dinner = register(client, group, expense(3000, ALICE, equally(ALICE, BOB)))

        assert dinner["shares"] == {A: 1500, B: 1500}
        assert balances(client, group) == {A: 1500, B: -1500}

    @pytest.mark.parametrize(
        "body",
        [
            pytest.param(expense(3000, DAVE, equally(ALICE, BOB)), id="payer"),
            pytest.param(expense(3000, ALICE, equally(ALICE, DAVE)), id="participant"),
        ],
    )
    def test_rf06_non_member_payer_or_participant_is_rejected(self, client, body):
        group = new_group(client, BOB)

        response = client.post(f"{group}/expenses", json=body, headers=as_user(ALICE))

        assert response.status_code == 422
        assert response.json()["code"] == "NOT_A_MEMBER"
        assert balances(client, group) == {A: 0, B: 0}


class TestRf07Splits:
    @pytest.mark.parametrize(
        ("cents", "split", "shares"),
        [
            pytest.param(1000, equally(ALICE, BOB, CAROL), {A: 334, B: 333, C: 333}, id="10.00/3"),
            pytest.param(1, equally(ALICE, BOB, CAROL), {A: 1, B: 0, C: 0}, id="0.01/3"),
            pytest.param(
                1000,
                {"type": "EXACT", "amounts": {A: 500, B: 250, C: 250}},
                {A: 500, B: 250, C: 250},
                id="exact",
            ),
            pytest.param(
                1000,
                {"type": "PERCENTAGE", "basis_points": {A: 3333, B: 3333, C: 3334}},
                {A: 333, B: 333, C: 334},
                id="percentage-with-remainder",
            ),
        ],
    )
    def test_rf07_shares_add_up_to_the_amount(self, client, cents, split, shares):
        group = new_group(client, BOB, CAROL)

        registered = register(client, group, expense(cents, ALICE, split))

        assert registered["shares"] == shares
        assert sum(registered["shares"].values()) == cents

    @pytest.mark.parametrize(
        ("split", "code"),
        [
            pytest.param(
                {"type": "EXACT", "amounts": {A: 500, B: 250, C: 249}},
                "SPLIT_DOES_NOT_MATCH_AMOUNT",
                id="exact",
            ),
            pytest.param(
                {"type": "PERCENTAGE", "basis_points": {A: 3333, B: 3333, C: 3333}},
                "PERCENTAGES_DO_NOT_SUM_TO_100",
                id="percentage",
            ),
        ],
    )
    def test_rf07_split_that_misses_the_amount_is_rejected(self, client, split, code):
        group = new_group(client, BOB, CAROL)

        response = client.post(
            f"{group}/expenses", json=expense(1000, ALICE, split), headers=as_user(ALICE)
        )

        assert response.status_code == 422
        assert response.json()["code"] == code


class TestRf08UpdateExpense:
    def test_rf08_correction_moves_the_balances_and_shows_in_the_feed(self, client):
        group = new_group(client, BOB, CAROL)
        dinner = register(client, group, expense(3000, ALICE, equally(ALICE, BOB, CAROL)))

        response = client.patch(
            f"{group}/expenses/{dinner['id']}",
            json={"amount": euros(6000), "category": "LEISURE", "occurred_on": "2026-01-16"},
            headers=as_user(BOB),
        )

        assert response.status_code == 200
        assert response.json()["shares"] == {A: 2000, B: 2000, C: 2000}
        assert balances(client, group) == {A: 4000, B: -2000, C: -2000}
        feed = client.get(f"{group}/activity", headers=as_user(ALICE)).json()["items"]
        assert feed[0]["type"] == "ExpenseUpdated"


class TestRf09RemoveExpense:
    def test_rf09_removed_expense_leaves_balances_list_and_report_but_not_the_feed(self, client):
        group = new_group(client, BOB)
        kept = register(client, group, expense(1000, ALICE, equally(ALICE, BOB)))
        removed = register(client, group, expense(3000, BOB, equally(ALICE, BOB)))

        response = client.delete(f"{group}/expenses/{removed['id']}", headers=as_user(BOB))

        assert response.status_code == 204
        assert balances(client, group) == {A: 500, B: -500}
        listed = client.get(f"{group}/expenses", headers=as_user(ALICE)).json()["items"]
        assert [e["id"] for e in listed] == [kept["id"]]
        report = client.get(
            f"{group}/report",
            params={"from": "2026-01-01", "to": "2026-01-31"},
            headers=as_user(ALICE),
        ).json()
        assert report["total"] == euros(1000)
        feed = client.get(f"{group}/activity", headers=as_user(ALICE)).json()["items"]
        assert [e["type"] for e in feed[:2]] == ["ExpenseRemoved", "ExpenseRegistered"]
        assert feed[1]["data"]["expense_id"] == removed["id"]


def shared_flat(client: TestClient) -> str:
    """Four flatmates, two expenses and one payment.

    Alice pays 30.00 for Alice, Bob and Carol; Bob pays 10.00 for all four;
    Carol gives Alice 5.00. Balances: Alice +12.50, Bob -2.50, Carol -7.50, Dave -2.50.
    """
    group = new_group(client, BOB, CAROL, DAVE)
    register(client, group, expense(3000, ALICE, equally(ALICE, BOB, CAROL)))
    register(client, group, expense(1000, BOB, equally(ALICE, BOB, CAROL, DAVE)))
    client.post(f"{group}/payments", json=payment(C, A, 500), headers=as_user(CAROL))
    return group


class TestRf10Balances:
    def test_rf10_one_balance_per_active_member_summing_to_zero(self, client):
        group = shared_flat(client)

        computed = balances(client, group)

        assert computed == {A: 1250, B: -250, C: -750, D: -250}
        assert sum(computed.values()) == 0


class TestRf11Settlement:
    def test_rf11_plan_zeroes_every_balance_with_at_most_n_minus_one_transfers(self, client):
        group = shared_flat(client)
        before = balances(client, group)

        transfers = client.get(f"{group}/settlement", headers=as_user(ALICE)).json()["transfers"]

        assert len(transfers) <= len(before) - 1
        after = dict(before)
        for transfer in transfers:
            after[transfer["debtor"]] += transfer["amount"]["cents"]
            after[transfer["creditor"]] -= transfer["amount"]["cents"]
        assert set(after.values()) == {0}


class TestRf12RecordPayment:
    def test_rf12_payment_moves_the_balances_of_the_two_members(self, client):
        group = shared_flat(client)

        response = client.post(f"{group}/payments", json=payment(B, A, 250), headers=as_user(BOB))

        assert response.status_code == 201
        assert balances(client, group) == {A: 1000, B: 0, C: -750, D: -250}

    def test_rf12_recording_the_whole_plan_zeroes_every_balance(self, client):
        group = shared_flat(client)
        plan = client.get(f"{group}/settlement", headers=as_user(ALICE)).json()["transfers"]

        for transfer in plan:
            body = payment(transfer["debtor"], transfer["creditor"], transfer["amount"]["cents"])
            client.post(f"{group}/payments", json=body, headers=as_user(ALICE))

        assert set(balances(client, group).values()) == {0}
        assert client.get(f"{group}/settlement", headers=as_user(ALICE)).json() == {"transfers": []}


class TestRf13Report:
    def test_rf13_report_counts_the_extremes_and_leaves_out_the_payments(self, client):
        group = new_group(client, BOB)
        register(client, group, expense(1000, ALICE, equally(ALICE, BOB), on="2026-01-01"))
        register(
            client,
            group,
            expense(500, BOB, equally(ALICE, BOB), category="TRANSPORT", on="2026-01-31"),
        )
        register(client, group, expense(9900, ALICE, equally(ALICE, BOB), on="2026-02-01"))
        client.post(f"{group}/payments", json=payment(B, A, 250), headers=as_user(BOB))

        report = client.get(
            f"{group}/report",
            params={"from": "2026-01-01", "to": "2026-01-31"},
            headers=as_user(ALICE),
        ).json()

        assert report["total"] == euros(1500)
        assert sum(m["cents"] for m in report["by_category"].values()) == 1500
        assert sum(m["cents"] for m in report["by_member"].values()) == 1500
        assert report["by_category"] == {"FOOD": euros(1000), "TRANSPORT": euros(500)}


class TestRf14ListExpenses:
    @pytest.fixture
    def group(self, client) -> str:
        group = new_group(client, BOB)
        for paid_by, category, on in [
            (ALICE, "FOOD", "2026-01-10"),
            (BOB, "HOUSING", "2026-01-20"),
            (BOB, "FOOD", "2026-01-05"),
            (ALICE, "FOOD", "2026-02-10"),
        ]:
            register(
                client, group, expense(1000, paid_by, equally(ALICE, BOB), category=category, on=on)
            )
        return group

    def listed(self, client, group, **params) -> list[str]:
        response = client.get(f"{group}/expenses", params=params, headers=as_user(BOB))
        assert response.status_code == 200
        return [e["occurred_on"] for e in response.json()["items"]]

    def test_rf14_filters_combine(self, client, group):
        assert self.listed(
            client, group, **{"from": "2026-01-01", "to": "2026-01-31"}, category="FOOD", paid_by=A
        ) == ["2026-01-10"]

    def test_rf14_pages_are_newest_first(self, client, group):
        pages = [self.listed(client, group, page=page, size=3) for page in (1, 2)]

        assert pages == [["2026-02-10", "2026-01-20", "2026-01-10"], ["2026-01-05"]]


class TestRf15Activity:
    def test_rf15_feed_tells_what_happened_newest_first_in_pages(self, client):
        group = new_group(client, BOB)
        register(client, group, expense(1000, ALICE, equally(ALICE, BOB)))
        client.post(f"{group}/payments", json=payment(B, A, 500), headers=as_user(BOB))

        pages = [
            client.get(
                f"{group}/activity", params={"page": page, "size": 3}, headers=as_user(BOB)
            ).json()["items"]
            for page in (1, 2)
        ]

        assert [[e["type"] for e in page] for page in pages] == [
            ["PaymentRecorded", "ExpenseRegistered", "MemberAdded"],
            ["GroupCreated"],
        ]


WRITES_TO_AN_ARCHIVED_GROUP = (
    ("post", "/expenses", expense(1000, ALICE, equally(ALICE, BOB))),
    ("patch", "/expenses/{expense}", {"amount": euros(2000)}),
    ("delete", "/expenses/{expense}", None),
    ("post", "/payments", payment(B, A, 500)),
    ("post", "/members", {"user_id": C}),
    ("delete", f"/members/{B}", None),
    ("patch", "", {"status": "ARCHIVED"}),
)


class TestRf16ArchiveGroup:
    @pytest.mark.parametrize(
        ("method", "path", "body"),
        WRITES_TO_AN_ARCHIVED_GROUP,
        ids=[f"{m} {p}" for m, p, _ in WRITES_TO_AN_ARCHIVED_GROUP],
    )
    def test_rf16_archived_group_refuses_every_write(self, client, method, path, body):
        group = new_group(client, BOB)
        dinner = register(client, group, expense(1000, ALICE, equally(ALICE, BOB)))
        client.patch(group, json={"status": "ARCHIVED"}, headers=as_user(ALICE))
        url = group + path.format(expense=dinner["id"])

        response = client.request(method, url, json=body, headers=as_user(ALICE))

        assert response.status_code == 409
        assert response.json()["code"] == "GROUP_ARCHIVED"

    def test_rf16_archived_group_can_still_be_read(self, client):
        group = new_group(client, BOB)
        register(client, group, expense(1000, ALICE, equally(ALICE, BOB)))
        client.patch(group, json={"status": "ARCHIVED"}, headers=as_user(ALICE))

        assert client.get(group, headers=as_user(BOB)).json()["status"] == "ARCHIVED"
        assert balances(client, group) == {A: 500, B: -500}
