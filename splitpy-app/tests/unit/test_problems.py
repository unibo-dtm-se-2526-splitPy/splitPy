import pytest

from splitpy_app.adapters.rest.problems import (
    PROBLEM_CONTENT_TYPE,
    Unauthenticated,
    problem_for,
    validation_problem,
)
from splitpy_core.domain import errors
from splitpy_core.domain.errors import (
    AlreadyAMember,
    DomainError,
    EmailAlreadyRegistered,
    ExpenseNotFound,
    GroupArchived,
    GroupNotFound,
    InvalidCredentials,
    MemberHasNonZeroBalance,
    NotAMember,
    NotAnAdministrator,
    PaymentNotFound,
    PercentagesDoNotSumTo100,
    SplitDoesNotMatchAmount,
)
from splitpy_core.ports.group_repository import ConcurrencyConflict

INSTANCE = "/api/v1/groups/3f1b/expenses"


def all_domain_errors():
    return [
        obj
        for obj in vars(errors).values()
        if isinstance(obj, type) and issubclass(obj, DomainError)
    ]


class TestStatus:
    def test_rf05_non_administrator_is_forbidden(self):
        assert problem_for(NotAnAdministrator("no"), INSTANCE).status == 403

    @pytest.mark.parametrize("error", [GroupNotFound, ExpenseNotFound, PaymentNotFound])
    def test_missing_entity_is_not_found(self, error):
        assert problem_for(error("missing"), INSTANCE).status == 404

    @pytest.mark.parametrize("error", [GroupArchived, AlreadyAMember])
    def test_state_conflict_is_409(self, error):
        assert problem_for(error("conflict"), INSTANCE).status == 409

    def test_rf01_email_already_registered_is_a_conflict(self):
        problem = problem_for(EmailAlreadyRegistered("alice@example.com"), INSTANCE)
        assert (problem.status, problem.code) == (409, "EMAIL_ALREADY_REGISTERED")

    def test_rf02_wrong_credentials_are_unauthenticated(self):
        problem = problem_for(InvalidCredentials("wrong email or password"), INSTANCE)
        assert (problem.status, problem.code) == (401, "INVALID_CREDENTIALS")

    def test_i03_non_member_payer_or_participant_is_unprocessable(self):
        # The 403 for a caller outside the group comes from the membership guard, not from here.
        assert problem_for(NotAMember("not a member"), INSTANCE).status == 422

    @pytest.mark.parametrize(
        "error", [SplitDoesNotMatchAmount, PercentagesDoNotSumTo100, MemberHasNonZeroBalance]
    )
    def test_invariant_violation_is_unprocessable(self, error):
        assert problem_for(error("invalid"), INSTANCE).status == 422

    @pytest.mark.parametrize("error", all_domain_errors())
    def test_every_domain_error_maps_to_a_client_error(self, error):
        assert 400 <= problem_for(error("x"), INSTANCE).status < 500

    def test_concurrent_change_is_a_conflict_the_client_retries(self):
        problem = problem_for(ConcurrencyConflict("group changed since version 3"), INSTANCE)
        assert (problem.status, problem.code) == (409, "CONCURRENCY_CONFLICT")

    def test_missing_user_is_unauthenticated(self):
        problem = problem_for(Unauthenticated("missing X-User-Id header"), INSTANCE)
        assert (problem.status, problem.code) == (401, "UNAUTHENTICATED")


class TestProblemBody:
    def test_domain_error_becomes_a_problem_with_its_stable_code(self):
        problem = problem_for(SplitDoesNotMatchAmount("shares sum to 4490, not 4500"), INSTANCE)
        assert problem.to_dict() == {
            "type": "https://splitpy.example/errors/split-does-not-match-amount",
            "title": "Split does not match amount",
            "status": 422,
            "code": "SPLIT_DOES_NOT_MATCH_AMOUNT",
            "detail": "shares sum to 4490, not 4500",
            "instance": INSTANCE,
        }

    def test_title_keeps_numbers_readable(self):
        problem = problem_for(PercentagesDoNotSumTo100("9999"), INSTANCE)
        assert problem.title == "Percentages do not sum to 100"

    def test_unexpected_error_is_500_without_internal_details(self):
        problem = problem_for(KeyError("secret internal state"), INSTANCE)
        assert (problem.status, problem.code) == (500, "INTERNAL_ERROR")
        assert "secret" not in str(problem.to_dict())

    def test_content_type_is_problem_json(self):
        assert PROBLEM_CONTENT_TYPE == "application/problem+json"

    def test_invalid_request_is_a_validation_error_naming_the_field(self):
        errors = [
            {"loc": ("body", "amount", "cents"), "msg": "Input should be a valid integer"},
            {"loc": ("query", "to"), "msg": "Field required"},
        ]
        problem = validation_problem(errors, INSTANCE)
        assert (problem.status, problem.code) == (422, "VALIDATION_ERROR")
        assert problem.detail == (
            "amount.cents: Input should be a valid integer; to: Field required"
        )
