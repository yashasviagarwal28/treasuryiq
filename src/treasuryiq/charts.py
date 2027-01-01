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
LONG_NAME = "The Hongkong and Shanghai Banking Corporation Limited"
SHORT_NAME = "Hongkong & Shanghai Banking"
FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"


def _base(title: str, subtitle: str, height: int = 420) -> go.Figure:
    figure = go.Figure()
    figure.update_layout(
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
    figure = _base(
        "Higher cash outflows outweighed everything else",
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
    reach = effects.abs().max() * 1.2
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
    names = [name.replace(LONG_NAME, SHORT_NAME) for name in ordered.index]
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
    figure.update_yaxes(showgrid=False, tickfont={"color": TEXT})
    figure.update_layout(
        showlegend=True,
        margin={"l": 250, "r": 30, "t": 110},
        legend={"orientation": "h", "x": 0, "y": 1.02, "yanchor": "bottom"},
    )
    return figure
