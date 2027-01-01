"""Build data/treasuryiq.db from the CSV files.

Run from the project root:  python scripts/build_database.py
"""

import sys

from treasuryiq.database import DEFAULT_DB_PATH, connect_read_only
from treasuryiq.pipeline import run_pipeline
from treasuryiq.validation import DataValidationError


def main() -> int:
    try:
        checks = run_pipeline()
    except DataValidationError as error:
        print(f"Build stopped: {error}", file=sys.stderr)
        return 1

    print(f"{'check':<24}{'severity':<10}{'checked':>8}{'failed':>8}")
    for check in checks:
        print(
            f"{check.check_id:<24}{check.severity:<10}"
            f"{check.records_checked:>8}{len(check.failures):>8}"
        )
        for failure in check.failures:
            print(f"    {failure}")

    with connect_read_only() as connection:
        stored = connection.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
        current = connection.execute("SELECT COUNT(*) FROM current_observations").fetchone()[0]
    print(f"\n{stored} published numbers stored, {current} after removing repeats.")
    print(f"Database: {DEFAULT_DB_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
