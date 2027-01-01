"""Tests for the historical analysis. Expected numbers were worked out by hand."""

import pytest

from treasuryiq.analytics import attribute_ratio_change, compare_periods, explain_lcr

START, END = "2025-06-30", "2026-06-30"


def test_history_covers_nine_quarters_in_order(history):
    assert len(history) == 9
    assert history.index.is_monotonic_increasing
    assert history.notna().all().all()


def test_surplus_is_liquid_assets_minus_net_outflows(history):
    # 713.7 - 534.5. HSBC publishes this surplus as $179bn.
    assert history.at[END, "surplus"] == pytest.approx(179.2)


def test_comparable_flag_starts_in_june_2025(history):
    assert list(history.index[history["comparable"]])[0] == START
    assert history["comparable"].sum() == 5


def test_compare_periods(history):
    table = compare_periods(history, START, END)
    # 713.7 / 678.1 - 1 = 5.25%   and   534.5 / 485.5 - 1 = 10.09%
    assert table.at["hqla", "percent_change"] == pytest.approx(5.25, abs=0.01)
    assert table.at["net_outflows", "percent_change"] == pytest.approx(10.09, abs=0.01)
    assert table.at["lcr", "change"] == -6


def test_ratios_have_no_percent_change(history):
    table = compare_periods(history, START, END)
    ratios = ["lcr", "nsfr", "cet1_ratio", "leverage_ratio"]
    assert table.loc[ratios, "percent_change"].isna().all()


def test_compare_periods_rejects_an_unknown_date(history):
    with pytest.raises(KeyError, match="2020-03-31"):
        compare_periods(history, "2020-03-31", END)


def test_attribution_by_hand():
    # 100/100 to 120/150: the ratio falls from 100% to 80%.
    # Top:    20 * average(1/100, 1/150)        = +16.67 points
    # Bottom: (1/150 - 1/100) * average(100, 120) = -36.67 points
    result = attribute_ratio_change(100, 100, 120, 150)
    assert result.numerator_effect == pytest.approx(16.667, abs=0.001)
    assert result.denominator_effect == pytest.approx(-36.667, abs=0.001)
    assert result.change == pytest.approx(-20)


@pytest.mark.parametrize(
    "amounts", [(100, 50, 130, 60), (80, 90, 70, 40), (5, 5, 5, 5), (1, 1000, 1000, 1)]
)
def test_attribution_leaves_nothing_unexplained(amounts):
    result = attribute_ratio_change(*amounts)
    assert result.numerator_effect + result.denominator_effect == pytest.approx(result.change)


def test_unchanged_part_has_no_effect():
    assert attribute_ratio_change(100, 50, 100, 60).numerator_effect == 0
    assert attribute_ratio_change(100, 50, 120, 50).denominator_effect == 0


@pytest.mark.parametrize("position", range(4))
def test_attribution_rejects_amounts_that_are_not_positive(position):
    amounts = [100, 50, 120, 60]
    amounts[position] = 0
    with pytest.raises(ValueError, match="positive"):
        attribute_ratio_change(*amounts)


def test_lcr_drivers_add_up(history):
    effects = explain_lcr(history, START, END)
    expected = 100 * (713.7 / 534.5 - 678.1 / 485.5)
    assert effects.sum() == pytest.approx(expected)
    assert effects["Liquid assets"] > 0
    assert effects["Cash outflows"] < 0
    assert effects["Cash inflows"] > 0


def test_lcr_drivers_when_nothing_changed(history):
    assert (explain_lcr(history, END, END) == 0).all()


def test_entities_are_sorted_by_lcr_change(entities):
    assert len(entities) == 10
    assert entities.index[0] == "Hang Seng Bank"
    assert entities.iloc[0]["lcr_change"] == 288 - 322
    assert (entities["lcr_change"] < 0).sum() == 6
