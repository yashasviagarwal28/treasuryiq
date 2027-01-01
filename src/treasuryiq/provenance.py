"""Queries that show where each number came from and whether it passed its checks."""

import sqlite3

import pandas as pd


def load_quality_checks(connection: sqlite3.Connection) -> pd.DataFrame:
    """Return the result of every validation rule from the latest build."""
    return pd.read_sql_query(
        """
        SELECT description, severity, records_checked, failure_count, details
        FROM quality_checks
        ORDER BY severity, check_id
        """,
        connection,
    )


def load_figures_with_sources(connection: sqlite3.Connection) -> pd.DataFrame:
    """Return every current figure with the report, page and link it came from."""
    return pd.read_sql_query(
        """
        SELECT e.name AS entity, m.name AS metric, o.reporting_date, o.value, o.unit,
               s.title AS report, o.page, s.url
        FROM current_observations AS o
        JOIN entities AS e USING (entity_id)
        JOIN metrics AS m USING (metric_id)
        JOIN sources AS s USING (source_id)
        ORDER BY e.level DESC, e.name, m.name, o.reporting_date DESC
        """,
        connection,
    )


def load_metric_definitions(connection: sqlite3.Connection) -> pd.DataFrame:
    """Return the plain-language definition of every metric."""
    return pd.read_sql_query(
        "SELECT name, definition, averaging FROM metrics ORDER BY category, name", connection
    )
