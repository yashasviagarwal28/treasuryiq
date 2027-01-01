# TreasuryIQ

**Bank treasury liquidity analytics built on public disclosures.**

[Concepts](docs/concepts.md) | [Architecture](docs/architecture.md) | [Data dictionary](docs/data_dictionary.md)

A bank can be profitable and still fail if it runs out of cash. TreasuryIQ uses HSBC's published liquidity, funding and capital figures to ask two questions:

1. How has the liquidity buffer changed, and was it the buffer or the need for cash that moved?
2. In a hypothetical stress, how much would have to go wrong before the buffer no longer covers 30 days of outflows?

> **Independent student project.** Not affiliated with or endorsed by HSBC. It uses public documents only. Stress scenarios are hypothetical and simplified. They are not a regulatory calculation, a forecast, or a view on HSBC's financial health.

## Status

| Milestone | Scope | State |
|---|---|---|
| 1 | Verified source data, provenance, integrity tests | Done |
| 2 | ETL pipeline, validation rules, SQLite database | Done |
| 3 | Historical analytics | Planned |
| 4 | Liquidity stress engine | Planned |
| 5 | Streamlit dashboard | Planned |
| 6 | Management report | Planned |
| 7 | Screenshots and public deployment | Planned |

## The data

| Dataset | Coverage | Source |
|---|---|---|
| Group liquidity, funding and capital | 9 quarters, June 2024 to June 2026 | Pillar 3 Disclosures, Table 1, p. 4 |
| Group cross-check | December 2025 and June 2026 | Interim Report 2026 (Form 6-K), pp. 6, 70, 71, 72 |
| 10 operating entities | December 2025 and June 2026 | Interim Report 2026 (Form 6-K), p. 73 |

Links are in [`data/reference/sources.csv`](data/reference/sources.csv). Page numbers are the ones printed on the page, not the PDF viewer's count.

The figures were transcribed from the published tables, then tested:

- Every LCR, group NSFR and capital ratio is recomputed from its published components.
- Net outflows are checked against outflows minus inflows.
- The Interim Report is compared with Pillar 3, and the two Pillar 3 reports are compared on the quarter they share.

## Run it

Requires Python 3.11 or later.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"

pytest                                  # run the tests
python scripts/verify_source_data.py    # print the reconciliation
python scripts/build_database.py        # validate the data and build the database
```

Then query it:

```bash
sqlite3 -readonly data/treasuryiq.db "
  SELECT reporting_date, value FROM current_observations
  WHERE entity_id = 'group' AND metric_id = 'lcr' ORDER BY reporting_date;"
```

## Data quality

Every build runs 12 rules and stores the results in the database.

| Severity | Meaning | What happens |
|---|---|---|
| Error | The number is missing, invalid, duplicated or has no source | The build stops and the previous database is kept |
| Warning | Published figures disagree with each other | The build continues and the disagreement is recorded for a person to review |

## Layout

```text
data/raw/         Published tables, transcribed in their original layout
data/reference/   Sources, metric definitions, entity definitions
docs/             Concepts, architecture, data dictionary
scripts/          Command-line entry points
src/treasuryiq/   Python package: extract, validate, load
tests/            Automated tests
```

## Limitations

- LCR and NSFR are published as averages, so they show a trend rather than the position on a given day.
- HSBC attributes the rise in both ratios between June 2024 and June 2025 mainly to a change in its consolidation process. See [Comparability](docs/concepts.md#comparability).
- Entity figures are printed in whole US$ billions, so small entities carry large rounding error.
- Entity NSFR and the leverage ratio are recorded without their components, so they cannot be recomputed here.

## License

Code is released under the [MIT License](LICENSE). Source documents belong to their publisher and are linked, not redistributed.
