"""Only the active members of a group reach its data, reading or writing (RF-03)."""

from collections.abc import Callable
from datetime import date
from uuid import UUID

import pytest
from support import (
    ALICE,
    BOB,
    DAVE,
    DAY,
    GROUP_ID,
    NOW,
    FixedClock,
    SequentialIds,
    eur,
    load,
    stored_group,
)

from splitpy_app.adapters.persistence.in_memory import InMemoryUnitOfWork
from splitpy_app.application.membership import NotAGroupMember
from splitpy_app.application.use_cases.expenses import (
    GetExpense,
    ListExpenses,
    ListPayments,
    RecordPayment,
    RegisterExpense,
    RemoveExpense,
    UpdateExpense,
)
from splitpy_app.application.use_cases.groups import (
    AddMember,
    ArchiveGroup,
    GetGroup,
    RemoveMember,
)
from splitpy_app.application.use_cases.insights import (
    ComputeBalances,
    ComputeSettlement,
    GenerateReport,
    ListActivity,
)
from splitpy_core.domain.category import Category
from splitpy_core.domain.date_range import DateRange
from splitpy_core.domain.errors import GroupNotFound
from splitpy_core.domain.ids import ExpenseId
from splitpy_core.domain.member import Role
from splitpy_core.domain.split import EqualSplit

EXPENSE_ID = ExpenseId(UUID(int=100))
JANUARY = DateRange(date(2026, 1, 1), date(2026, 1, 31))

UseCase = Callable[[InMemoryUnitOfWork], object]

# Every use case on a group, called by Dave, who is not in it.
BY_AN_OUTSIDER: dict[str, UseCase] = {
    "get group": lambda uow: GetGroup(uow).execute(group_id=GROUP_ID, by=DAVE),
    "add member": lambda uow: AddMember(uow, FixedClock()).execute(
        group_id=GROUP_ID, user_id=DAVE, role=Role.MEMBER, by=DAVE
    ),
    "remove member": lambda uow: RemoveMember(uow, FixedClock()).execute(
        group_id=GROUP_ID, user_id=BOB, by=DAVE
    ),
    "archive": lambda uow: ArchiveGroup(uow, FixedClock()).execute(group_id=GROUP_ID, by=DAVE),
    "register expense": lambda uow: RegisterExpense(uow, FixedClock(), SequentialIds()).execute(
        group_id=GROUP_ID,
        description="Dinner",
        amount=eur("30.00"),
        paid_by=ALICE,
        split=EqualSplit(frozenset({ALICE, BOB})),
        category=Category.FOOD,
        occurred_on=DAY,
        by=DAVE,
    ),
    "update expense": lambda uow: UpdateExpense(uow, FixedClock()).execute(
        group_id=GROUP_ID, expense_id=EXPENSE_ID, by=DAVE, description="Lunch"
    ),
    "remove expense": lambda uow: RemoveExpense(uow, FixedClock()).execute(
        group_id=GROUP_ID, expense_id=EXPENSE_ID, by=DAVE
    ),
    "get expense": lambda uow: GetExpense(uow).execute(
        group_id=GROUP_ID, expense_id=EXPENSE_ID, by=DAVE
    ),
    "list expenses": lambda uow: ListExpenses(uow).execute(group_id=GROUP_ID, by=DAVE),
    "record payment": lambda uow: RecordPayment(uow, FixedClock(), SequentialIds()).execute(
        group_id=GROUP_ID,
        debtor=BOB,
        creditor=ALICE,
        amount=eur("10.00"),
        occurred_on=DAY,
        by=DAVE,
    ),
    "list payments": lambda uow: ListPayments(uow).execute(group_id=GROUP_ID, by=DAVE),
    "balances": lambda uow: ComputeBalances(uow).execute(group_id=GROUP_ID, by=DAVE),
    "settlement": lambda uow: ComputeSettlement(uow).execute(group_id=GROUP_ID, by=DAVE),
    "report": lambda uow: GenerateReport(uow).execute(group_id=GROUP_ID, period=JANUARY, by=DAVE),
    "activity": lambda uow: ListActivity(uow).execute(group_id=GROUP_ID, by=DAVE),
}


@pytest.mark.parametrize("call", BY_AN_OUTSIDER.values(), ids=BY_AN_OUTSIDER.keys())
def test_rf03_outsider_is_refused_by_every_use_case_of_the_group(call):
    uow = InMemoryUnitOfWork()
    stored_group(uow, BOB)

    with pytest.raises(NotAGroupMember):
        call(uow)
    assert load(uow).version == 1


def test_rf03_former_member_is_an_outsider():
    uow = InMemoryUnitOfWork()
    stored_group(uow, BOB)
    group = load(uow)
    group.remove_member(BOB, by=ALICE, at=NOW)
    with uow:
        uow.groups.save(group)
        uow.commit()

    with pytest.raises(NotAGroupMember):
        ComputeBalances(uow).execute(group_id=GROUP_ID, by=BOB)


def test_rf03_unknown_group_is_not_found_before_membership_is_checked():
    with pytest.raises(GroupNotFound):
        ComputeBalances(InMemoryUnitOfWork()).execute(group_id=GROUP_ID, by=DAVE)
