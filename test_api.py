"""Tests for the HTTP API. Run with: uv run python -m unittest -v

The numbers are arbitrary test values, not treatment settings.
"""

import os
import unittest
from unittest import mock

from fastapi.testclient import TestClient

import history
from api import app, get_db


def fresh_client():
    """A client backed by its own in-memory database."""
    db = history.connect(":memory:")
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


def env(**values):
    """Run with exactly these access settings (APP_PASSWORD, VERCEL), ignoring the real environment."""
    cleaned = {k: v for k, v in os.environ.items() if k not in ("APP_PASSWORD", "VERCEL")}
    return mock.patch.dict(os.environ, {**cleaned, **values}, clear=True)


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
    """Local development: no APP_PASSWORD, so no sign-in."""

    def setUp(self):
        patcher = env()
        patcher.start()
        self.addCleanup(patcher.stop)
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


class AccessTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(app.dependency_overrides.clear)

    def start(self, **values):
        patcher = env(**values)
        patcher.start()
        self.addCleanup(patcher.stop)
        return fresh_client()

    def test_data_endpoints_need_sign_in_when_a_password_is_set(self):
        client = self.start(APP_PASSWORD="correct horse")

        self.assertEqual(client.get("/api/history").status_code, 401)
        self.assertEqual(client.post("/api/carb-coverage", json=body()).status_code, 401)
        self.assertEqual(
            client.get("/api/session").json(), {"authenticated": False, "password_required": True}
        )

    def test_wrong_password_is_rejected(self):
        client = self.start(APP_PASSWORD="correct horse")

        response = client.post("/api/login", json={"password": "wrong"})

        self.assertEqual(response.status_code, 401)
        self.assertNotIn("silky_session", response.cookies)

    def test_sign_in_then_use_then_sign_out(self):
        client = self.start(APP_PASSWORD="correct horse")

        self.assertEqual(client.post("/api/login", json={"password": "correct horse"}).status_code, 200)
        self.assertEqual(
            client.get("/api/session").json(), {"authenticated": True, "password_required": True}
        )
        self.assertEqual(client.post("/api/carb-coverage", json=body()).status_code, 200)
        self.assertEqual(len(client.get("/api/history").json()), 1)

        client.post("/api/logout")
        self.assertEqual(client.get("/api/history").status_code, 401)

    def test_changing_the_password_signs_everyone_out(self):
        client = self.start(APP_PASSWORD="old password")
        client.post("/api/login", json={"password": "old password"})

        with env(APP_PASSWORD="new password"):
            self.assertEqual(client.get("/api/history").status_code, 401)

    def test_forged_cookie_is_rejected(self):
        client = self.start(APP_PASSWORD="correct horse")
        client.cookies.set("silky_session", "0" * 64, path="/api")

        self.assertEqual(client.get("/api/history").status_code, 401)

    def test_on_vercel_a_missing_password_blocks_data_instead_of_opening_it(self):
        client = self.start(VERCEL="1")

        self.assertEqual(client.get("/api/history").status_code, 503)
        self.assertEqual(client.post("/api/login", json={"password": ""}).status_code, 503)
        self.assertEqual(
            client.get("/api/session").json(), {"authenticated": False, "password_required": True}
        )

    def test_locally_without_a_password_no_sign_in_is_needed(self):
        client = self.start()

        self.assertEqual(
            client.get("/api/session").json(), {"authenticated": True, "password_required": False}
        )
        self.assertEqual(client.get("/api/history").status_code, 200)


if __name__ == "__main__":
    unittest.main()
