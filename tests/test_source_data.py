"""Integrity tests for the transcribed data. A typing slip should fail one of these."""

import pandas as pd
import pytest

from treasuryiq.reconcile import check_ratio
from treasuryiq.source_data import (
    INTERIM_GROUP_FILE,
    KM1_FILES,
    RAW_DIR,
    load_entity_table,
    load_group_table,
    load_reference,
)

GROUP_RATIOS = [
    ("lcr", "hqla", "net_outflows", 1),
    ("nsfr", "available_stable_funding", "required_stable_funding", 1),
    ("cet1_ratio", "cet1_capital", "rwa", 0.1),
    ("tier1_ratio", "tier1_capital", "rwa", 0.1),
    ("total_capital_ratio", "total_capital", "rwa", 0.1),
]


@pytest.mark.parametrize("filename", KM1_FILES)
@pytest.mark.parametrize(("ratio", "top", "bottom", "step"), GROUP_RATIOS)
def test_group_ratios_match_their_components(filename, ratio, top, bottom, step):
    table = load_group_table(filename)
    for date in table.columns:
        result = check_ratio(
            table.at[top, date],
            table.at[bottom, date],
            table.at[ratio, date],
            amount_step=0.1,
            ratio_step=step,
        )
        assert result.consistent, f"{ratio} on {date}: {result}"


@pytest.mark.parametrize("filename", KM1_FILES)
def test_net_outflows_equal_outflows_minus_inflows(filename):
    table = load_group_table(filename)
    derived = table.loc["cash_outflows"] - table.loc["cash_inflows"]
    # Three rounded figures can differ by up to 0.15.
    assert ((derived - table.loc["net_outflows"]).abs() <= 0.15 + 1e-9).all()


def test_entity_lcr_matches_its_components():
    for row in load_entity_table().itertuples():
        result = check_ratio(row.hqla, row.net_outflows, row.lcr, amount_step=1, ratio_step=1)
        assert result.consistent, f"{row.entity_id} on {row.reporting_date}: {result}"


def test_two_pillar3_reports_agree_on_the_shared_quarter():
    newer, older = (load_group_table(name) for name in KM1_FILES)
    shared = newer.columns.intersection(older.columns)
    assert list(shared) == ["2025-06-30"]
    pd.testing.assert_frame_equal(newer[shared], older[shared])


def test_interim_report_agrees_with_pillar3():
    interim = load_group_table(INTERIM_GROUP_FILE)
    pillar3 = load_group_table(KM1_FILES[0]).loc[interim.index, interim.columns]
    # US$ millions against US$ billions shown to one decimal place.
    assert ((interim - pillar3).abs() <= 0.05 + 1e-9).all().all()


def test_nine_consecutive_quarters_are_covered():
    dates = {date for name in KM1_FILES for date in load_group_table(name).columns}
    expected = pd.date_range("2024-06-30", "2026-06-30", freq="QE").strftime("%Y-%m-%d")
    assert sorted(dates) == list(expected)


def test_no_value_is_missing_or_non_positive():
    for name in (*KM1_FILES, INTERIM_GROUP_FILE):
        table = load_group_table(name)
        assert table.notna().all().all()
        assert (table > 0).all().all()
    figures = load_entity_table()[["lcr", "hqla", "net_outflows", "nsfr"]]
    assert figures.notna().all().all()
    assert (figures > 0).all().all()


def test_each_entity_appears_once_per_date():
    table = load_entity_table()
    assert not table.duplicated(["entity_id", "reporting_date"]).any()
    assert (table.groupby("reporting_date").size() == 10).all()


def test_every_entity_and_metric_is_documented():
    entities = load_reference("entities").set_index("entity_id")
    used = set(load_entity_table()["entity_id"])
    assert used == set(entities.index[entities["level"] == "entity"])

    metrics = set(load_reference("metrics")["metric_id"])
    for name in (*KM1_FILES, INTERIM_GROUP_FILE):
        assert set(load_group_table(name).index) <= metrics


def test_every_raw_file_has_a_source():
    sources = load_reference("sources")
    assert set(sources["raw_file"]) == {path.name for path in RAW_DIR.glob("*.csv")}
    assert sources["url"].str.startswith("https://").all()
    assert (sources["page"] != "").all()
