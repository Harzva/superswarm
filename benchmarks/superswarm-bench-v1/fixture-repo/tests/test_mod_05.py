"""Unit tests for Module 05: 5-Field Vixie Cron Parser & Next-N Iterator."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone

from src.modules.mod_05_cron_expand import (
    matches,
    next_occurrences,
    parse_cron,
    run_task,
)


class TestMod05CronExpand(unittest.TestCase):
    def test_parse_steps_ranges_and_lists(self) -> None:
        sched = parse_cron("*/15 9-17/2 1,15 1-6 1-5")
        self.assertEqual(sched.minutes, frozenset({0, 15, 30, 45}))
        self.assertEqual(sched.hours, frozenset({9, 11, 13, 15, 17}))
        self.assertEqual(sched.days_of_month, frozenset({1, 15}))
        self.assertEqual(sched.months, frozenset({1, 2, 3, 4, 5, 6}))
        self.assertEqual(sched.days_of_week, frozenset({1, 2, 3, 4, 5}))
        self.assertFalse(sched.dom_wildcard)
        self.assertFalse(sched.dow_wildcard)

    def test_sunday_alias_seven_normalized_to_zero(self) -> None:
        sched = parse_cron("0 8 * * 7")
        self.assertEqual(sched.days_of_week, frozenset({0}))
        # 2026-01-04 is Sunday
        self.assertTrue(matches(sched, datetime(2026, 1, 4, 8, 0)))
        self.assertFalse(matches(sched, datetime(2026, 1, 5, 8, 0)))

    def test_invalid_cron_expressions_raise(self) -> None:
        for bad in (
            "* * * *",
            "* * * * * *",
            "60 * * * *",
            "0 24 * * *",
            "0 0 0 * *",
            "0 0 * 13 *",
            "0 0 * * 8",
            "*/0 * * * *",
            "10-5 * * * *",
            "1,,2 * * * *",
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    parse_cron(bad)

    def test_strictly_after_start_and_tz_preserved(self) -> None:
        start = datetime(2026, 3, 1, 12, 0, 0, tzinfo=timezone.utc)
        occ = next_occurrences("0,30 * * * *", start, 3)
        self.assertEqual(
            occ,
            [
                datetime(2026, 3, 1, 12, 30, tzinfo=timezone.utc),
                datetime(2026, 3, 1, 13, 0, tzinfo=timezone.utc),
                datetime(2026, 3, 1, 13, 30, tzinfo=timezone.utc),
            ],
        )
        # Non-zero seconds still advances to next whole minute
        start_mid = datetime(2026, 3, 1, 12, 29, 45, tzinfo=timezone.utc)
        self.assertEqual(
            next_occurrences("30 12 * * *", start_mid, 1),
            [datetime(2026, 3, 1, 12, 30, tzinfo=timezone.utc)],
        )

    def test_vixie_dom_or_dow_semantics(self) -> None:
        # Both DOM=15 and DOW=1 (Monday) restricted -> matches EITHER 15th OR any Monday!
        # In Jan 2026: Jan 12 is Mon, Jan 15 is Thu, Jan 19 is Mon.
        start = datetime(2026, 1, 11, 23, 59)
        occ = next_occurrences("0 9 15 * 1", start, 3)
        self.assertEqual(
            occ,
            [
                datetime(2026, 1, 12, 9, 0),
                datetime(2026, 1, 15, 9, 0),
                datetime(2026, 1, 19, 9, 0),
            ],
        )

    def test_leap_day_feb_29_skips_years_fast(self) -> None:
        start = datetime(2025, 1, 1, 0, 0)
        occ = next_occurrences("0 0 29 2 *", start, 2)
        self.assertEqual(
            occ,
            [
                datetime(2028, 2, 29, 0, 0),
                datetime(2032, 2, 29, 0, 0),
            ],
        )

    def test_impossible_date_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            next_occurrences("0 0 31 2 *", datetime(2026, 1, 1, 0, 0), 1)

    def test_zero_and_negative_count(self) -> None:
        self.assertEqual(next_occurrences("* * * * *", datetime(2026, 1, 1), 0), [])
        with self.assertRaises(ValueError):
            next_occurrences("* * * * *", datetime(2026, 1, 1), -1)

    def test_run_task_pipeline_contract(self) -> None:
        out = run_task(
            {
                "expr": "15 2 * * *",
                "start_iso": "2026-05-01T00:00:00+00:00",
                "count": 2,
            }
        )
        self.assertEqual(
            out["occurrences"],
            [
                "2026-05-01T02:15:00+00:00",
                "2026-05-02T02:15:00+00:00",
            ],
        )


if __name__ == "__main__":
    unittest.main()
