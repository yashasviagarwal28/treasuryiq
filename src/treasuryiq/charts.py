"""Plotly charts. Each function takes data and returns a figure, and calculates nothing."""

import pandas as pd
import plotly.graph_objects as go

from treasuryiq.analytics import COMPARABLE_FROM

BLUE = "#257de0"
ORANGE = "#f47230"
RED = "#ec4647"
TEXT = "#191919"
MUTED = "#666666"
GRID = "#e6e6e6"
SURFACE = "#ffffff"
FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"


def _base(title: str, subtitle: str, height: int = 420) -> go.Figure:
    figure = go.Figure()
    figure.update_layout(
        # Kept as plain text so the dashboard can show the title outside the chart.
        meta={"title": title, "subtitle": subtitle},
        title={
            "text": f"<b>{title}</b><br><span style='font-size:13px;color:{MUTED}'>"
            f"{subtitle}</span>",
            "font": {"size": 18, "color": TEXT},
            "x": 0,
            "xref": "paper",
            "xanchor": "left",
            "y": 0.95,
            "yanchor": "top",
        },
        font={"family": FONT, "size": 13, "color": MUTED},
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        height=height,
        margin={"l": 56, "r": 140, "t": 90, "b": 48},
        hoverlabel={"bgcolor": SURFACE, "font": {"color": TEXT}},
        showlegend=False,
    )
    figure.update_xaxes(showgrid=False, linecolor=GRID, fixedrange=True)
    figure.update_yaxes(gridcolor=GRID, zeroline=False, fixedrange=True)
    return figure


def _quarters(dates: pd.Index) -> list[str]:
    return [f"{d:%b %Y}" for d in pd.to_datetime(dates)]


def _add_line(figure: go.Figure, x, y: pd.Series, name: str, color: str, form: str) -> None:
    """Draw a line that is named, with its latest value, at its right-hand end."""
    figure.add_scatter(
        x=x,
        y=y,
        name=name,
        mode="lines+markers",
        line={"color": color, "width": 2},
        marker={"size": 8, "color": color, "line": {"color": SURFACE, "width": 2}},
        hovertemplate=f"%{{y:{form}}}",
    )
    figure.add_annotation(
        x=x[-1],
        y=y.iloc[-1],
        text=f"<b>{name}</b> {y.iloc[-1]:{form}}",
        showarrow=False,
        xanchor="left",
        align="left",
        xshift=10,
        font={"color": TEXT},
    )


def _shade_not_comparable(figure: go.Figure, history: pd.DataFrame) -> None:
    """Grey out the quarters affected by HSBC's 2024 method change."""
    first_comparable = list(history.index).index(COMPARABLE_FROM)
    figure.add_vrect(
        x0=-0.3,
        x1=first_comparable - 0.5,
        fillcolor="#f3f3f3",
        line_width=0,
        layer="below",
        annotation_text="Affected by 2024 method change",
        annotation_position="bottom left",
        annotation_font={"size": 12, "color": MUTED},
    )


def ratio_trend(history: pd.DataFrame) -> go.Figure:
    """LCR and NSFR by quarter, against the usual 100% minimum."""
    figure = _base("Both liquidity ratios have eased since mid-2025", "Group LCR and NSFR, %")
    x = _quarters(history.index)
    _shade_not_comparable(figure, history)
    figure.add_hline(
        y=100,
        line={"color": MUTED, "width": 1.5, "dash": "6px,4px"},
        annotation_text="Usual minimum 100%",
        annotation_position="top right",
        annotation_font={"size": 12, "color": MUTED},
    )
    _add_line(figure, x, history["nsfr"], "NSFR", ORANGE, ".0f")
    _add_line(figure, x, history["lcr"], "LCR", BLUE, ".0f")
    figure.update_yaxes(range=[92, 150], ticksuffix="%")
    figure.update_layout(hovermode="x unified")
    return figure


def buffer_and_need(history: pd.DataFrame) -> go.Figure:
    """Liquid assets against net outflows. The gap between the lines is the surplus."""
    figure = _base(
        "The buffer grew, but the need for cash grew faster",
        "Group liquid assets and 30-day net cash outflows, US$ billions",
    )
    x = _quarters(history.index)
    _shade_not_comparable(figure, history)
    _add_line(figure, x, history["hqla"], "Liquid assets", BLUE, ",.1f")
    _add_line(figure, x, history["net_outflows"], "Net outflows", ORANGE, ",.1f")
    figure.update_yaxes(range=[400, 760])
    figure.update_layout(hovermode="x unified")
    return figure


def lcr_drivers(effects: pd.Series, start: str, end: str) -> go.Figure:
    """What pushed the LCR up or down, in percentage points."""
    first, last = _quarters(pd.Index([start, end]))
    total = effects.sum()
    largest = effects.abs().idxmax()
    figure = _base(
        f"{largest} had the largest effect on LCR",
        f"Effect on Group LCR, {first} to {last}, percentage points (total {total:+.1f})",
        height=320,
    )
    ordered = effects.iloc[::-1]
    figure.add_bar(
        x=ordered,
        y=ordered.index,
        orientation="h",
        width=0.4,
        marker={"color": [BLUE if v >= 0 else RED for v in ordered], "cornerradius": 4},
        text=[f"{value:+.1f}" for value in ordered],
        textposition="outside",
        textfont={"color": TEXT},
        cliponaxis=False,
        hovertemplate="%{y}: %{x:+.1f} points<extra></extra>",
    )
    reach = effects.abs().max() * 1.45
    figure.update_xaxes(
        range=[-reach, reach], zeroline=True, zerolinecolor=MUTED, showticklabels=False
    )
    figure.update_yaxes(showgrid=False, tickfont={"color": TEXT})
    figure.update_layout(margin={"l": 120, "r": 40})
    return figure


def entity_change(entities: pd.DataFrame) -> go.Figure:
    """Each entity's LCR at the two reporting dates, joined by a line."""
    first, last = _quarters(pd.Index([entities.attrs["start"], entities.attrs["end"]]))
    fell = int((entities["lcr_change"] < 0).sum())
    figure = _base(
        f"LCR fell at {fell} of {len(entities)} operating entities",
        f"LCR by entity, %, {first} to {last}. Local rules differ, so compare with care",
        height=520,
    )
    ordered = entities.iloc[::-1]
    names = list(ordered.index)
    for name, before, after in zip(names, ordered["lcr_start"], ordered["lcr_end"], strict=True):
        figure.add_scatter(
            x=[before, after],
            y=[name, name],
            mode="lines",
            line={"color": "#bdbdbd", "width": 2},
            hoverinfo="skip",
            showlegend=False,
        )
    for column, label, color in (("lcr_start", first, "#9dc8f7"), ("lcr_end", last, BLUE)):
        figure.add_scatter(
            x=ordered[column],
            y=names,
            name=label,
            mode="markers",
            marker={"size": 12, "color": color, "line": {"color": SURFACE, "width": 2}},
            hovertemplate=f"%{{y}}<br>{label}: %{{x:.0f}}%<extra></extra>",
            showlegend=True,
        )
    figure.update_xaxes(range=[90, 340], ticksuffix="%", showgrid=True, gridcolor=GRID)
    figure.update_yaxes(showgrid=False, tickfont={"color": TEXT}, automargin=True)
    figure.update_layout(
        showlegend=True,
        margin={"l": 10, "r": 30, "t": 110},
        legend={"orientation": "h", "x": 0, "y": 1.02, "yanchor": "bottom"},
    )
    return figure


def scenario_lcr(results: pd.DataFrame) -> go.Figure:
    """Stressed LCR for each scenario, against the usual 100% minimum."""
    # The row with no shock is the starting point, not a scenario, so it is not counted.
    shocked = results[(results["outflow_increase_pct"] > 0) | (results["hqla_reduction_pct"] > 0)]
    below = int((~shocked["above_minimum"]).sum())
    figure = _base(
        f"LCR falls below 100% in {below} of {len(shocked)} hypothetical scenarios",
        "Hypothetical Group LCR, %. Invented shocks, not a forecast",
        height=440,
    )
    ordered = results.iloc[::-1]
    figure.add_bar(
        x=ordered["lcr"],
        y=ordered["scenario"],
        orientation="h",
        width=0.45,
        marker={
            "color": [BLUE if above else RED for above in ordered["above_minimum"]],
            "cornerradius": 4,
        },
        text=[f"{value:.1f}%" for value in ordered["lcr"]],
        textposition="outside",
        textfont={"color": TEXT},
        customdata=ordered[["outflow_increase_pct", "hqla_reduction_pct", "surplus"]],
        hovertemplate=(
            "<b>%{y}</b><br>LCR %{x:.1f}%<br>Net outflows +%{customdata[0]:.0f}%"
            "<br>Liquid assets -%{customdata[1]:.0f}%"
            "<br>Surplus US$%{customdata[2]:,.1f}bn<extra></extra>"
        ),
    )
    figure.add_vline(
        x=100,
        line={"color": MUTED, "width": 1.5, "dash": "6px,4px"},
        annotation_text="Usual minimum 100%",
        annotation_position="top",
        annotation_font={"size": 12, "color": MUTED},
    )
    figure.update_xaxes(range=[0, 155], ticksuffix="%", showgrid=True, gridcolor=GRID)
    figure.update_yaxes(showgrid=False, tickfont={"color": TEXT})
    figure.update_layout(margin={"l": 190, "r": 30, "t": 110})
    return figure


def sensitivity_heatmap(grid: pd.DataFrame) -> go.Figure:
    """LCR for every pair of shocks. Blue is above 100%, red is below."""
    figure = _base(
        "How much extra stress the buffer could absorb",
        "Hypothetical Group LCR, %. Red is below 100%",
        height=460,
    )
    reach = (grid - 100).abs().max().max()
    figure.add_heatmap(
        z=grid,
        x=[f"+{value:g}%" for value in grid.columns],
        y=[f"-{value:g}%" if value else "0%" for value in grid.index],
        zmin=100 - reach,
        zmax=100 + reach,
        colorscale=[[0, RED], [0.5, "#efefef"], [1, BLUE]],
        showscale=False,
        xgap=2,
        ygap=2,
        # One decimal place, so that 99.6 is never shown as 100.
        texttemplate="%{z:.1f}",
        textfont={"size": 13},
        hovertemplate="Net outflows %{x}<br>Liquid assets %{y}<br>LCR %{z:.1f}%<extra></extra>",
    )
    figure.update_xaxes(title="Increase in net outflows", type="category")
    figure.update_yaxes(title="Change in liquid assets", type="category", autorange="reversed")
    figure.update_layout(margin={"l": 90, "r": 30, "b": 60})
    return figure


def sensitivity_line(curve: pd.Series, outflow_increase: float, hqla_reduction: float) -> go.Figure:
    """LCR as outflows rise, with liquid assets held at the chosen reduction."""
    current = curve.loc[outflow_increase]
    figure = _base(
        "How LCR responds as net outflows rise",
        f"Hypothetical Group LCR, %, with liquid assets {hqla_reduction:g}% lower",
        height=380,
    )
    figure.add_hline(
        y=100,
        line={"color": MUTED, "width": 1.5, "dash": "6px,4px"},
        annotation_text="Usual minimum 100%",
        annotation_position="top right",
        annotation_font={"size": 12, "color": MUTED},
    )
    figure.add_scatter(
        x=curve.index,
        y=curve,
        mode="lines",
        line={"color": BLUE, "width": 2},
        hovertemplate="Net outflows +%{x:.0f}%<br>LCR %{y:.1f}%<extra></extra>",
    )
    figure.add_scatter(
        x=[outflow_increase],
        y=[current],
        mode="markers",
        marker={
            "size": 14,
            "color": BLUE if current >= 100 else RED,
            "line": {"color": SURFACE, "width": 2},
        },
        hovertemplate="Your scenario<br>LCR %{y:.1f}%<extra></extra>",
    )
    figure.add_annotation(
        x=outflow_increase,
        y=current,
        text=f"<b>Your scenario</b> {current:.1f}%",
        showarrow=False,
        xanchor="left",
        xshift=12,
        yshift=14,
        font={"color": TEXT},
    )
    figure.update_xaxes(title="Increase in net outflows", ticksuffix="%")
    figure.update_yaxes(ticksuffix="%")
    figure.update_layout(margin={"r": 30})
    return figure
