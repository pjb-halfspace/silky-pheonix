# Save Vasco

Codename: **Silky Phoenix**

An app that estimates an insulin dose from food *and* lifestyle factors (sleep, illness, exercise,
stress), and explains its reasoning in natural language.

> ⚠️ **Safety:** This is a decision-support prototype, not a medical device. Any dose it suggests
> must be checked by the user and their care team before it is acted on.

## Problem

Insulin needs depend on more than food. Sleep, exercise, stress and illness all shift them, and
most calculators ignore those factors.

## Inputs

**Per estimate (minimal):**
- Carbs (g)
- Sugar (g)
- Illness / flu (y/n)
- Sleep (hours)

**Profile (permanent):**
- Height, weight, age
- Diabetes type
- Last insulin dose: date/time and amount
- Comorbidities

## Output

A recommended insulin dose **range**, with a plain-language explanation of how the inputs led to it.

## MVP

1. The user enters the inputs (natural language is fine).
2. The model estimates a dose range and explains it.

## What's built so far

### Carb coverage and insulin on board (`insulin_math.py`)

`calculate_carb_coverage_and_iob()` works out two separate values:

- **Carb coverage** = current meal carbs (g) ÷ insulin-to-carb ratio (g per unit)
- **Estimated insulin on board (IOB)** = previous rapid-acting dose (units) × fraction still active

It also returns the previous meal's carbs, as context only.

Design decisions:

- The two values stay separate. IOB is **not** subtracted from carb coverage, and the result is
  not called a recommended dose. Previous meal carbs don't show how much of the last dose was for
  food and how much was a glucose correction, so they can't be used to net the two off.
- There are no built-in treatment settings. The insulin-to-carb ratio and the insulin action model
  (`remaining_fraction`, a function from elapsed minutes to the fraction still active, 0 to 1) must
  be supplied every time.
- Inputs are validated. Numbers must be finite and nonnegative, the ratio must be positive, and the
  action model must return a finite value from 0 to 1. Anything else raises an error.

**Run it in the terminal:**

```bash
python3 insulin_math.py
```

It asks for each value in turn. The terminal version has no insulin action model, so you enter
the fraction still active as read from your bolus calculator's model.

**Run the tests** (the math tests need only the standard library):

```bash
python3 -m unittest -v test_insulin_math
```

The tests in `test_insulin_math.py` use a stubbed action model and arbitrary numbers, not anyone's
treatment settings.

### Web app (`api.py` + `web/`)

- **Backend:** FastAPI (`api.py`). `POST /api/carb-coverage` calls `calculate_carb_coverage_and_iob`
  directly and returns its two values separately. Validation errors come back as 422 with the
  message from `insulin_math`.
- **Frontend:** React + TypeScript with Vite (`web/`). The dev server proxies `/api` to port 8000.
- **History:** every successful calculation is saved with a UTC timestamp, all inputs and both
  results, in a local SQLite file (`history.py`, standard library only). `GET /api/history` returns
  the latest 50, newest first, and the UI lists them under the form. Rejected inputs are not saved.
  The file is `data/silky.db` (git-ignored); set `SILKY_DB_PATH` to use another one. Inspect it with
  `sqlite3 data/silky.db "select * from estimates"`.
- Python dependencies are managed with [uv](https://docs.astral.sh/uv/), frontend ones with npm.

**Run it** (needs `uv` and Node):

```bash
./dev.sh
```

Then open the URL Vite prints (usually http://localhost:5173). To run the two halves separately:

```bash
uv run uvicorn api:app --reload        # API on http://127.0.0.1:8000
cd web && npm install && npm run dev   # UI
```

**Checks:**

```bash
uv run python -m unittest -v           # Python tests (math + API)
cd web && npm run typecheck && npm run lint && npm test
```

## Open questions

- [x] Tech stack: web first, React frontend on a FastAPI backend
- [ ] Estimation approach: rule-based formula (carb ratio + correction factor) with lifestyle
      adjustments, an LLM, or both
- [ ] Where profile and dose history are stored once hosted (local SQLite for now), and how it is kept private (health data under GDPR)
- [ ] Exercise and stress inputs: in the MVP or later?
