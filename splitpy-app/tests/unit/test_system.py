"""The real clock and ids of the running server: the tests elsewhere use fixed ones."""

from datetime import UTC, datetime, timedelta

from splitpy_app.adapters.system.clock import SystemClock
from splitpy_app.adapters.system.ids import RandomIds


class TestSystemClock:
    def test_now_is_the_current_instant_in_utc(self):
        now = SystemClock().now()
        assert now.tzinfo is UTC
        assert abs(datetime.now(UTC) - now) < timedelta(seconds=5)

    def test_today_is_the_date_of_now_in_utc(self):
        clock = SystemClock()
        assert clock.today() == clock.now().date()


class TestRandomIds:
    def test_ids_are_random_uuids(self):
        ids = RandomIds()
        first, second = ids.new_id(), ids.new_id()
        assert first.version == 4
        assert first != second
