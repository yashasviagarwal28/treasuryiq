"""Run the hypothetical scenarios and write the charts to reports/stress.html.

Run after the database is built:  python scripts/run_stress_test.py
"""

from treasuryiq.analytics import load_entity_changes, load_group_history
from treasuryiq.charts import scenario_lcr, sensitivity_heatmap
from treasuryiq.database import connect_read_only
from treasuryiq.html_page import write_page
from treasuryiq.source_data import PROJECT_ROOT
from treasuryiq.stress import (
    hqla_reduction_to_minimum,
    load_scenarios,
    outflow_increase_to_minimum,
    run_scenarios,
    sensitivity_grid,
    stress_entity_lcr,
)

OUTPUT = PROJECT_ROOT / "reports" / "stress.html"
OUTFLOW_INCREASES = [0, 10, 20, 30, 40, 50]
HQLA_REDUCTIONS = [0, 5, 10, 15, 20, 25, 30]


def main() -> None:
    with connect_read_only() as connection:
        latest = load_group_history(connection).iloc[-1]
        entities = load_entity_changes(connection)

    hqla, net_outflows = latest["hqla"], latest["net_outflows"]
    scenarios = load_scenarios()
    results = run_scenarios(hqla, net_outflows, scenarios)

    print(f"HYPOTHETICAL scenarios applied to Group figures at {latest.name}\n")
    print(results.to_string(index=False, float_format="{:.1f}".format))

    print("\nWhat would bring the Group LCR to 100%, changing one thing at a time")
    print(f"Net outflows up by    {outflow_increase_to_minimum(hqla, net_outflows):.1f}%")
    print(f"Liquid assets down by {hqla_reduction_to_minimum(hqla, net_outflows):.1f}%")

    by_entity = entities[["lcr_end"]].rename(columns={"lcr_end": "published"}).astype(float)
    for scenario in scenarios[1:]:
        by_entity[scenario.name] = stress_entity_lcr(entities["lcr_end"], scenario)
    by_entity = by_entity.sort_values("published")
    print("\nThe same shocks applied to each entity's published LCR (%)")
    print(by_entity.to_string(float_format="{:.1f}".format))

    grid = sensitivity_grid(hqla, net_outflows, OUTFLOW_INCREASES, HQLA_REDUCTIONS)
    write_page(
        OUTPUT,
        title="Hypothetical stress tests",
        intro=(
            "Invented shocks applied to published figures. A simplified student model: not a "
            "regulatory calculation, not a forecast, and not affiliated with HSBC. The published "
            "LCR already assumes a 30-day stress, so these shocks come on top of it."
        ),
        figures=[scenario_lcr(results), sensitivity_heatmap(grid)],
        tables={
            "Scenario results": (results.set_index("scenario"), "{:,.1f}"),
            "Operating entities": (by_entity, "{:.1f}"),
        },
    )
    print(f"\nCharts: {OUTPUT}")


if __name__ == "__main__":
    main()
