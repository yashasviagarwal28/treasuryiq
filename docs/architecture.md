# Architecture

```mermaid
flowchart LR
    A[HSBC public reports] -->|transcribed| B[data/raw CSV files]
    R[data/reference<br/>sources, metrics, entities] --> C
    B --> C[Extract and standardise]
    C --> D{Validate}
    D -->|pass| E[(SQLite)]
    D -->|issues| Q[Data quality log]
    E --> F[Historical analytics]
    E --> G[Stress engine]
    S[Hypothetical scenarios] --> G
    F --> H[Streamlit dashboard]
    G --> H
    Q --> H
    F --> I[Executive report PDF]
    G --> I
```

Built so far: every box in the diagram.

## Design decisions

| Decision | Reason | Trade-off |
|---|---|---|
| Transcribe tables into CSV rather than parse the PDF | There are four small tables. A CSV in the published layout is easy to check by eye | Each new report needs manual entry |
| Keep raw files in their published layout | A reviewer can compare them with the PDF line by line | Code must reshape them |
| Derive the allowed error from rounding | A fixed tolerance would be too loose for the Group or too strict for small entities | Slightly more code than one constant |
| Keep scenarios in their own CSV and out of the database | Hypothetical numbers must never be mistaken for published ones | Results are recalculated each time, which is instant |
| Two severities of data check | A missing value is a mistake. Two reports disagreeing may be a genuine restatement, so a person should decide | Someone must read the warnings |
| Keep both values when two reports print the same figure, and choose in a view | Nothing is lost, and the choice is visible in SQL | Queries must use the view, not the table |
| Build in a temporary file, then swap it in | A failed build cannot damage the working database | None at this size |
| Readers open the database read-only | The dashboard cannot change published figures | None |
| Keep calculations in `analytics.py` and drawing in `charts.py` | Each can be tested alone, and the dashboard and report can share both | Two files to follow |
| Test that chart titles are true | Titles state findings, which new data could make false | Titles need review each period |
| Scenarios are data, not code | Anyone can add one without touching the engine, and every shock is validated when loaded | None |
| The dashboard only arranges the page | Every number comes from the tested package, so the app and the scripts cannot disagree | None |
| Rebuild the database when the app starts | A deployed app always matches the CSV files in the repository | Start-up takes about a second longer |
| No text boxes or file uploads | Visitors can only use menus and sliders with fixed limits, which leaves little to attack | Less flexible |
| The report's wording follows the data | "Rose" and "fell" are chosen by the code, so they cannot contradict the numbers | Sentences are less varied |
| The report PDF is committed | Readers can open it on GitHub without running anything | It must be rebuilt when data changes, which a test enforces |
| SQLite | No server, one file, ordinary SQL | Not suited to many simultaneous writers |
| Rebuild the database from CSV each time | The CSV files stay the only source of truth | None at this size |
