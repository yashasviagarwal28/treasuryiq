"""Write the two-page executive report to reports/executive_report.pdf.

Run after the database is built:  python scripts/build_report.py
"""

from treasuryiq.analytics import load_entity_changes, load_group_history
from treasuryiq.database import connect_read_only
from treasuryiq.report import build_findings, write_report
from treasuryiq.source_data import PROJECT_ROOT
from treasuryiq.stress import load_scenarios

OUTPUT = PROJECT_ROOT / "reports" / "executive_report.pdf"


def main() -> None:
    with connect_read_only() as connection:
        findings = build_findings(
            load_group_history(connection), load_entity_changes(connection), load_scenarios()
        )
    OUTPUT.parent.mkdir(exist_ok=True)
    write_report(OUTPUT, findings)
    print(f"Report: {OUTPUT}")


if __name__ == "__main__":
    main()
