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
    F --> I[Management report]
    G --> I
```

Milestone 1 covers the raw data, reference data, loading and integrity tests. The rest is planned.

## Design decisions

| Decision | Reason | Trade-off |
|---|---|---|
| Transcribe tables into CSV rather than parse the PDF | There are four small tables. A CSV in the published layout is easy to check by eye | Each new report needs manual entry |
| Keep raw files in their published layout | A reviewer can compare them with the PDF line by line | Code must reshape them |
| Derive the allowed error from rounding | A fixed tolerance would be too loose for the Group or too strict for small entities | Slightly more code than one constant |
| Store facts and scenarios separately | Hypothetical numbers must never be mistaken for published ones | One more table |
| SQLite | No server, one file, ordinary SQL | Not suited to many simultaneous writers |
| Rebuild the database from CSV each time | The CSV files stay the only source of truth | None at this size |
