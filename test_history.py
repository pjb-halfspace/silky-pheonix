"""Tests for the SQLite history. Run with: python3 -m unittest -v test_history

Arbitrary test values, not treatment settings.
"""

import unittest
from datetime import datetime, timezone

import history

INPUTS = dict(
    current_meal_carbs_g=60.0,
    previous_dose_units=4.0,
    elapsed_minutes_since_previous_dose=90.0,
    previous_meal_carbs_g=45.0,
    carbs_per_unit=10.0,
    fraction_still_active=0.25,
)
RESULTS = dict(carb_coverage_units=6.0, estimated_iob_units=1.0)


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.conn = history.connect(":memory:")

    def tearDown(self):
        self.conn.close()

    def test_saves_inputs_results_and_utc_timestamp(self):
        now = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
        row = history.save_estimate(self.conn, INPUTS, RESULTS, now=now)

        self.assertEqual(row["created_at"], "2026-01-02T03:04:05+00:00")
        for name, value in {**INPUTS, **RESULTS}.items():
            self.assertEqual(row[name], value)

    def test_lists_most_recent_first_with_limit(self):
        for hour in (1, 3, 2):
            history.save_estimate(
                self.conn,
                {**INPUTS, "current_meal_carbs_g": float(hour)},
                RESULTS,
                now=datetime(2026, 1, 1, hour, tzinfo=timezone.utc),
            )

        rows = history.list_estimates(self.conn, limit=2)
        self.assertEqual([r["current_meal_carbs_g"] for r in rows], [3.0, 2.0])

    def test_empty_history(self):
        self.assertEqual(history.list_estimates(self.conn), [])


if __name__ == "__main__":
    unittest.main()
