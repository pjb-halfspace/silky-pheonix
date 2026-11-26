"""Tests for the history store. Run with: uv run python -m unittest -v test_history

They always run on SQLite (in memory). Set TEST_DATABASE_URL to a Postgres URL
(Neon's *unpooled* one) to also run them on Postgres. Each Postgres run uses its
own temporary schema, which is dropped afterwards, so no real rows are touched.

Arbitrary test values, not treatment settings.
"""

import os
import unittest
import uuid
from datetime import datetime, timedelta, timezone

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


class HistoryContract:
    """Behaviour both databases must share. Subclasses provide self.db."""

    def test_saves_inputs_results_and_utc_timestamp(self):
        now = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
        row = history.save_estimate(self.db, INPUTS, RESULTS, now=now)

        self.assertEqual(row["created_at"], "2026-01-02T03:04:05+00:00")
        for name, value in {**INPUTS, **RESULTS}.items():
            self.assertEqual(row[name], value)

    def test_non_utc_time_is_stored_as_utc(self):
        cet = timezone(timedelta(hours=1))
        row = history.save_estimate(self.db, INPUTS, RESULTS, now=datetime(2026, 1, 2, 4, 4, 5, tzinfo=cet))

        self.assertEqual(row["created_at"], "2026-01-02T03:04:05+00:00")

    def test_keeps_full_float_precision(self):
        inputs = {**INPUTS, "fraction_still_active": 0.123456789012}
        row = history.save_estimate(self.db, inputs, RESULTS)

        self.assertEqual(row["fraction_still_active"], 0.123456789012)

    def test_lists_most_recent_first_with_limit(self):
        for hour in (1, 3, 2):
            history.save_estimate(
                self.db,
                {**INPUTS, "current_meal_carbs_g": float(hour)},
                RESULTS,
                now=datetime(2026, 1, 1, hour, tzinfo=timezone.utc),
            )

        rows = history.list_estimates(self.db, limit=2)
        self.assertEqual([r["current_meal_carbs_g"] for r in rows], [3.0, 2.0])

    def test_empty_history(self):
        self.assertEqual(history.list_estimates(self.db), [])


class SqliteHistoryTests(HistoryContract, unittest.TestCase):
    def setUp(self):
        self.db = history.connect(":memory:")

    def tearDown(self):
        self.db.close()


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "TEST_DATABASE_URL not set")
class PostgresHistoryTests(HistoryContract, unittest.TestCase):
    def setUp(self):
        url = os.environ["TEST_DATABASE_URL"]
        self.schema = f"test_{uuid.uuid4().hex[:12]}"
        admin = history.connect(url)
        admin.execute(f"CREATE SCHEMA {self.schema}")
        admin.commit()
        admin.close()
        self.db = history.connect(url, options=f"-c search_path={self.schema}")

    def tearDown(self):
        self.db.close()
        admin = history.connect(os.environ["TEST_DATABASE_URL"])
        admin.execute(f"DROP SCHEMA {self.schema} CASCADE")
        admin.commit()
        admin.close()


if __name__ == "__main__":
    unittest.main()
