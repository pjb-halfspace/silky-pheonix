"""Tests for the HTTP API. Run with: uv run python -m unittest -v

The numbers are arbitrary test values, not treatment settings.
"""

import unittest

from fastapi.testclient import TestClient

import history
from api import app, get_db


def fresh_client():
    """A client backed by its own in-memory database."""
    conn = history.connect(":memory:")
    app.dependency_overrides[get_db] = lambda: conn
    return TestClient(app)


def body(**overrides):
    values = dict(
        current_meal_carbs_g=60,
        previous_dose_units=4,
        elapsed_minutes_since_previous_dose=90,
        previous_meal_carbs_g=45,
        carbs_per_unit=10,
        fraction_still_active=0.25,
    )
    values.update(overrides)
    return values


class CarbCoverageEndpointTests(unittest.TestCase):
    def setUp(self):
        self.client = fresh_client()

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_returns_the_two_values_separately(self):
        response = self.client.post("/api/carb-coverage", json=body())

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "carb_coverage_units": 6.0,
                "estimated_iob_units": 1.0,
                "previous_meal_carbs_g": 45.0,
            },
        )

    def test_validation_errors_come_back_as_422_with_the_message(self):
        response = self.client.post("/api/carb-coverage", json=body(carbs_per_unit=0))

        self.assertEqual(response.status_code, 422)
        self.assertIn("carbs_per_unit must be positive", response.json()["detail"])

    def test_out_of_range_fraction_is_rejected(self):
        response = self.client.post("/api/carb-coverage", json=body(fraction_still_active=1.5))

        self.assertEqual(response.status_code, 422)
        self.assertIn("from 0 to 1", response.json()["detail"])

    def test_missing_field_is_rejected(self):
        values = body()
        del values["carbs_per_unit"]
        response = self.client.post("/api/carb-coverage", json=values)

        self.assertEqual(response.status_code, 422)

    def test_successful_calculation_is_saved_to_history(self):
        self.client.post("/api/carb-coverage", json=body())
        self.client.post("/api/carb-coverage", json=body(current_meal_carbs_g=30))

        rows = self.client.get("/api/history").json()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["current_meal_carbs_g"], 30.0)  # newest first
        self.assertEqual(rows[0]["carb_coverage_units"], 3.0)
        self.assertEqual(rows[1]["fraction_still_active"], 0.25)
        self.assertIn("created_at", rows[0])

    def test_rejected_input_is_not_saved(self):
        self.client.post("/api/carb-coverage", json=body(carbs_per_unit=0))

        self.assertEqual(self.client.get("/api/history").json(), [])


if __name__ == "__main__":
    unittest.main()
