"""Fixtures shared by the test files."""

import pytest

from treasuryiq import pipeline
from treasuryiq.analytics import load_entity_changes, load_group_history
from treasuryiq.database import connect_read_only


@pytest.fixture(scope="session")
def built_db(tmp_path_factory):
    """A database built once from the real CSV files. Tests must not modify it."""
    path = tmp_path_factory.mktemp("db") / "treasuryiq.db"
    pipeline.run_pipeline(path)
    return path


@pytest.fixture
def history(built_db):
    with connect_read_only(built_db) as connection:
        return load_group_history(connection)


@pytest.fixture
def entities(built_db):
    with connect_read_only(built_db) as connection:
        return load_entity_changes(connection)
