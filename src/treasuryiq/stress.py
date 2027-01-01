"""Hypothetical liquidity stress tests.

This is a teaching model, not a regulatory calculation. It asks one question: if net
outflows were higher and liquid assets lower than published, what would the LCR be?

The published LCR already assumes a severe 30-day stress. Every scenario here is an
extra shock on top of that one.
"""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import pandas as pd

from treasuryiq.source_data import PROJECT_ROOT

SCENARIO_FILE = PROJECT_ROOT / "data" / "scenarios" / "scenarios.csv"
MINIMUM_LCR = 100.0


@dataclass(frozen=True)
class Scenario:
    """Two shocks, each in percent. Both are invented, never published by a bank."""

    scenario_id: str
    name: str
    outflow_increase_pct: float
    hqla_reduction_pct: float
    description: str = ""

    def __post_init__(self) -> None:
        if not (math.isfinite(self.outflow_increase_pct) and self.outflow_increase_pct >= 0):
            raise ValueError(f"{self.name}: outflow increase must be zero or more")
        if not 0 <= self.hqla_reduction_pct <= 100:
            raise ValueError(f"{self.name}: HQLA reduction must be between 0 and 100")


@dataclass(frozen=True)
class StressResult:
    """Liquidity after a scenario. Amounts are US$ billions and the LCR is percent."""

    scenario: Scenario
    hqla: float
    net_outflows: float

    @property
    def lcr(self) -> float:
        return 100 * self.hqla / self.net_outflows

    @property
    def surplus(self) -> float:
        """Liquid assets left after covering net outflows. Negative means a shortfall."""
        return self.hqla - self.net_outflows

    @property
    def above_minimum(self) -> bool:
        return self.lcr >= MINIMUM_LCR


def _check_amounts(hqla: float, net_outflows: float) -> None:
    if not (math.isfinite(hqla) and math.isfinite(net_outflows) and hqla > 0 and net_outflows > 0):
        raise ValueError("HQLA and net outflows must be positive numbers")


def run_scenario(hqla: float, net_outflows: float, scenario: Scenario) -> StressResult:
    """Apply one scenario to a starting position."""
    _check_amounts(hqla, net_outflows)
    return StressResult(
        scenario=scenario,
        hqla=hqla * (1 - scenario.hqla_reduction_pct / 100),
        net_outflows=net_outflows * (1 + scenario.outflow_increase_pct / 100),
    )


def run_scenarios(hqla: float, net_outflows: float, scenarios: Iterable[Scenario]) -> pd.DataFrame:
    """Apply several scenarios and return one row for each."""
    results = [run_scenario(hqla, net_outflows, scenario) for scenario in scenarios]
    return pd.DataFrame(
        {
            "scenario": [r.scenario.name for r in results],
            "outflow_increase_pct": [r.scenario.outflow_increase_pct for r in results],
            "hqla_reduction_pct": [r.scenario.hqla_reduction_pct for r in results],
            "hqla": [r.hqla for r in results],
            "net_outflows": [r.net_outflows for r in results],
            "lcr": [r.lcr for r in results],
            "surplus": [r.surplus for r in results],
            "above_minimum": [r.above_minimum for r in results],
        }
    )


def outflow_increase_to_minimum(hqla: float, net_outflows: float) -> float:
    """Percent rise in net outflows that brings the LCR to 100%, all else unchanged.

    Negative if the LCR is already below 100%.
    """
    _check_amounts(hqla, net_outflows)
    return 100 * (hqla / net_outflows - 1)


def hqla_reduction_to_minimum(hqla: float, net_outflows: float) -> float:
    """Percent fall in liquid assets that brings the LCR to 100%, all else unchanged."""
    _check_amounts(hqla, net_outflows)
    return 100 * (1 - net_outflows / hqla)


def sensitivity_grid(
    hqla: float,
    net_outflows: float,
    outflow_increases: Sequence[float],
    hqla_reductions: Sequence[float],
) -> pd.DataFrame:
    """LCR for every pair of shocks. Rows are HQLA reductions, columns outflow increases."""
    grid = {
        increase: {
            reduction: run_scenario(
                hqla, net_outflows, Scenario("grid", "Grid", increase, reduction)
            ).lcr
            for reduction in hqla_reductions
        }
        for increase in outflow_increases
    }
    return pd.DataFrame(grid).rename_axis(index="hqla_reduction", columns="outflow_increase")


def stress_entity_lcr(lcr: pd.Series, scenario: Scenario) -> pd.Series:
    """Apply one scenario to published entity LCRs.

    The shocks scale the top and bottom of the ratio, so the ratio alone is enough.
    That avoids the entity amounts, which are printed in whole US$ billions only.
    """
    factor = (1 - scenario.hqla_reduction_pct / 100) / (1 + scenario.outflow_increase_pct / 100)
    return lcr * factor


def load_scenarios() -> list[Scenario]:
    """Read the scenario file. Invalid shocks and repeated names are rejected."""
    rows = pd.read_csv(SCENARIO_FILE).to_dict("records")
    scenarios = [Scenario(**row) for row in rows]
    if len({scenario.scenario_id for scenario in scenarios}) != len(scenarios):
        raise ValueError("scenario_id values must be unique")
    return scenarios
