import unittest
from zoneinfo import ZoneInfoNotFoundError

from branespace.plugin_api.contracts.profile.schedule_v1 import ScheduleNextRequest, next_result

from scheduler_runtime.calendar import next_occurrence


def rule(**changes):
    return (
        dict(
            frequency="daily",
            timezone="Europe/Warsaw",
            hour=2,
            minute=30,
            weekday=0,
            monthday=1,
            once_at="",
            **{},
        )
        | changes
    )


class CalendarTests(unittest.TestCase):
    def calculate(self, after, **changes):
        request = ScheduleNextRequest(rule(**changes), after)
        return next_result(next_occurrence(request), request)

    def test_spring_gap_is_skipped(self):
        self.assertEqual(self.calculate("2026-03-28T02:00:00Z"), "2026-03-30T00:30:00Z")

    def test_autumn_ambiguity_occurs_once(self):
        self.assertEqual(self.calculate("2026-10-24T10:00:00Z"), "2026-10-25T00:30:00Z")
        self.assertEqual(self.calculate("2026-10-25T00:30:00Z"), "2026-10-26T01:30:00Z")

    def test_hourly_skips_second_fold(self):
        self.assertEqual(
            self.calculate("2026-10-25T00:31:00Z", frequency="hourly"), "2026-10-25T02:30:00Z"
        )

    def test_monthly_skips_impossible_dates(self):
        self.assertEqual(
            self.calculate("2026-01-31T02:00:00Z", frequency="monthly", monthday=31),
            "2026-03-31T00:30:00Z",
        )

    def test_weekly_uses_local_weekday(self):
        self.assertEqual(
            self.calculate("2026-10-04T10:00:00Z", frequency="weekly", weekday=0),
            "2026-10-05T00:30:00Z",
        )

    def test_once_exhausts_without_replay(self):
        self.assertIsNone(
            self.calculate("2026-10-04T10:00:00Z", frequency="once", once_at="2026-10-04T09:00:00Z")
        )

    def test_timezone_is_required(self):
        with self.assertRaises(ZoneInfoNotFoundError):
            self.calculate("2026-10-04T10:00:00Z", timezone="Invalid/Zone")

    def test_provider_cannot_return_past_or_extra_fields(self):
        request = ScheduleNextRequest(rule(), "2026-10-04T10:00:00Z")
        with self.assertRaises(ValueError):
            next_result({"schema_version": 1, "next_at": request.after}, request)
        with self.assertRaises(ValueError):
            next_result({"schema_version": 1, "next_at": "", "execute": True}, request)


if __name__ == "__main__":
    unittest.main()
