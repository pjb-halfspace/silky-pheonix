"""Carb coverage and insulin-on-board (IOB) arithmetic.

Decision-support prototype, not a medical device. This module only does
arithmetic on settings the caller supplies. It has no default insulin-to-carb
ratio and no default insulin action model, and it does not combine its two
results into a dose.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real
from typing import Callable


@dataclass(frozen=True)
class CarbCoverageAndIob:
    """Two separate calculated values, plus context. This is not a recommended dose.

    carb_coverage_units and estimated_iob_units are kept apart on purpose.
    previous_meal_carbs_g is context only: it does not show how much of the
    previous dose was for food and how much was a glucose correction.
    """

    carb_coverage_units: float
    estimated_iob_units: float
    previous_meal_carbs_g: float


def _require_finite_nonnegative(name: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value}")
    if value < 0:
        raise ValueError(f"{name} must be nonnegative, got {value}")
    return value


def calculate_carb_coverage_and_iob(
    *,
    current_meal_carbs_g: float,
    previous_dose_units: float,
    elapsed_minutes_since_previous_dose: float,
    previous_meal_carbs_g: float,
    carbs_per_unit: float,
    remaining_fraction: Callable[[float], float],
) -> CarbCoverageAndIob:
    """Calculate carb coverage for a new meal and IOB from one previous rapid-acting dose.

    Args:
        current_meal_carbs_g: Carbohydrate in the new meal, in grams.
        previous_dose_units: Size of the one previous rapid-acting dose, in units.
        elapsed_minutes_since_previous_dose: Minutes since that dose was given.
        previous_meal_carbs_g: Carbs eaten with the previous dose. Returned as
            context only and not used in any calculation.
        carbs_per_unit: The prescribed insulin-to-carb ratio for the current
            meal, in grams per unit. Required, with no default.
        remaining_fraction: The configured bolus calculator's insulin action
            model. It takes elapsed minutes and returns the fraction of the dose
            still active, from 0 to 1. Required, with no default.

    Returns:
        carb_coverage_units = current_meal_carbs_g / carbs_per_unit
        estimated_iob_units = previous_dose_units * remaining_fraction(elapsed)
        previous_meal_carbs_g, unchanged

        IOB is not subtracted from carb coverage, and neither value is a
        recommended dose.

    Raises:
        TypeError: An input is not a real number, or remaining_fraction is not
            callable or does not return a real number.
        ValueError: An input is not finite or is negative, carbs_per_unit is
            zero, or remaining_fraction returns a value outside 0 to 1.
    """
    current_meal_carbs_g = _require_finite_nonnegative(
        "current_meal_carbs_g", current_meal_carbs_g
    )
    previous_dose_units = _require_finite_nonnegative(
        "previous_dose_units", previous_dose_units
    )
    elapsed_minutes_since_previous_dose = _require_finite_nonnegative(
        "elapsed_minutes_since_previous_dose", elapsed_minutes_since_previous_dose
    )
    previous_meal_carbs_g = _require_finite_nonnegative(
        "previous_meal_carbs_g", previous_meal_carbs_g
    )
    carbs_per_unit = _require_finite_nonnegative("carbs_per_unit", carbs_per_unit)
    if carbs_per_unit == 0:
        raise ValueError("carbs_per_unit must be positive, got 0")

    if not callable(remaining_fraction):
        raise TypeError("remaining_fraction must be callable")
    fraction = remaining_fraction(elapsed_minutes_since_previous_dose)
    if isinstance(fraction, bool) or not isinstance(fraction, Real):
        raise TypeError(
            f"remaining_fraction must return a real number, got {type(fraction).__name__}"
        )
    fraction = float(fraction)
    if not math.isfinite(fraction) or not 0.0 <= fraction <= 1.0:
        raise ValueError(
            f"remaining_fraction must return a finite value from 0 to 1, got {fraction}"
        )

    return CarbCoverageAndIob(
        carb_coverage_units=current_meal_carbs_g / carbs_per_unit,
        estimated_iob_units=previous_dose_units * fraction,
        previous_meal_carbs_g=previous_meal_carbs_g,
    )


def _prompt_number(label: str) -> float:
    while True:
        text = input(f"{label}: ").strip()
        try:
            return float(text)
        except ValueError:
            print(f"  '{text}' is not a number, try again.")


def main() -> int:
    """Ask for each value in the terminal and print the two results separately."""
    print("Carb coverage and IOB calculator (prototype, not a medical device)")
    print("Enter your own prescribed settings. There are no defaults.\n")

    current_meal_carbs_g = _prompt_number("Current meal carbs (g)")
    previous_dose_units = _prompt_number("Previous rapid-acting dose (units)")
    elapsed_minutes = _prompt_number("Minutes since previous dose")
    previous_meal_carbs_g = _prompt_number("Previous meal carbs (g)")
    carbs_per_unit = _prompt_number("Insulin-to-carb ratio for this meal (g per unit)")
    fraction = _prompt_number(
        f"Fraction of the dose still active after {elapsed_minutes:g} min, "
        "from your bolus calculator's model (0 to 1)"
    )

    try:
        result = calculate_carb_coverage_and_iob(
            current_meal_carbs_g=current_meal_carbs_g,
            previous_dose_units=previous_dose_units,
            elapsed_minutes_since_previous_dose=elapsed_minutes,
            previous_meal_carbs_g=previous_meal_carbs_g,
            carbs_per_unit=carbs_per_unit,
            remaining_fraction=lambda _minutes: fraction,
        )
    except (TypeError, ValueError) as error:
        print(f"\nError: {error}")
        return 1

    print()
    print(f"Carb coverage:          {result.carb_coverage_units:.2f} units")
    print(f"Estimated IOB:          {result.estimated_iob_units:.2f} units")
    print(f"Previous meal carbs:    {result.previous_meal_carbs_g:g} g (context only)")
    print()
    print("These are two separate values, not a recommended dose. IOB has not been")
    print("subtracted from carb coverage. Check with your care team before acting.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
