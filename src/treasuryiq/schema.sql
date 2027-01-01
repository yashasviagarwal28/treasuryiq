-- STRICT makes SQLite enforce column types, which it does not do by default.

CREATE TABLE sources (
    source_id   TEXT PRIMARY KEY,
    raw_file    TEXT NOT NULL UNIQUE,
    title       TEXT NOT NULL,
    publisher   TEXT NOT NULL,
    url         TEXT NOT NULL CHECK (url LIKE 'https://%'),
    accessed_on TEXT NOT NULL,
    priority    INTEGER NOT NULL UNIQUE  -- 1 wins when two reports print the same figure
) STRICT;

CREATE TABLE metrics (
    metric_id  TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    category   TEXT NOT NULL CHECK (category IN ('liquidity', 'funding', 'capital')),
    kind       TEXT NOT NULL CHECK (kind IN ('amount', 'ratio')),
    averaging  TEXT NOT NULL,
    definition TEXT NOT NULL
) STRICT;

CREATE TABLE entities (
    entity_id  TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    short_name TEXT NOT NULL UNIQUE,  -- for charts, where the legal name will not fit
    level      TEXT NOT NULL CHECK (level IN ('group', 'entity')),
    lcr_basis  TEXT NOT NULL,
    nsfr_basis TEXT NOT NULL,
    scope_note TEXT NOT NULL
) STRICT;

-- One row per published number. Hypothetical figures never go in this table.
CREATE TABLE observations (
    entity_id      TEXT NOT NULL REFERENCES entities (entity_id),
    metric_id      TEXT NOT NULL REFERENCES metrics (metric_id),
    reporting_date TEXT NOT NULL CHECK (reporting_date LIKE '____-__-__'),
    value          REAL NOT NULL CHECK (value > 0),
    unit           TEXT NOT NULL CHECK (unit IN ('usd_bn', 'pct')),
    print_step     REAL NOT NULL CHECK (print_step > 0),
    source_id      TEXT NOT NULL REFERENCES sources (source_id),
    page           TEXT NOT NULL,
    table_ref      TEXT NOT NULL,
    row_ref        TEXT NOT NULL,
    PRIMARY KEY (entity_id, metric_id, reporting_date, source_id)
) STRICT;

CREATE TABLE quality_checks (
    check_id        TEXT PRIMARY KEY,
    description     TEXT NOT NULL,
    severity        TEXT NOT NULL CHECK (severity IN ('error', 'warning')),
    records_checked INTEGER NOT NULL,
    failure_count   INTEGER NOT NULL,
    details         TEXT NOT NULL
) STRICT;

-- One value per entity, metric and date, taken from the highest-priority report.
CREATE VIEW current_observations AS
SELECT entity_id, metric_id, reporting_date, value, unit, source_id, page, table_ref
FROM (
    SELECT o.*,
           ROW_NUMBER() OVER (
               PARTITION BY o.entity_id, o.metric_id, o.reporting_date
               ORDER BY s.priority
           ) AS choice
    FROM observations AS o
    JOIN sources AS s USING (source_id)
)
WHERE choice = 1;
