"""Turn the transcribed tables into one tidy table of observations.

Each row is one published number: which entity, which metric, which date, what value,
and where it was printed. Unreadable values become NaN here so that validation can
report them all together, rather than stopping at the first one.
"""

import pandas as pd

from treasuryiq.source_data import INTERIM_ENTITY_FILE, RAW_DIR, load_reference

COLUMNS = [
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
]

# unit in the file: (multiplier to the standard unit, standard unit, printed step)
UNITS = {
    "usd_bn": (1.0, "usd_bn", 0.1),
    "usd_m": (0.001, "usd_bn", 0.001),
    "pct": (1.0, "pct", 0.1),
}
WHOLE_PERCENT_METRICS = ["lcr", "nsfr"]
ENTITY_UNITS = {"lcr": "pct", "hqla": "usd_bn", "net_outflows": "usd_bn", "nsfr": "pct"}


def _read(filename: str) -> pd.DataFrame:
    return pd.read_csv(RAW_DIR / filename, dtype=str, keep_default_na=False)


def tidy_group(raw: pd.DataFrame, source: dict[str, str]) -> pd.DataFrame:
    """Reshape a group table from one column per date to one row per number."""
    id_columns = [c for c in ("metric_id", "unit", "row_ref", "page", "table_ref") if c in raw]
    tidy = raw.melt(id_vars=id_columns, var_name="reporting_date", value_name="value")

    unknown = set(tidy["unit"]) - set(UNITS)
    if unknown:
        raise ValueError(f"unknown unit in {source['raw_file']}: {sorted(unknown)}")

    factor = tidy["unit"].map(lambda unit: UNITS[unit][0])
    tidy["value"] = pd.to_numeric(tidy["value"], errors="coerce") * factor
    tidy["print_step"] = tidy["unit"].map(lambda unit: UNITS[unit][2])
    tidy.loc[tidy["metric_id"].isin(WHOLE_PERCENT_METRICS), "print_step"] = 1.0
    tidy["unit"] = tidy["unit"].map(lambda unit: UNITS[unit][1])
    tidy["entity_id"] = "group"
    return _add_source(tidy, source)


def tidy_entity(raw: pd.DataFrame, source: dict[str, str]) -> pd.DataFrame:
    """Reshape the entity table, where every figure is printed as a whole number."""
    tidy = raw.melt(
        id_vars=["entity_id", "reporting_date"], var_name="metric_id", value_name="value"
    )
    tidy["value"] = pd.to_numeric(tidy["value"], errors="coerce")
    tidy["unit"] = tidy["metric_id"].map(ENTITY_UNITS)
    tidy["print_step"] = 1.0
    return _add_source(tidy, source)


def _add_source(tidy: pd.DataFrame, source: dict[str, str]) -> pd.DataFrame:
    tidy["source_id"] = source["source_id"]
    # A page recorded on the row wins over the page recorded for the whole file.
    for column in ("page", "table_ref"):
        if column not in tidy:
            tidy[column] = source[column]
    if "row_ref" not in tidy:
        tidy["row_ref"] = ""
    return tidy[COLUMNS]


def extract_observations() -> pd.DataFrame:
    """Read every registered raw file and return all observations."""
    frames = []
    for source in load_reference("sources").to_dict("records"):
        reshape = tidy_entity if source["raw_file"] == INTERIM_ENTITY_FILE else tidy_group
        frames.append(reshape(_read(source["raw_file"]), source))
    return pd.concat(frames, ignore_index=True)
