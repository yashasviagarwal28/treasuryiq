"""Load the transcribed disclosure tables.

Files in ``data/raw`` keep the layout of the published table they came from, so a
reviewer can hold the CSV next to the PDF and compare them line by line. Reshaping
happens in code, never by hand.
"""

from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
REFERENCE_DIR = PROJECT_ROOT / "data" / "reference"

KM1_FILES = ("pillar3_km1_2026q2.csv", "pillar3_km1_2025q2.csv")
INTERIM_GROUP_FILE = "interim_group_2026h1.csv"
INTERIM_ENTITY_FILE = "interim_entity_liquidity_2026h1.csv"


def load_reference(name: str) -> pd.DataFrame:
    """Load a reference table: ``entities``, ``metrics`` or ``sources``."""
    # keep_default_na=False leaves an empty note as "" instead of NaN.
    return pd.read_csv(REFERENCE_DIR / f"{name}.csv", dtype=str, keep_default_na=False)


def load_group_table(filename: str) -> pd.DataFrame:
    """Load a group table as one row per metric and one column per reporting date.

    US$ millions are converted to US$ billions so that every amount shares a unit.
    """
    raw = pd.read_csv(RAW_DIR / filename).set_index("metric_id")
    # Date columns are the ones named like 2026-06-30.
    values = raw.filter(regex=r"^\d{4}-\d{2}-\d{2}$").astype(float)
    in_millions = raw["unit"] == "usd_m"
    values.loc[in_millions] = values.loc[in_millions] / 1_000
    return values


def load_entity_table() -> pd.DataFrame:
    """Load operating-entity liquidity. Amounts are US$ billions, ratios are percent."""
    return pd.read_csv(RAW_DIR / INTERIM_ENTITY_FILE)
