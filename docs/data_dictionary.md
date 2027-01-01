# Data dictionary

## Conventions

| Item | Rule |
|---|---|
| Currency | US dollars |
| `usd_bn`, `usd_m` | US$ billions, US$ millions. The loader converts millions to billions |
| `pct` | Percent, so `134` means 134% |
| Dates | Period end, `YYYY-MM-DD` |
| Pages | The number printed on the page |

## `data/raw`

| File | One row is | Columns |
|---|---|---|
| `pillar3_km1_2026q2.csv`, `pillar3_km1_2025q2.csv` | A metric | `row_ref` (row number in the published table), `metric_id`, `unit`, then one column per reporting date |
| `interim_group_2026h1.csv` | A metric | `page`, `table_ref`, `metric_id`, `unit`, then one column per reporting date |
| `interim_entity_liquidity_2026h1.csv` | An entity on a date | `entity_id`, `reporting_date`, `lcr` (pct), `hqla` (usd_bn), `net_outflows` (usd_bn), `nsfr` (pct) |

## `data/reference`

| File | One row is | Columns |
|---|---|---|
| `metrics.csv` | A metric | `metric_id`, `name`, `category`, `kind` (amount or ratio), `averaging`, `definition` |
| `entities.csv` | A reporting entity | `entity_id`, `name` (legal name), `short_name` (used in charts), `level` (group or entity), `lcr_basis`, `nsfr_basis`, `scope_note` |
| `sources.csv` | A raw file | `source_id`, `raw_file`, `title`, `publisher`, `page`, `table_ref`, `currency`, `amount_unit`, `url`, `accessed_on`, `priority` (1 wins when two reports print the same figure) |

## `data/scenarios/scenarios.csv`

Hypothetical shocks. None of these numbers was published by a bank.

| Column | Meaning |
|---|---|
| `scenario_id`, `name`, `description` | Identification. `scenario_id` must be unique |
| `outflow_increase_pct` | Rise in net cash outflows, in percent. Zero or more |
| `hqla_reduction_pct` | Fall in liquid assets, in percent. Between 0 and 100 |

## Database: `data/treasuryiq.db`

Built by `python scripts/build_database.py` and not committed. The schema is in `src/treasuryiq/schema.sql`.

| Object | One row is |
|---|---|
| `sources`, `metrics`, `entities` | The reference tables above |
| `observations` | One published number from one report |
| `current_observations` (view) | One number per entity, metric and date, from the highest-priority report. **Use this for analysis** |
| `quality_checks` | The result of one validation rule |

Columns of `observations`:

| Column | Meaning |
|---|---|
| `entity_id`, `metric_id`, `source_id` | Links to the reference tables |
| `reporting_date` | Quarter-end |
| `value`, `unit` | The number, in `usd_bn` or `pct` |
| `print_step` | Smallest step the report printed, in the same unit. `0.1` means one decimal place |
| `page`, `table_ref`, `row_ref` | Where to find the number. `row_ref` is empty when the table has no row numbers |

## Validation rules

| Rule | Severity | Checks that |
|---|---|---|
| `value_present` | error | Every value is a number |
| `value_positive` | error | Every value is above zero |
| `ratio_plausible` | error | No ratio exceeds 1,000% |
| `metric_known`, `entity_known` | error | Identifiers exist in the reference tables |
| `unit_matches` | error | Ratios are percent and amounts are US$ billions |
| `date_quarter_end` | error | Dates are real quarter-ends |
| `key_unique` | error | No number is recorded twice |
| `source_recorded` | error | Every number has a page reference |
| `ratio_reconciles` | warning | Ratios agree with their components, allowing for rounding |
| `net_outflows_reconcile` | warning | Net outflows equal outflows minus inflows |
| `sources_agree` | warning | Figures printed in two reports match |

## Adding a reporting period

1. Add a raw CSV in the layout of the published table.
2. Add a row to `sources.csv` with a unique `priority`.
3. Add a Pillar 3 file name to `KM1_FILES` in `source_data.py`, or the entity file name to `INTERIM_ENTITY_FILE`.
4. Update the expected dates and counts in the tests.
5. Run `pytest`, then compare the CSV with the PDF by eye.
