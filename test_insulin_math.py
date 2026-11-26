"""Tests for insulin_math. Run with: python3 -m unittest -v

Every number here is an arbitrary test value, chosen so the arithmetic is easy
to check by hand. None of them is a treatment setting, and the stubbed
remaining_fraction is not an insulin action model.
"""

import math
import unittest

from insulin_math import calculate_carb_coverage_and_iob


def stub_fraction(value):
    """A remaining_fraction stub that returns a fixed value and records its calls."""

    def fraction(elapsed_minutes):
        fraction.calls.append(elapsed_minutes)
        return value

    fraction.calls = []
    return fraction


def valid_inputs(**overrides):
    inputs = dict(
        current_meal_carbs_g=60,
        previous_dose_units=4,
        elapsed_minutes_since_previous_dose=90,
        previous_meal_carbs_g=45,
        carbs_per_unit=10,
        remaining_fraction=stub_fraction(0.25),
    )
    inputs.update(overrides)
    return inputs


class CalculationTests(unittest.TestCase):
    def test_math_with_stubbed_remaining_fraction(self):
        fraction = stub_fraction(0.25)
        result = calculate_carb_coverage_and_iob(**valid_inputs(remaining_fraction=fraction))

        self.assertEqual(result.carb_coverage_units, 6.0)  # 60 g / 10 g per unit
        self.assertEqual(result.estimated_iob_units, 1.0)  # 4 units * 0.25
        self.assertEqual(result.previous_meal_carbs_g, 45.0)
        self.assertEqual(fraction.calls, [90.0])

    def test_iob_is_not_subtracted_from_carb_coverage(self):
        with_iob = calculate_carb_coverage_and_iob(**valid_inputs(remaining_fraction=stub_fraction(1)))
        without_iob = calculate_carb_coverage_and_iob(**valid_inputs(remaining_fraction=stub_fraction(0)))

        self.assertEqual(with_iob.estimated_iob_units, 4.0)
        self.assertEqual(without_iob.estimated_iob_units, 0.0)
        self.assertEqual(with_iob.carb_coverage_units, without_iob.carb_coverage_units)

    def test_previous_meal_carbs_do_not_change_either_value(self):
        low = calculate_carb_coverage_and_iob(**valid_inputs(previous_meal_carbs_g=0))
        high = calculate_carb_coverage_and_iob(**valid_inputs(previous_meal_carbs_g=200))

        self.assertEqual(low.carb_coverage_units, high.carb_coverage_units)
        self.assertEqual(low.estimated_iob_units, high.estimated_iob_units)

    def test_zero_carbs_and_zero_dose(self):
        result = calculate_carb_coverage_and_iob(
            **valid_inputs(current_meal_carbs_g=0, previous_dose_units=0)
        )
        self.assertEqual(result.carb_coverage_units, 0.0)
        self.assertEqual(result.estimated_iob_units, 0.0)

    def test_ratio_and_model_have_no_defaults(self):
        for name in ("carbs_per_unit", "remaining_fraction"):
            inputs = valid_inputs()
            del inputs[name]
            with self.subTest(missing=name), self.assertRaises(TypeError):
                calculate_carb_coverage_and_iob(**inputs)


class InputValidationTests(unittest.TestCase):
    NUMERIC = (
        "current_meal_carbs_g",
        "previous_dose_units",
        "elapsed_minutes_since_previous_dose",
        "previous_meal_carbs_g",
        "carbs_per_unit",
    )

    def test_rejects_negative_and_non_finite_numbers(self):
        for name in self.NUMERIC:
            for bad in (-1, math.nan, math.inf, -math.inf):
                with self.subTest(name=name, value=bad), self.assertRaises(ValueError):
                    calculate_carb_coverage_and_iob(**valid_inputs(**{name: bad}))

    def test_rejects_non_numbers(self):
        for name in self.NUMERIC:
            for bad in ("10", None, True):
                with self.subTest(name=name, value=bad), self.assertRaises(TypeError):
                    calculate_carb_coverage_and_iob(**valid_inputs(**{name: bad}))

    def test_rejects_zero_carbs_per_unit(self):
        with self.assertRaises(ValueError):
            calculate_carb_coverage_and_iob(**valid_inputs(carbs_per_unit=0))

    def test_rejects_non_callable_remaining_fraction(self):
        with self.assertRaises(TypeError):
            calculate_carb_coverage_and_iob(**valid_inputs(remaining_fraction=0.5))


class RemainingFractionValidationTests(unittest.TestCase):
    def test_accepts_bounds(self):
        for value in (0, 1):
            with self.subTest(value=value):
                calculate_carb_coverage_and_iob(**valid_inputs(remaining_fraction=stub_fraction(value)))

    def test_rejects_out_of_range_or_non_finite(self):
        for bad in (-0.01, 1.01, math.nan, math.inf):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                calculate_carb_coverage_and_iob(**valid_inputs(remaining_fraction=stub_fraction(bad)))

    def test_rejects_non_numeric_return(self):
        for bad in ("0.5", None, True):
            with self.subTest(value=bad), self.assertRaises(TypeError):
                calculate_carb_coverage_and_iob(**valid_inputs(remaining_fraction=stub_fraction(bad)))


if __name__ == "__main__":
    unittest.main()
