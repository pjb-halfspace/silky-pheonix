"""HTTP API for the web UI. Run with: uv run uvicorn api:app --reload

It only passes the form values to insulin_math, which does all the validation,
and returns its two results separately. It never combines them into a dose.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from insulin_math import calculate_carb_coverage_and_iob

app = FastAPI(title="Silky Phoenix API")


class CarbCoverageRequest(BaseModel):
    current_meal_carbs_g: float
    previous_dose_units: float
    elapsed_minutes_since_previous_dose: float
    previous_meal_carbs_g: float
    carbs_per_unit: float
    # Read from the user's bolus calculator, as in the terminal version.
    fraction_still_active: float


class CarbCoverageResponse(BaseModel):
    carb_coverage_units: float
    estimated_iob_units: float
    previous_meal_carbs_g: float


@app.post("/api/carb-coverage", response_model=CarbCoverageResponse)
def carb_coverage(request: CarbCoverageRequest) -> CarbCoverageResponse:
    fraction = request.fraction_still_active
    try:
        result = calculate_carb_coverage_and_iob(
            current_meal_carbs_g=request.current_meal_carbs_g,
            previous_dose_units=request.previous_dose_units,
            elapsed_minutes_since_previous_dose=request.elapsed_minutes_since_previous_dose,
            previous_meal_carbs_g=request.previous_meal_carbs_g,
            carbs_per_unit=request.carbs_per_unit,
            remaining_fraction=lambda _minutes: fraction,
        )
    except (TypeError, ValueError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    return CarbCoverageResponse(
        carb_coverage_units=result.carb_coverage_units,
        estimated_iob_units=result.estimated_iob_units,
        previous_meal_carbs_g=result.previous_meal_carbs_g,
    )
