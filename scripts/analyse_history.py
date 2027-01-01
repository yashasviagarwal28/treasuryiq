"""Print the historical findings and write the charts to reports/history.html.

Run after the database is built:  python scripts/analyse_history.py
"""

from treasuryiq.analytics import (
    COMPARABLE_FROM,
    attribute_ratio_change,
    compare_periods,
    explain_lcr,
    load_entity_changes,
    load_group_history,
)
from treasuryiq.charts import buffer_and_need, entity_change, lcr_drivers, ratio_trend
from treasuryiq.database import connect_read_only
from treasuryiq.source_data import PROJECT_ROOT

OUTPUT = PROJECT_ROOT / "reports" / "history.html"

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TreasuryIQ: historical analysis</title>
<style>
body {{ font-family: system-ui, sans-serif; max-width: 900px; margin: 2rem auto;
       padding: 0 1rem; color: #191919; }}
p {{ color: #666; line-height: 1.5; }}
.scroll {{ overflow-x: auto; }}
table {{ border-collapse: collapse; font-size: 13px; }}
th, td {{ padding: 6px 10px; border-bottom: 1px solid #e6e6e6; text-align: right; }}
</style>
</head>
<body>
<h1>Historical analysis</h1>
<p>Published HSBC figures only. Student project, not affiliated with HSBC.</p>
{charts}
<h2>Group figures</h2>
<div class="scroll">{group}</div>
<h2>Operating entities</h2>
<div class="scroll">{entities}</div>
</body>
</html>
"""


def main() -> None:
    with connect_read_only() as connection:
        history = load_group_history(connection)
        entities = load_entity_changes(connection)

    start, end = COMPARABLE_FROM, history.index[-1]
    print(f"Group, {start} to {end}\n")
    print(compare_periods(history, start, end).round(1).to_string(na_rep="-"))

    effects = explain_lcr(history, start, end)
    print("\nWhat moved the LCR (percentage points)")
    print(effects.round(1).to_string())
    print(f"Total            {effects.sum():.1f}")

    before, after = history.loc[start], history.loc[end]
    nsfr = attribute_ratio_change(
        before["available_stable_funding"],
        before["required_stable_funding"],
        after["available_stable_funding"],
        after["required_stable_funding"],
    )
    print("\nWhat moved the NSFR (percentage points)")
    print(f"Available stable funding  {nsfr.numerator_effect:+.1f}")
    print(f"Required stable funding   {nsfr.denominator_effect:+.1f}")
    print(f"Total                     {nsfr.change:+.1f}")

    print(f"\nEntities, {entities.attrs['start']} to {entities.attrs['end']} (%)")
    print(entities.to_string(float_format="{:.0f}".format))

    figures = [
        ratio_trend(history),
        buffer_and_need(history),
        lcr_drivers(effects, start, end),
        entity_change(entities),
    ]
    charts = "\n".join(
        # Plotly's script is embedded once, so the page works offline.
        figure.to_html(
            full_html=False, include_plotlyjs=index == 0, config={"displayModeBar": False}
        )
        for index, figure in enumerate(figures)
    )
    OUTPUT.parent.mkdir(exist_ok=True)
    page = PAGE.format(
        charts=charts,
        group=history.drop(columns="comparable").T.to_html(float_format="{:,.1f}".format),
        entities=entities.to_html(float_format="{:.0f}".format),
    )
    OUTPUT.write_text(page, encoding="utf-8")
    print(f"\nCharts: {OUTPUT}")


if __name__ == "__main__":
    main()
