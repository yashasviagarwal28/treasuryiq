"""Print a reconciliation of the transcribed data. Exits with 1 if a check fails.

Run from the project root:  python scripts/verify_source_data.py
"""

import sys

from treasuryiq.reconcile import RATIO_COMPONENTS, check_ratio
from treasuryiq.source_data import KM1_FILES, load_entity_table, load_group_table


def main() -> int:
    failures = 0
    checks = 0
    print(f"{'scope':<16}{'date':<12}{'ratio':<21}{'published':>10}{'recomputed':>12}  result")

    def report(scope: str, date: str, ratio: str, result) -> None:
        nonlocal failures, checks
        checks += 1
        failures += not result.consistent
        status = "ok" if result.consistent else "FAIL"
        print(
            f"{scope:<16}{date:<12}{ratio:<21}{result.published:>10.1f}"
            f"{result.recomputed:>12.2f}  {status}"
        )

    for filename in KM1_FILES:
        table = load_group_table(filename)
        for date in table.columns:
            for ratio, (top, bottom) in RATIO_COMPONENTS.items():
                result = check_ratio(
                    table.at[top, date],
                    table.at[bottom, date],
                    table.at[ratio, date],
                    amount_step=0.1,
                    ratio_step=1 if ratio in ("lcr", "nsfr") else 0.1,
                )
                report("group", date, ratio, result)

    for row in load_entity_table().itertuples():
        result = check_ratio(row.hqla, row.net_outflows, row.lcr, amount_step=1, ratio_step=1)
        report(row.entity_id, row.reporting_date, "lcr", result)

    print(f"\n{checks - failures} of {checks} ratios agree with their components.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
