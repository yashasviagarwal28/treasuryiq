"""Tests for extraction, the database build and the schema's own protections."""

import sqlite3

import pandas as pd
import pytest

from treasuryiq import pipeline
from treasuryiq.database import connect_read_only
from treasuryiq.extract import extract_observations, tidy_group
from treasuryiq.source_data import load_reference
from treasuryiq.validation import DataValidationError


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "test.db"
    pipeline.run_pipeline(path)
    return path


def query(path, sql, parameters=()):
    with connect_read_only(path) as connection:
        return connection.execute(sql, parameters).fetchall()


def test_every_published_number_is_stored(db_path):
    # 160 from two Pillar 3 tables, 22 from the group table, 80 from the entity table.
    assert query(db_path, "SELECT COUNT(*) FROM observations") == [(262,)]


def test_view_has_one_value_per_entity_metric_and_date(db_path):
    # 16 group metrics over 9 quarters, plus 80 entity figures.
    assert query(db_path, "SELECT COUNT(*) FROM current_observations") == [(224,)]


def test_view_prefers_the_newer_report(db_path):
    sql = """
        SELECT source_id FROM current_observations
        WHERE entity_id = 'group' AND metric_id = 'lcr' AND reporting_date = ?
    """
    assert query(db_path, sql, ("2025-06-30",)) == [("pillar3_2026q2",)]
    assert query(db_path, sql, ("2025-03-31",)) == [("pillar3_2025q2",)]


def test_millions_are_converted_to_billions(db_path):
    sql = """
        SELECT value, unit, page FROM observations
        WHERE metric_id = 'hqla' AND reporting_date = '2026-06-30'
          AND source_id = 'interim_2026_group'
    """
    [(value, unit, page)] = query(db_path, sql)
    assert value == pytest.approx(713.669)
    assert (unit, page) == ("usd_bn", "6")


def test_unreadable_value_becomes_missing():
    source = load_reference("sources").to_dict("records")[2]
    raw = pd.DataFrame({"metric_id": ["lcr"], "unit": ["pct"], "2026-06-30": ["n/a"]})
    assert tidy_group(raw, source)["value"].isna().all()


def test_unknown_unit_is_rejected():
    source = load_reference("sources").to_dict("records")[2]
    raw = pd.DataFrame({"metric_id": ["hqla"], "unit": ["gbp_bn"], "2026-06-30": ["1"]})
    with pytest.raises(ValueError, match="unknown unit"):
        tidy_group(raw, source)


def test_rebuild_gives_the_same_result(db_path):
    sql = "SELECT * FROM observations ORDER BY 1, 2, 3, 7"
    before = query(db_path, sql)
    pipeline.run_pipeline(db_path)
    assert query(db_path, sql) == before


def test_failed_build_keeps_the_previous_database(db_path, monkeypatch):
    broken = extract_observations()
    broken.loc[0, "value"] = float("nan")
    monkeypatch.setattr(pipeline, "extract_observations", lambda: broken)
    with pytest.raises(DataValidationError):
        pipeline.run_pipeline(db_path)
    assert query(db_path, "SELECT COUNT(*) FROM observations") == [(262,)]


def test_read_only_connection_cannot_write(db_path):
    with connect_read_only(db_path) as connection:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            connection.execute("DELETE FROM observations")


def test_missing_database_gives_a_helpful_message(tmp_path):
    with pytest.raises(FileNotFoundError, match="build_database"):
        with connect_read_only(tmp_path / "none.db"):
            pass


@pytest.mark.parametrize(
    ("entity", "value"),
    [("group", -1.0), ("unknown_bank", 100.0), ("group", "not a number")],
)
def test_schema_rejects_bad_rows(db_path, entity, value):
    connection = sqlite3.connect(db_path)
    connection.execute("PRAGMA foreign_keys = ON")
    row = (entity, "lcr", "2030-03-31", value, "pct", 1.0, "pillar3_2026q2", "4", "t", "")
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("INSERT INTO observations VALUES (?,?,?,?,?,?,?,?,?,?)", row)
    connection.close()
