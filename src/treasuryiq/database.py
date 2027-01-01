"""Build and read the SQLite database."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

import pandas as pd

from treasuryiq.source_data import PROJECT_ROOT
from treasuryiq.validation import CheckResult

DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "treasuryiq.db"
SCHEMA_PATH = Path(__file__).with_name("schema.sql")

TABLE_COLUMNS = {
    "sources": ["source_id", "raw_file", "title", "publisher", "url", "accessed_on", "priority"],
    "metrics": ["metric_id", "name", "category", "kind", "averaging", "definition"],
    "entities": [
        "entity_id",
        "name",
        "short_name",
        "level",
        "lcr_basis",
        "nsfr_basis",
        "scope_note",
    ],
    "observations": [
        "entity_id",
        "metric_id",
        "reporting_date",
        "value",
        "unit",
        "print_step",
        "source_id",
        "page",
        "table_ref",
        "row_ref",
    ],
}


def _insert(connection: sqlite3.Connection, table: str, frame: pd.DataFrame) -> None:
    # Names come from the constant above. Values are always bound, never formatted in.
    columns = TABLE_COLUMNS[table]
    marks = ", ".join("?" * len(columns))
    rows = frame[columns].astype(object).values.tolist()
    connection.executemany(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})", rows)


def write_database(
    path: Path,
    observations: pd.DataFrame,
    references: dict[str, pd.DataFrame],
    checks: list[CheckResult],
) -> None:
    """Create the database from scratch and replace any earlier version.

    The work happens in a temporary file that is swapped in at the end, so a failed
    build leaves the previous database untouched.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".building")
    temporary.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(temporary)) as connection:
            connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                for table in ("sources", "metrics", "entities"):
                    _insert(connection, table, references[table])
                _insert(connection, "observations", observations)
                connection.executemany(
                    "INSERT INTO quality_checks VALUES (?, ?, ?, ?, ?, ?)",
                    [
                        (
                            check.check_id,
                            check.description,
                            check.severity,
                            check.records_checked,
                            len(check.failures),
                            "\n".join(check.failures),
                        )
                        for check in checks
                    ],
                )
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def connect_read_only(path: Path = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    """Open the database so that nothing can change it. The dashboard will use this."""
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run: python scripts/build_database.py")
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as connection:
        yield connection
