"""HTTP API for the web UI. Run with: uv run uvicorn api:app --reload

It passes the form values to insulin_math, which does all the validation, and
returns its two results separately. It never combines them into a dose.
Successful calculations are saved to the history (see history.py).

Access: when APP_PASSWORD is set, the data endpoints need a session cookie,
which POST /api/login sets. Locally, without APP_PASSWORD, there is no
password. On Vercel, a missing APP_PASSWORD blocks the data endpoints instead
of leaving them open.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from collections.abc import Iterator

from fastapi import Cookie, Depends, FastAPI, HTTPException, Query, Response
from pydantic import BaseModel

import history
from insulin_math import calculate_carb_coverage_and_iob

app = FastAPI(title="Silky Phoenix API")

SESSION_COOKIE = "silky_session"
SESSION_MAX_AGE = 30 * 24 * 3600  # 30 days


# --- Access ---------------------------------------------------------------


def _password() -> str | None:
    return os.environ.get("APP_PASSWORD") or None


def _on_vercel() -> bool:
    return bool(os.environ.get("VERCEL"))


def _session_token(password: str) -> str:
    # Derived from the password, so changing APP_PASSWORD signs everyone out.
    return hmac.new(password.encode(), b"silky-session-v1", hashlib.sha256).hexdigest()


def _is_authenticated(cookie: str | None) -> bool:
    password = _password()
    if password is None:
        return not _on_vercel()
    return cookie is not None and hmac.compare_digest(cookie, _session_token(password))


def require_session(silky_session: str | None = Cookie(default=None)) -> None:
    if _password() is None and _on_vercel():
        raise HTTPException(status_code=503, detail="APP_PASSWORD is not configured.")
    if not _is_authenticated(silky_session):
        raise HTTPException(status_code=401, detail="Sign in first.")


class SessionStatus(BaseModel):
    authenticated: bool
    password_required: bool


def _status(authenticated: bool) -> SessionStatus:
    return SessionStatus(
        authenticated=authenticated,
        password_required=_password() is not None or _on_vercel(),
    )


class LoginRequest(BaseModel):
    password: str


@app.get("/api/session", response_model=SessionStatus)
def session(silky_session: str | None = Cookie(default=None)) -> SessionStatus:
    return _status(_is_authenticated(silky_session))


@app.post("/api/login", response_model=SessionStatus)
def login(body: LoginRequest, response: Response) -> SessionStatus:
    password = _password()
    if password is None:
        if _on_vercel():
            raise HTTPException(status_code=503, detail="APP_PASSWORD is not configured.")
        return _status(True)
    if not hmac.compare_digest(body.password.encode(), password.encode()):
        raise HTTPException(status_code=401, detail="Wrong password.")
    response.set_cookie(
        SESSION_COOKIE,
        _session_token(password),
        max_age=SESSION_MAX_AGE,
        httponly=True,
        secure=_on_vercel(),
        samesite="lax",
        path="/api",
    )
    return _status(True)


@app.post("/api/logout", response_model=SessionStatus)
def logout(response: Response) -> SessionStatus:
    response.delete_cookie(SESSION_COOKIE, path="/api")
    return _status(False)


# --- Data -----------------------------------------------------------------


def get_db() -> Iterator[history.Database]:
    db = history.connect()
    try:
        yield db
    finally:
        db.close()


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


@app.post(
    "/api/carb-coverage",
    response_model=CarbCoverageResponse,
    dependencies=[Depends(require_session)],
)
def carb_coverage(
    request: CarbCoverageRequest, db: history.Database = Depends(get_db)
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


@app.get(
    "/api/history",
    response_model=list[HistoryEntry],
    dependencies=[Depends(require_session)],
)
def get_history(
    limit: int = Query(50, ge=1, le=500), db: history.Database = Depends(get_db)
) -> list[dict]:
    return history.list_estimates(db, limit)
