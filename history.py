"""History of calculations, stored in a local SQLite file (standard library only).

Each successful calculation is saved with a UTC timestamp, every input and
both results. The database file is data/silky.db unless SILKY_DB_PATH is set.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).parent / "data" / "silky.db"

INPUT_COLUMNS = (
    "current_meal_carbs_g",
    "previous_dose_units",
    "elapsed_minutes_since_previous_dose",
    "previous_meal_carbs_g",
    "carbs_per_unit",
    "fraction_still_active",
)
RESULT_COLUMNS = ("carb_coverage_units", "estimated_iob_units")

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS estimates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    {", ".join(f"{name} REAL NOT NULL" for name in INPUT_COLUMNS + RESULT_COLUMNS)}
)
"""


def db_path() -> Path:
    return Path(os.environ.get("SILKY_DB_PATH", DEFAULT_DB_PATH))


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    """Open the database, creating the file and table if needed."""
    path = Path(path) if path is not None else db_path()
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute(_SCHEMA)
    return conn


def save_estimate(
    conn: sqlite3.Connection,
    inputs: dict[str, float],
    results: dict[str, float],
    *,
    now: datetime | None = None,
) -> dict:
    """Insert one calculation and return the stored row."""
    created_at = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    columns = ("created_at",) + INPUT_COLUMNS + RESULT_COLUMNS
    values = [created_at] + [inputs[c] for c in INPUT_COLUMNS] + [results[c] for c in RESULT_COLUMNS]
    with conn:
        cursor = conn.execute(
            f"INSERT INTO estimates ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
            values,
        )
    return get_estimate(conn, cursor.lastrowid)


def get_estimate(conn: sqlite3.Connection, estimate_id: int) -> dict:
    row = conn.execute("SELECT * FROM estimates WHERE id = ?", (estimate_id,)).fetchone()
    return dict(row)


def list_estimates(conn: sqlite3.Connection, limit: int = 50) -> list[dict]:
    """Most recent first."""
    rows = conn.execute(
        "SELECT * FROM estimates ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(row) for row in rows]
