"""Historical analysis of the published figures. Nothing here is hypothetical."""

import sqlite3
from dataclasses import dataclass

import pandas as pd

# HSBC changed its liquidity consolidation process in the second quarter of 2024 and
# reports averages, so the effect fed in over the following year. Treating June 2025 as
# the first comparable quarter is this project's judgement. See docs/concepts.md.
COMPARABLE_FROM = "2025-06-30"


@dataclass(frozen=True)
class RatioChange:
    """How far a ratio moved, in percentage points, and what moved it."""

    start: float
    end: float
    numerator_effect: float
    denominator_effect: float

    @property
    def change(self) -> float:
        return self.end - self.start


def load_group_history(connection: sqlite3.Connection) -> pd.DataFrame:
    """Return one row per quarter and one column per metric, oldest quarter first."""
    rows = pd.read_sql_query(
        """
        SELECT reporting_date, metric_id, value
        FROM current_observations
        WHERE entity_id = 'group'
        """,
        connection,
    )
    history = rows.pivot(index="reporting_date", columns="metric_id", values="value").sort_index()
    history["surplus"] = history["hqla"] - history["net_outflows"]
    history["comparable"] = history.index >= COMPARABLE_FROM
    history.columns.name = None
    return history


def load_entity_changes(connection: sqlite3.Connection) -> pd.DataFrame:
    """Return each entity's first and latest LCR and NSFR, largest LCR fall first."""
    rows = pd.read_sql_query(
        """
        SELECT e.short_name, e.name AS legal_name, o.reporting_date, o.metric_id, o.value
        FROM current_observations AS o
        JOIN entities AS e USING (entity_id)
        WHERE e.level = 'entity' AND o.metric_id IN ('lcr', 'nsfr')
        """,
        connection,
    )
    first, last = rows["reporting_date"].min(), rows["reporting_date"].max()
    wide = rows.pivot(index="short_name", columns=["metric_id", "reporting_date"], values="value")
    table = pd.DataFrame(
        {
            f"{metric}_{label}": wide[(metric, date)]
            for metric in ("lcr", "nsfr")
            for label, date in (("start", first), ("end", last))
        }
    )
    for metric in ("lcr", "nsfr"):
        table[f"{metric}_change"] = table[f"{metric}_end"] - table[f"{metric}_start"]
    table["legal_name"] = rows.groupby("short_name")["legal_name"].first()
    table.attrs = {"start": first, "end": last}
    return table.sort_values("lcr_change")


def compare_periods(history: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    """Compare two quarters. Percent change is left empty for ratios.

    A move from 140% to 134% is a fall of 6 percentage points. Calling it a fall of
    4.3% would be correct arithmetic but easy to misread, so it is not reported.
    """
    missing = [date for date in (start, end) if date not in history.index]
    if missing:
        raise KeyError(f"no data for {', '.join(missing)}")

    table = pd.DataFrame({"start": history.loc[start], "end": history.loc[end]})
    table = table.drop("comparable").astype(float)
    table["change"] = table["end"] - table["start"]
    is_ratio = table.index.str.endswith("_ratio") | table.index.isin(["lcr", "nsfr"])
    table["percent_change"] = (100 * table["change"] / table["start"]).mask(is_ratio)
    return table


def attribute_ratio_change(
    top_start: float, bottom_start: float, top_end: float, bottom_end: float
) -> RatioChange:
    """Split the change in ``top / bottom`` between its two parts.

    Changing the top first gives a slightly different split from changing the bottom
    first. Averaging both orders treats the two fairly and leaves nothing unexplained.
    """
    if min(top_start, bottom_start, top_end, bottom_end) <= 0:
        raise ValueError("all four amounts must be positive")
    numerator = (top_end - top_start) * (1 / bottom_start + 1 / bottom_end) / 2
    denominator = (1 / bottom_end - 1 / bottom_start) * (top_start + top_end) / 2
    return RatioChange(
        start=100 * top_start / bottom_start,
        end=100 * top_end / bottom_end,
        numerator_effect=100 * numerator,
        denominator_effect=100 * denominator,
    )


def explain_lcr(history: pd.DataFrame, start: str, end: str) -> pd.Series:
    """Split the LCR change between liquid assets, cash outflows and cash inflows.

    Effects are in percentage points and add up to the change in the recomputed LCR,
    which can differ from the published whole-number LCR by rounding.
    """
    before, after = history.loc[start], history.loc[end]
    split = attribute_ratio_change(
        before["hqla"], before["net_outflows"], after["hqla"], after["net_outflows"]
    )
    outflow_change = after["cash_outflows"] - before["cash_outflows"]
    inflow_change = after["cash_inflows"] - before["cash_inflows"]
    net_change = outflow_change - inflow_change
    # Net outflows are outflows minus inflows, so their effect is shared in proportion.
    per_billion = split.denominator_effect / net_change if net_change else 0.0
    return pd.Series(
        {
            "Liquid assets": split.numerator_effect,
            "Cash outflows": per_billion * outflow_change,
            "Cash inflows": -per_billion * inflow_change,
        }
    )
