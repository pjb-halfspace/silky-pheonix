"""History of calculations: Postgres when DATABASE_URL is set (production, Neon),
otherwise a local SQLite file (development).

Each successful calculation is saved with a UTC timestamp, every input and
both results. The SQLite file is data/silky.db unless SILKY_DB_PATH is set.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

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
_NUMBER_COLUMNS = INPUT_COLUMNS + RESULT_COLUMNS


def _schema(dialect: str) -> str:
    if dialect == "postgres":
        id_column = "id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY"
        created_at = "created_at TIMESTAMPTZ NOT NULL"
        number = "DOUBLE PRECISION"  # Postgres REAL is only 4 bytes
    else:
        id_column = "id INTEGER PRIMARY KEY AUTOINCREMENT"
        created_at = "created_at TEXT NOT NULL"
        number = "REAL"  # SQLite REAL is 8 bytes
    columns = [id_column, created_at] + [f"{c} {number} NOT NULL" for c in _NUMBER_COLUMNS]
    return f"CREATE TABLE IF NOT EXISTS estimates ({', '.join(columns)})"


class Database:
    """A connection plus the few dialect differences between SQLite and Postgres.

    SQL is written with "?" placeholders and translated for Postgres.
    """

    def __init__(self, conn: Any, dialect: str):
        self.conn = conn
        self.dialect = dialect

    def execute(self, sql: str, params: tuple | list = ()) -> list[dict]:
        if self.dialect == "postgres":
            sql = sql.replace("?", "%s")
        cursor = self.conn.execute(sql, params)
        rows = cursor.fetchall() if cursor.description else []
        return [dict(row) for row in rows]

    def commit(self) -> None:
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()


def _is_postgres_url(target: str) -> bool:
    return target.startswith(("postgres://", "postgresql://"))


def connect(target: str | Path | None = None, **postgres_options: Any) -> Database:
    """Open the database and create the table if needed.

    target: a postgres:// URL, a SQLite path, or ":memory:". Defaults to
    DATABASE_URL if set, else SILKY_DB_PATH, else data/silky.db.
    """
    if target is None:
        target = os.environ.get("DATABASE_URL") or os.environ.get("SILKY_DB_PATH") or DEFAULT_DB_PATH

    if isinstance(target, str) and _is_postgres_url(target):
        import psycopg
        from psycopg.rows import dict_row

        # prepare_threshold=None: Neon's pooled URL goes through PgBouncer,
        # which does not support server-side prepared statements.
        conn = psycopg.connect(target, row_factory=dict_row, prepare_threshold=None, **postgres_options)
        db = Database(conn, "postgres")
    else:
        path = Path(target)
        if str(path) != ":memory:":
            path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        db = Database(conn, "sqlite")

    db.execute(_schema(db.dialect))
    db.commit()
    return db


def _normalize(row: dict) -> dict:
    """Return created_at as an ISO 8601 UTC string on both databases."""
    created_at = row["created_at"]
    if isinstance(created_at, datetime):
        row["created_at"] = created_at.astimezone(timezone.utc).isoformat(timespec="seconds")
    return row


def save_estimate(
    db: Database,
    inputs: dict[str, float],
    results: dict[str, float],
    *,
    now: datetime | None = None,
) -> dict:
    """Insert one calculation and return the stored row."""
    created_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if db.dialect == "sqlite":
        created_at = created_at.isoformat(timespec="seconds")
    columns = ("created_at",) + _NUMBER_COLUMNS
    values = [created_at] + [inputs[c] for c in INPUT_COLUMNS] + [results[c] for c in RESULT_COLUMNS]
    rows = db.execute(
        f"INSERT INTO estimates ({', '.join(columns)}) "
        f"VALUES ({', '.join('?' * len(columns))}) RETURNING *",
        values,
    )
    db.commit()
    return _normalize(rows[0])


def list_estimates(db: Database, limit: int = 50) -> list[dict]:
    """Most recent first."""
    rows = db.execute("SELECT * FROM estimates ORDER BY created_at DESC, id DESC LIMIT ?", (limit,))
    return [_normalize(row) for row in rows]
