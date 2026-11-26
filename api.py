"""HTTP API for the web UI. Run with: uv run uvicorn api:app --reload

It passes the form values to insulin_math, which does all the validation, and
returns its two results separately. It never combines them into a dose.
Successful calculations are saved to the local history (see history.py).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel

import history
from insulin_math import calculate_carb_coverage_and_iob

app = FastAPI(title="Silky Phoenix API")


def get_db() -> Iterator[sqlite3.Connection]:
    conn = history.connect()
    try:
        yield conn
    finally:
        conn.close()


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


class HistoryEntry(CarbCoverageRequest):
    id: int
    created_at: str
    carb_coverage_units: float
    estimated_iob_units: float


@app.post("/api/carb-coverage", response_model=CarbCoverageResponse)
def carb_coverage(
    request: CarbCoverageRequest, db: sqlite3.Connection = Depends(get_db)
) -> CarbCoverageResponse:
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

    response = CarbCoverageResponse(
        carb_coverage_units=result.carb_coverage_units,
        estimated_iob_units=result.estimated_iob_units,
        previous_meal_carbs_g=result.previous_meal_carbs_g,
    )
    history.save_estimate(db, request.model_dump(), response.model_dump())
    return response


@app.get("/api/history", response_model=list[HistoryEntry])
def get_history(
    limit: int = Query(50, ge=1, le=500), db: sqlite3.Connection = Depends(get_db)
) -> list[dict]:
    return history.list_estimates(db, limit)
