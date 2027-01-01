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
| `entities.csv` | A reporting entity | `entity_id`, `name`, `level` (group or entity), `lcr_basis`, `nsfr_basis`, `scope_note` |
| `sources.csv` | A raw file | `source_id`, `raw_file`, `title`, `publisher`, `page`, `table_ref`, `currency`, `amount_unit`, `url`, `accessed_on` |

## Adding a reporting period

1. Add a raw CSV in the layout of the published table.
2. Add a row to `sources.csv`.
3. Add the file name to `source_data.py`.
4. Run `pytest`, then compare the CSV with the PDF by eye.
