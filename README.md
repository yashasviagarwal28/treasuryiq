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
| 3 | Historical analytics and charts | Done |
| 4 | Liquidity stress engine | Done |
| 5 | Streamlit dashboard | Done |
| 6 | Executive report (PDF) | Done |
| 7 | Screenshots and public deployment | Planned |

## Findings so far

Group figures, June 2025 to June 2026:

- **The buffer grew, but the need for cash grew faster.** Liquid assets rose 5.2% to US$713.7bn while net cash outflows rose 10.1% to US$534.5bn, so the published LCR fell from 140% to 134%.
- **Higher cash outflows were the largest driver.** They took about 19 points off the LCR. More liquid assets added 7 points and higher inflows added 6.
- **NSFR shows the same pattern.** Stable funding grew 5.8% but the requirement grew 9.4%, and the ratio fell from 145% to 140%.

Between December 2025 and June 2026, LCR fell at 6 of 10 operating entities. All ten stayed above 100%.

This describes what moved, not why. The documents used here do not explain the drivers.

## Hypothetical stress results

Invented shocks applied to the Group position at June 2026. **These are not forecasts.**

| Scenario | Net outflows | Liquid assets | LCR | Surplus (US$bn) |
|---|---|---|---|---|
| No extra stress | 0% | 0% | 133.5% | 179.2 |
| Another year like the last | +10% | 0% | 121.4% | 125.8 |
| Market shock | 0% | -20% | 106.8% | 36.5 |
| Mild combined | +10% | -5% | 115.3% | 90.1 |
| Moderate combined | +20% | -10% | 100.1% | 0.9 |
| Severe combined | +30% | -15% | 87.3% | -88.2 |

Changing one thing at a time, LCR reaches 100% if net outflows rise 33.5% or liquid assets fall 25.1%.

The published LCR already assumes a 30-day stress, so these shocks come on top of it. Read the [assumptions and limitations](docs/concepts.md#stress-testing) before using the numbers.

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

## Dashboard

| Tab | What it answers |
|---|---|
| Overview | How have the key figures changed between any two quarters, and what moved LCR? |
| Trends | What is the direction over nine quarters? |
| Stress test | What happens to LCR if more cash leaves and the buffer shrinks? |
| Entities | How do 10 operating entities compare? |
| Data and method | Did the data pass its checks, and where was each figure published? |

## Executive report

[Read the two-page report (PDF)](reports/executive_report.pdf). It covers the historical findings, hypothetical stress results, possible implications and limitations.

Every number and every "rose" or "fell" is worked out from the data. A test fails if the data changes and the report is not rebuilt.

## Run it

Requires Python 3.11 or later.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"

pytest                                  # run the tests
python scripts/verify_source_data.py    # print the reconciliation
python scripts/build_database.py        # validate the data and build the database
python scripts/analyse_history.py       # print findings, write reports/history.html
python scripts/run_stress_test.py       # run scenarios, write reports/stress.html
python scripts/build_report.py          # write reports/executive_report.pdf
```

Open the dashboard:

```bash
streamlit run streamlit_app.py
```

Or query the database directly:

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
streamlit_app.py  Dashboard
.streamlit/       Dashboard theme and security settings
data/raw/         Published tables, transcribed in their original layout
data/scenarios/   Hypothetical shocks, kept apart from published data
data/reference/   Sources, metric definitions, entity definitions
docs/             Concepts, architecture, data dictionary
reports/          Executive report
scripts/          Command-line entry points
src/treasuryiq/   Python package: extract, validate, load, analyse, stress, chart, report
tests/            Automated tests
```

## Limitations

- LCR and NSFR are published as averages, so they show a trend rather than the position on a given day.
- HSBC attributes the rise in both ratios between June 2024 and June 2025 mainly to a change in its consolidation process. See [Comparability](docs/concepts.md#comparability).
- Entity figures are printed in whole US$ billions, so small entities carry large rounding error.
- Entity NSFR and the leverage ratio are recorded without their components, so they cannot be recomputed here.
- The stress engine is deliberately simple. It has two shocks, no management response and no timing.

## License

Code is released under the [MIT License](LICENSE). Source documents belong to their publisher and are linked, not redistributed.
