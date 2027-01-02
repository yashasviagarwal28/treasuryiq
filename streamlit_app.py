"""TreasuryIQ dashboard.  Run with:  streamlit run streamlit_app.py

This file only arranges the page. Every number comes from the treasuryiq package, so
the dashboard, the scripts and the tests all use the same calculations.
"""

from io import BytesIO

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from treasuryiq import charts
from treasuryiq.analytics import (
    COMPARABLE_FROM,
    compare_periods,
    explain_lcr,
    load_entity_changes,
    load_group_history,
)
from treasuryiq.database import DEFAULT_DB_PATH, connect_read_only
from treasuryiq.pipeline import run_pipeline
from treasuryiq.provenance import (
    load_figures_with_sources,
    load_metric_definitions,
    load_quality_checks,
)
from treasuryiq.report import build_findings, write_report
from treasuryiq.stress import (
    Scenario,
    hqla_reduction_to_minimum,
    load_scenarios,
    outflow_increase_to_minimum,
    run_scenario,
    run_scenarios,
    sensitivity_grid,
    stress_entity_lcr,
)

MAX_OUTFLOW_INCREASE = 60
MAX_HQLA_REDUCTION = 40
CUSTOM = "Custom"

# metric, label, unit, whether a rise is good (None means neither)
KPIS = [
    ("lcr", "LCR", "pct", True),
    ("nsfr", "NSFR", "pct", True),
    ("surplus", "Liquidity surplus", "usd_bn", True),
    ("hqla", "Liquid assets (HQLA)", "usd_bn", True),
    ("net_outflows", "Net cash outflows", "usd_bn", False),
    ("cet1_ratio", "CET1 ratio", "pct", True),
]


@st.cache_resource(show_spinner="Preparing the data")
def load_data() -> dict[str, pd.DataFrame]:
    """Rebuild the database once when the app starts, then keep the results in memory."""
    run_pipeline()
    with connect_read_only(DEFAULT_DB_PATH) as connection:
        return {
            "history": load_group_history(connection),
            "entities": load_entity_changes(connection),
            "checks": load_quality_checks(connection),
            "figures": load_figures_with_sources(connection),
            "definitions": load_metric_definitions(connection),
        }


@st.cache_data(show_spinner=False)
def report_pdf() -> bytes:
    data = load_data()
    stream = BytesIO()
    write_report(stream, build_findings(data["history"], data["entities"], load_scenarios()))
    return stream.getvalue()


def month(date: str) -> str:
    return f"{pd.Timestamp(date):%b %Y}"


def show(figure: go.Figure, key: str) -> None:
    """Show a chart with its title as page text, which wraps on a phone."""
    st.markdown(f"##### {figure.layout.meta['title']}")
    st.caption(figure.layout.meta["subtitle"])
    room_for_labels = 50 if figure.layout.legend.orientation or figure.layout.annotations else 20
    figure.update_layout(
        title=None,
        margin_t=room_for_labels,
        height=figure.layout.height - figure.layout.margin.t + room_for_labels,
    )
    st.plotly_chart(figure, width="stretch", theme=None, key=key, config={"displayModeBar": False})


def overview(history: pd.DataFrame) -> None:
    dates = list(history.index)
    left, right, _ = st.columns([1, 1, 2])
    end = right.selectbox("To", dates[:0:-1], format_func=month, key="period_end")
    earlier = dates[: dates.index(end)]
    default = earlier.index(COMPARABLE_FROM) if COMPARABLE_FROM in earlier else 0
    start = left.selectbox("From", earlier, index=default, format_func=month, key="period_start")

    if start < COMPARABLE_FROM:
        st.warning(
            "This period includes quarters affected by a change in HSBC's method in 2024. "
            "HSBC says that change was the main reason its ratios rose up to June 2025."
        )

    change = compare_periods(history, start, end)
    columns = st.columns(3) + st.columns(3)
    for column, (metric, label, unit, rise_is_good) in zip(columns, KPIS, strict=True):
        row = change.loc[metric]
        if unit == "pct":
            digits = 1 if metric == "cet1_ratio" else 0
            value, delta = f"{row['end']:.{digits}f}%", f"{row['change']:+.{digits}f} points"
        else:
            value, delta = f"${row['end']:,.1f}bn", f"{row['percent_change']:+.1f}%"
        column.metric(
            label,
            value,
            delta,
            delta_color="normal" if rise_is_good else "inverse",
            border=True,
        )
    st.caption(
        f"{month(end)} compared with {month(start)}. LCR, NSFR and the amounts behind them are "
        "averages, not the position on one day. Green means a stronger position."
    )

    effects = explain_lcr(history, start, end)
    show(charts.lcr_drivers(effects, start, end), "drivers")
    st.caption(
        "This shows which figure moved the ratio, not why that figure changed. The published "
        "reports used here do not explain the reasons."
    )


def trends(history: pd.DataFrame) -> None:
    show(charts.ratio_trend(history), "ratio_trend")
    st.markdown(
        "**LCR** asks whether ready cash would cover a severe 30-day stress. **NSFR** asks "
        "whether long-term assets are funded by money likely to stay for a year."
    )
    show(charts.buffer_and_need(history), "buffer")
    st.markdown(
        "The gap between the lines is the **liquidity surplus**. Both lines rose, but net "
        "outflows rose by a larger percentage, which is why LCR fell."
    )
    with st.expander("See the numbers"):
        columns = ["lcr", "nsfr", "hqla", "net_outflows", "surplus"]
        table = history[columns].rename(
            columns={
                "lcr": "LCR (%)",
                "nsfr": "NSFR (%)",
                "hqla": "Liquid assets (bn)",
                "net_outflows": "Net outflows (bn)",
                "surplus": "Surplus (bn)",
            }
        )
        table.index = [month(date) for date in table.index]
        st.dataframe(table.style.format("{:,.1f}"), width="stretch")


def _apply_preset(scenarios: dict[str, Scenario]) -> None:
    chosen = scenarios.get(st.session_state.preset)
    if chosen:
        st.session_state.outflow = int(chosen.outflow_increase_pct)
        st.session_state.hqla = int(chosen.hqla_reduction_pct)


def _mark_custom() -> None:
    st.session_state.preset = CUSTOM


def stress_test(history: pd.DataFrame) -> Scenario:
    latest = history.iloc[-1]
    hqla, net_outflows = latest["hqla"], latest["net_outflows"]
    scenarios = load_scenarios()
    by_name = {scenario.name: scenario for scenario in scenarios}

    st.info(
        "**Hypothetical.** These are invented shocks in a simplified model. They are not a "
        "forecast, a regulatory calculation or an HSBC model. The published LCR already assumes "
        "a 30-day stress, so these shocks come on top of it."
    )

    st.session_state.setdefault("preset", "Mild combined")
    st.session_state.setdefault("outflow", int(by_name["Mild combined"].outflow_increase_pct))
    st.session_state.setdefault("hqla", int(by_name["Mild combined"].hqla_reduction_pct))

    controls = st.columns(3)
    controls[0].selectbox(
        "Start from", [*by_name, CUSTOM], key="preset", on_change=_apply_preset, args=(by_name,)
    )
    outflow = controls[1].slider(
        "Net outflows rise by",
        0,
        MAX_OUTFLOW_INCREASE,
        format="%d%%",
        key="outflow",
        on_change=_mark_custom,
        help="More deposits leave, or expected repayments do not arrive.",
    )
    reduction = controls[2].slider(
        "Liquid assets fall by",
        0,
        MAX_HQLA_REDUCTION,
        format="%d%%",
        key="hqla",
        on_change=_mark_custom,
        help="Bond prices fall, or assets stop counting as high quality.",
    )

    yours = Scenario("yours", "Your scenario", outflow, reduction)
    before = run_scenario(hqla, net_outflows, scenarios[0])
    after = run_scenario(hqla, net_outflows, yours)
    headroom = outflow_increase_to_minimum(after.hqla, after.net_outflows)

    results = st.columns(3)
    results[0].metric(
        "LCR after stress",
        f"{after.lcr:.1f}%",
        f"{after.lcr - before.lcr:+.1f} points",
        border=True,
    )
    results[1].metric(
        "Surplus" if after.surplus >= 0 else "Shortfall",
        f"${abs(after.surplus):,.1f}bn",
        f"{after.surplus - before.surplus:+,.1f}bn",
        border=True,
    )
    results[2].metric(
        "Room left before 100%",
        f"{headroom:.1f}%" if headroom >= 0 else "None",
        "further rise in net outflows" if headroom >= 0 else "already below 100%",
        delta_color="off",
        delta_arrow="off",
        border=True,
    )
    st.caption(
        f"Starting point: Group figures at {month(latest.name)}. Changing one thing at a time, "
        f"LCR reaches 100% if net outflows rise "
        f"{outflow_increase_to_minimum(hqla, net_outflows):.1f}% or liquid assets fall "
        f"{hqla_reduction_to_minimum(hqla, net_outflows):.1f}%. Below 100% does not mean a bank "
        "fails: the buffer exists to be used in a stress."
    )

    steps = range(MAX_OUTFLOW_INCREASE + 1)
    curve = sensitivity_grid(hqla, net_outflows, steps, [reduction]).loc[reduction]
    show(charts.sensitivity_line(curve, outflow, reduction), "sensitivity_line")

    compared = scenarios if st.session_state.preset != CUSTOM else [*scenarios, yours]
    show(charts.scenario_lcr(run_scenarios(hqla, net_outflows, compared)), "scenarios")

    grid = sensitivity_grid(
        hqla, net_outflows, range(0, 51, 10), range(0, MAX_HQLA_REDUCTION + 1, 5)
    )
    show(charts.sensitivity_heatmap(grid), "heatmap")
    return yours


def entity_view(entities: pd.DataFrame, scenario: Scenario) -> None:
    show(charts.entity_change(entities), "entities")
    start, end = month(entities.attrs["start"]), month(entities.attrs["end"])
    stressed = (
        f"Hypothetical LCR: outflows +{scenario.outflow_increase_pct:g}%, "
        f"assets -{scenario.hqla_reduction_pct:g}%"
    )
    table = pd.DataFrame(
        {
            f"LCR {start}": entities["lcr_start"],
            f"LCR {end}": entities["lcr_end"],
            stressed: stress_entity_lcr(entities["lcr_end"], scenario),
            f"NSFR {start}": entities["nsfr_start"],
            f"NSFR {end}": entities["nsfr_end"],
        }
    ).rename_axis("Entity")
    percentages = table.style.format("{:.0f}%").format("{:.1f}%", subset=[stressed])
    st.dataframe(percentages, width="stretch")
    with st.expander("Full legal names"):
        st.dataframe(
            entities[["legal_name"]].rename(columns={"legal_name": "Legal name"}), width="stretch"
        )
    st.caption(
        "The hypothetical column uses the shocks set on the Stress test tab. It applies the same "
        "shock to every entity, which ignores how different their customers and markets are."
    )
    st.markdown(
        "**Why entities do not add up to the Group.** Cash in one country cannot always be moved "
        "to another, so HSBC leaves out liquidity that is not freely transferable before it "
        "calculates the Group ratio."
    )


def data_and_method(checks: pd.DataFrame, figures: pd.DataFrame, definitions: pd.DataFrame) -> None:
    passed = int((checks["failure_count"] == 0).sum())
    columns = st.columns(3)
    columns[0].metric("Data quality rules passed", f"{passed} of {len(checks)}", border=True)
    columns[1].metric("Published figures", f"{len(figures)}", border=True)
    columns[2].metric(
        "Figures with a page reference", f"{(figures['page'] != '').sum()}", border=True
    )

    st.subheader("Data quality")
    quality = pd.DataFrame(
        {
            "Result": checks["failure_count"].map(lambda n: "Passed" if n == 0 else "Review"),
            "Rule": checks["description"],
            "If it fails": checks["severity"].map(
                {"error": "Build stops", "warning": "Recorded for review"}
            ),
            "Checked": checks["records_checked"],
            "Failed": checks["failure_count"],
        }
    )
    st.dataframe(quality, hide_index=True, width="stretch")

    st.subheader("Find the source of any figure")
    left, right = st.columns(2)
    entity = left.selectbox("Entity", figures["entity"].unique(), key="source_entity")
    of_entity = figures[figures["entity"] == entity]
    metric = right.selectbox("Metric", of_entity["metric"].unique(), key="source_metric")
    st.dataframe(
        of_entity.loc[
            of_entity["metric"] == metric,
            ["reporting_date", "value", "unit", "report", "page", "url"],
        ],
        hide_index=True,
        width="stretch",
        column_config={
            "reporting_date": "Date",
            "value": st.column_config.NumberColumn("Value", format="%.1f"),
            "unit": "Unit",
            "report": "Report",
            "page": "Page",
            "url": st.column_config.LinkColumn("Link", display_text="Open report"),
        },
    )
    st.caption("usd_bn is US dollars in billions. pct is percent. Pages are as printed.")

    st.subheader("What each metric means")
    st.dataframe(
        definitions.rename(
            columns={"name": "Metric", "definition": "Meaning", "averaging": "Measured as"}
        ),
        hide_index=True,
        width="stretch",
    )

    st.subheader("Method and limits")
    st.markdown(
        "- Figures are transcribed from public reports and checked against each other.\n"
        "- LCR drivers are split by averaging both orders of change, so nothing is left over.\n"
        "- Stress tests apply two even shocks at once. There is no timing and no response from "
        "the bank.\n"
        "- Scenarios are round numbers. They are not based on a past crisis and carry no "
        "probability."
    )


def main() -> None:
    st.set_page_config(page_title="TreasuryIQ", page_icon=":material/water_drop:", layout="wide")
    st.title("TreasuryIQ")
    st.markdown(
        "Bank liquidity analytics using HSBC's public reports. "
        "Student project, not affiliated with or endorsed by HSBC."
    )
    data = load_data()
    st.download_button(
        "Download the two-page report",
        report_pdf(),
        file_name="treasuryiq_report.pdf",
        mime="application/pdf",
        icon=":material/download:",
    )
    tabs = st.tabs(["Overview", "Trends", "Stress test", "Entities", "Data and method"])
    with tabs[0]:
        overview(data["history"])
    with tabs[1]:
        trends(data["history"])
    with tabs[2]:
        scenario = stress_test(data["history"])
    with tabs[3]:
        entity_view(data["entities"], scenario)
    with tabs[4]:
        data_and_method(data["checks"], data["figures"], data["definitions"])


main()
