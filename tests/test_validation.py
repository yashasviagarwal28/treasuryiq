"""Each test breaks the real data in one way and expects the right rule to notice."""

import pytest

from treasuryiq.extract import extract_observations
from treasuryiq.source_data import load_reference
from treasuryiq.validation import DataValidationError, validate


@pytest.fixture
def data():
    return extract_observations()


def run(data):
    return validate(data, load_reference("metrics"), load_reference("entities"))


def failed_checks(data):
    return {result.check_id for result in run(data) if not result.passed}


def test_real_data_passes_every_rule(data):
    assert failed_checks(data) == set()


@pytest.mark.parametrize(
    ("column", "bad_value", "check_id"),
    [
        ("value", float("nan"), "value_present"),
        ("value", 0.0, "value_positive"),
        ("value", -5.0, "value_positive"),
        ("metric_id", "made_up_metric", "metric_known"),
        ("entity_id", "made_up_bank", "entity_known"),
        ("unit", "pct", "unit_matches"),
        ("reporting_date", "2026-05-31", "date_quarter_end"),
        ("reporting_date", "2026-02-30", "date_quarter_end"),
        ("reporting_date", "not a date", "date_quarter_end"),
        ("page", "", "source_recorded"),
    ],
)
def test_bad_field_stops_the_build(data, column, bad_value, check_id):
    row = data.index[data["metric_id"] == "hqla"][0]
    data.loc[row, column] = bad_value
    with pytest.raises(DataValidationError) as caught:
        run(data)
    assert check_id in {result.check_id for result in caught.value.results}


def test_implausible_ratio_stops_the_build(data):
    data.loc[data.index[data["metric_id"] == "lcr"][0], "value"] = 13_400
    with pytest.raises(DataValidationError, match="ratio_plausible"):
        run(data)


def test_duplicate_stops_the_build(data):
    data.loc[len(data)] = data.loc[0]
    with pytest.raises(DataValidationError, match="key_unique"):
        run(data)


def test_error_message_names_the_bad_record(data):
    row = data.index[(data["entity_id"] == "hang_seng") & (data["metric_id"] == "lcr")][0]
    data.loc[row, "value"] = float("nan")
    with pytest.raises(DataValidationError, match="hang_seng lcr"):
        run(data)


def _change(data, metric, amount):
    """Shift one group figure in the newest Pillar 3 report."""
    row = data.index[
        (data["source_id"] == "pillar3_2026q2")
        & (data["reporting_date"] == "2026-06-30")
        & (data["metric_id"] == metric)
    ]
    data.loc[row, "value"] += amount
    return data


def test_wrong_ratio_is_a_warning(data):
    assert "ratio_reconciles" in failed_checks(_change(data, "nsfr", 5))


def test_broken_net_outflows_is_a_warning(data):
    assert failed_checks(_change(data, "cash_inflows", 3)) == {"net_outflows_reconcile"}


def test_disagreeing_reports_are_a_warning(data):
    assert failed_checks(_change(data, "leverage_ratio", 0.5)) == {"sources_agree"}
