"""Data quality rules.

There are two severities, because there are two kinds of problem:

* ``error``: the data cannot be used, for example a missing value. The build stops.
* ``warning``: the data is usable but a person should look, for example two reports
  that disagree. Banks do restate figures, so this is recorded and the build continues.
"""

from dataclasses import dataclass

import pandas as pd

from treasuryiq.reconcile import RATIO_COMPONENTS, check_ratio

KEY = ["entity_id", "metric_id", "reporting_date", "source_id"]
MAX_PLAUSIBLE_RATIO = 1_000


@dataclass(frozen=True)
class CheckResult:
    """Outcome of one rule. ``failures`` holds one readable line per problem."""

    check_id: str
    description: str
    severity: str
    records_checked: int
    failures: tuple[str, ...] = ()

    @property
    def passed(self) -> bool:
        return not self.failures


class DataValidationError(ValueError):
    """Raised when at least one error-level rule fails."""

    def __init__(self, results: list[CheckResult]):
        self.results = results
        lines = [f"{r.check_id}: {item}" for r in results for item in r.failures]
        super().__init__("source data failed validation\n  " + "\n  ".join(lines))


def _label(row) -> str:
    return f"{row.entity_id} {row.metric_id} {row.reporting_date} ({row.source_id})"


def _rule(check_id: str, description: str, data: pd.DataFrame, bad: pd.Series) -> CheckResult:
    failures = tuple(_label(row) for row in data[bad].itertuples())
    return CheckResult(check_id, description, "error", len(data), failures)


def check_structure(
    data: pd.DataFrame, metrics: pd.DataFrame, entities: pd.DataFrame
) -> list[CheckResult]:
    """Error-level rules: is each number present, legal and identifiable?"""
    kinds = data["metric_id"].map(metrics.set_index("metric_id")["kind"])
    expected_unit = kinds.map({"ratio": "pct", "amount": "usd_bn"})
    dates = pd.to_datetime(data["reporting_date"], format="%Y-%m-%d", errors="coerce")
    return [
        _rule("value_present", "Every value is a number", data, data["value"].isna()),
        _rule("value_positive", "Every value is above zero", data, data["value"] <= 0),
        _rule(
            "ratio_plausible",
            f"No ratio exceeds {MAX_PLAUSIBLE_RATIO}%",
            data,
            (data["unit"] == "pct") & (data["value"] > MAX_PLAUSIBLE_RATIO),
        ),
        _rule("metric_known", "Every metric is defined in metrics.csv", data, kinds.isna()),
        _rule(
            "entity_known",
            "Every entity is defined in entities.csv",
            data,
            ~data["entity_id"].isin(entities["entity_id"]),
        ),
        _rule(
            "unit_matches",
            "Ratios are percent and amounts are US$ billions",
            data,
            kinds.notna() & (data["unit"] != expected_unit),
        ),
        _rule(
            "date_quarter_end",
            "Every reporting date is a real quarter-end",
            data,
            ~dates.dt.is_quarter_end,
        ),
        _rule("key_unique", "No number is recorded twice", data, data.duplicated(KEY, keep=False)),
        _rule(
            "source_recorded",
            "Every number has a page reference",
            data,
            data["page"].isna() | (data["page"] == ""),
        ),
    ]


def check_ratios(data: pd.DataFrame) -> CheckResult:
    """Warning: does each published ratio agree with its published components?"""
    checked = 0
    failures = []
    for (entity, date, source), rows in data.groupby(["entity_id", "reporting_date", "source_id"]):
        facts = rows.set_index("metric_id")
        for ratio, (top, bottom) in RATIO_COMPONENTS.items():
            if not {ratio, top, bottom} <= set(facts.index):
                continue
            checked += 1
            result = check_ratio(
                facts.at[top, "value"],
                facts.at[bottom, "value"],
                facts.at[ratio, "value"],
                amount_step=max(facts.at[top, "print_step"], facts.at[bottom, "print_step"]),
                ratio_step=facts.at[ratio, "print_step"],
            )
            if not result.consistent:
                failures.append(
                    f"{entity} {ratio} {date} ({source}): published {result.published:g}, "
                    f"components allow {result.low:.1f} to {result.high:.1f}"
                )
    return CheckResult(
        "ratio_reconciles",
        "Published ratios agree with their components",
        "warning",
        checked,
        tuple(failures),
    )


def check_net_outflows(data: pd.DataFrame) -> CheckResult:
    """Warning: do net outflows equal outflows minus inflows, allowing for rounding?"""
    parts = ["cash_outflows", "cash_inflows", "net_outflows"]
    wide = data[data["metric_id"].isin(parts)].pivot(
        index=["entity_id", "reporting_date", "source_id"], columns="metric_id", values="value"
    )
    wide = wide.reindex(columns=parts).dropna()
    gap = (wide["cash_outflows"] - wide["cash_inflows"] - wide["net_outflows"]).abs()
    # Three figures, each rounded to 0.1, can be out by 0.05 each.
    failures = tuple(
        f"{entity} {date} ({source}): gap of {value:.2f}"
        for (entity, date, source), value in gap[gap > 0.15 + 1e-9].items()
    )
    return CheckResult(
        "net_outflows_reconcile",
        "Net outflows equal outflows minus inflows",
        "warning",
        len(wide),
        failures,
    )


def check_sources_agree(data: pd.DataFrame) -> CheckResult:
    """Warning: when two reports print the same figure, do they match?"""
    checked = 0
    failures = []
    for (entity, metric, date), rows in data.groupby(["entity_id", "metric_id", "reporting_date"]):
        if len(rows) < 2:
            continue
        checked += 1
        spread = rows["value"].max() - rows["value"].min()
        # Each figure can be out by half its own printed step.
        allowed = rows["print_step"].nlargest(2).sum() / 2
        if spread > allowed + 1e-9:
            failures.append(f"{entity} {metric} {date}: reports differ by {spread:.3f}")
    return CheckResult(
        "sources_agree",
        "Figures printed in two reports match",
        "warning",
        checked,
        tuple(failures),
    )


def validate(
    data: pd.DataFrame, metrics: pd.DataFrame, entities: pd.DataFrame
) -> list[CheckResult]:
    """Run every rule. Raises ``DataValidationError`` if an error-level rule fails."""
    structure = check_structure(data, metrics, entities)
    errors = [result for result in structure if not result.passed]
    if errors:
        # Arithmetic on broken data would only add misleading messages.
        raise DataValidationError(errors)
    return [*structure, check_ratios(data), check_net_outflows(data), check_sources_agree(data)]
