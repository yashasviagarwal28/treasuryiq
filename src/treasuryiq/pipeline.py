"""The ETL pipeline: extract, validate, load."""

from pathlib import Path

from treasuryiq.database import DEFAULT_DB_PATH, write_database
from treasuryiq.extract import extract_observations
from treasuryiq.source_data import load_reference
from treasuryiq.validation import CheckResult, validate


def run_pipeline(path: Path = DEFAULT_DB_PATH) -> list[CheckResult]:
    """Rebuild the database from the CSV files and return the quality results."""
    references = {name: load_reference(name) for name in ("sources", "metrics", "entities")}
    references["sources"]["priority"] = references["sources"]["priority"].astype(int)

    observations = extract_observations()
    checks = validate(observations, references["metrics"], references["entities"])
    write_database(path, observations, references, checks)
    return checks
