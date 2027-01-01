"""Tests for the stress engine. Expected numbers were worked out by hand."""

import pandas as pd
import pytest

from treasuryiq import stress
from treasuryiq.charts import scenario_lcr, sensitivity_heatmap
from treasuryiq.stress import (
    Scenario,
    hqla_reduction_to_minimum,
    load_scenarios,
    outflow_increase_to_minimum,
    run_scenario,
    run_scenarios,
    sensitivity_grid,
    stress_entity_lcr,
)

HQLA, NET_OUTFLOWS = 713.7, 534.5


def shock(outflows=0.0, hqla=0.0):
    return Scenario("test", "Test", outflows, hqla)


def test_scenario_by_hand():
    # 200 * 0.90 = 180 and 100 * 1.20 = 120, so the LCR is 150% and the surplus 60.
    result = run_scenario(200, 100, shock(outflows=20, hqla=10))
    assert result.hqla == pytest.approx(180)
    assert result.net_outflows == pytest.approx(120)
    assert result.lcr == pytest.approx(150)
    assert result.surplus == pytest.approx(60)
    assert result.above_minimum


def test_no_shock_returns_the_starting_position():
    result = run_scenario(HQLA, NET_OUTFLOWS, shock())
    assert (result.hqla, result.net_outflows) == (HQLA, NET_OUTFLOWS)


def test_shortfall_is_a_negative_surplus():
    result = run_scenario(100, 100, shock(outflows=10))
    assert result.surplus == pytest.approx(-10)
    assert not result.above_minimum


def test_exactly_100_counts_as_meeting_the_minimum():
    assert run_scenario(100, 100, shock()).above_minimum


def test_losing_every_liquid_asset_gives_zero():
    assert run_scenario(HQLA, NET_OUTFLOWS, shock(hqla=100)).lcr == 0


@pytest.mark.parametrize("field", ["outflows", "hqla"])
def test_a_bigger_shock_always_lowers_the_lcr(field):
    ratios = [run_scenario(HQLA, NET_OUTFLOWS, shock(**{field: s})).lcr for s in range(0, 60, 5)]
    assert ratios == sorted(ratios, reverse=True)
    assert len(set(ratios)) == len(ratios)


def test_break_even_points_land_on_100():
    rise = outflow_increase_to_minimum(HQLA, NET_OUTFLOWS)
    fall = hqla_reduction_to_minimum(HQLA, NET_OUTFLOWS)
    # 713.7 / 534.5 - 1 = 33.5%   and   1 - 534.5 / 713.7 = 25.1%
    assert rise == pytest.approx(33.5, abs=0.05)
    assert fall == pytest.approx(25.1, abs=0.05)
    assert run_scenario(HQLA, NET_OUTFLOWS, shock(outflows=rise)).lcr == pytest.approx(100)
    assert run_scenario(HQLA, NET_OUTFLOWS, shock(hqla=fall)).lcr == pytest.approx(100)


def test_break_even_is_negative_when_already_below_100():
    assert outflow_increase_to_minimum(90, 100) == pytest.approx(-10)


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf")])
def test_invalid_outflow_shock_is_rejected(value):
    with pytest.raises(ValueError, match="outflow increase"):
        shock(outflows=value)


@pytest.mark.parametrize("value", [-1, 100.1, float("nan")])
def test_invalid_hqla_shock_is_rejected(value):
    with pytest.raises(ValueError, match="HQLA reduction"):
        shock(hqla=value)


@pytest.mark.parametrize("amounts", [(0, 100), (100, 0), (-5, 100), (float("nan"), 100)])
def test_invalid_starting_position_is_rejected(amounts):
    for function in (outflow_increase_to_minimum, hqla_reduction_to_minimum):
        with pytest.raises(ValueError, match="positive"):
            function(*amounts)
    with pytest.raises(ValueError, match="positive"):
        run_scenario(*amounts, shock())


def test_grid_matches_single_scenarios():
    grid = sensitivity_grid(HQLA, NET_OUTFLOWS, [0, 20], [0, 10, 30])
    assert grid.shape == (3, 2)
    expected = run_scenario(HQLA, NET_OUTFLOWS, shock(outflows=20, hqla=10)).lcr
    assert grid.at[10, 20] == pytest.approx(expected)


def test_entity_shortcut_matches_the_full_calculation():
    scenario = shock(outflows=30, hqla=15)
    full = run_scenario(HQLA, NET_OUTFLOWS, scenario).lcr
    shortcut = stress_entity_lcr(pd.Series([100 * HQLA / NET_OUTFLOWS]), scenario)
    assert shortcut[0] == pytest.approx(full)


def test_scenario_file_is_valid_and_starts_with_no_shock():
    scenarios = load_scenarios()
    assert len(scenarios) == 6
    assert (scenarios[0].outflow_increase_pct, scenarios[0].hqla_reduction_pct) == (0, 0)
    assert all(scenario.description for scenario in scenarios)


def test_repeated_scenario_id_is_rejected(tmp_path, monkeypatch):
    path = tmp_path / "scenarios.csv"
    header = "scenario_id,name,outflow_increase_pct,hqla_reduction_pct,description\n"
    path.write_text(header + "a,First,0,0,x\na,Second,5,5,y\n")
    monkeypatch.setattr(stress, "SCENARIO_FILE", path)
    with pytest.raises(ValueError, match="unique"):
        load_scenarios()


def test_scenario_chart_title_does_not_count_the_starting_point():
    results = run_scenarios(HQLA, NET_OUTFLOWS, load_scenarios())
    assert "in 1 of 5 hypothetical" in scenario_lcr(results).layout.title.text


def test_charts_say_they_are_hypothetical():
    results = run_scenarios(HQLA, NET_OUTFLOWS, load_scenarios())
    grid = sensitivity_grid(HQLA, NET_OUTFLOWS, [0, 50], [0, 30])
    for figure in (scenario_lcr(results), sensitivity_heatmap(grid)):
        assert "hypothetical" in figure.layout.title.text.lower()
