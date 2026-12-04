"""Read-only use cases: nothing is stored, plans and reports are computed on every request."""

from splitpy_app.application.membership import group_for_member
from splitpy_app.application.ports import RecordedEvent, UnitOfWork
from splitpy_core.domain.balances import Balances
from splitpy_core.domain.date_range import DateRange
from splitpy_core.domain.ids import GroupId, UserId
from splitpy_core.domain.report import ReportService, SpendingReport
from splitpy_core.domain.settlement import SettlementPlan, SettlementService


class ComputeBalances:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def execute(self, *, group_id: GroupId, by: UserId) -> Balances:
        with self._uow:
            group = group_for_member(self._uow, group_id, by)
        return group.balances()


class ComputeSettlement:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def execute(self, *, group_id: GroupId, by: UserId) -> SettlementPlan:
        with self._uow:
            group = group_for_member(self._uow, group_id, by)
        return SettlementService.plan(group.balances())


class GenerateReport:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def execute(self, *, group_id: GroupId, period: DateRange, by: UserId) -> SpendingReport:
        with self._uow:
            group = group_for_member(self._uow, group_id, by)
        return ReportService.spending(group, period)


class ListActivity:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def execute(self, *, group_id: GroupId, by: UserId) -> list[RecordedEvent]:
        """Newest first (RF-15). The group is loaded first, so an unknown one is not an empty feed."""
        with self._uow:
            group_for_member(self._uow, group_id, by)
            return self._uow.events.list_for_group(group_id)
