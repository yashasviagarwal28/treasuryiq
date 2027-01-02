"""Build the two-page executive report as a PDF.

Every number, and every word such as "rose" or "fell", is worked out from the data.
Nothing is typed in by hand, so the report cannot drift away from the database.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

import pandas as pd
from reportlab.graphics.shapes import Drawing, Line, PolyLine, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from treasuryiq.analytics import COMPARABLE_FROM, compare_periods, explain_lcr
from treasuryiq.stress import (
    Scenario,
    hqla_reduction_to_minimum,
    outflow_increase_to_minimum,
    run_scenarios,
)

AUTHOR = "Yashasvi Agarwal"
BLUE, ORANGE, RED = HexColor("#257de0"), HexColor("#f47230"), HexColor("#ec4647")
TEXT, MUTED, GRID = HexColor("#191919"), HexColor("#666666"), HexColor("#dddddd")
MARGIN = 18 * mm
# The page frame adds 6 points of padding on each side.
WIDTH = A4[0] - 2 * MARGIN - 12

BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=11, leading=15, textColor=TEXT)
BULLET = ParagraphStyle("bullet", BODY, leftIndent=12, bulletIndent=2, spaceAfter=3)
TITLE = ParagraphStyle("title", BODY, fontName="Helvetica-Bold", fontSize=20, leading=25)
HEADING = ParagraphStyle(
    "heading",
    BODY,
    fontName="Helvetica-Bold",
    fontSize=13.5,
    leading=18,
    spaceBefore=10,
    spaceAfter=4,
)
SMALL = ParagraphStyle("small", BODY, fontSize=9, leading=12, textColor=MUTED)


@dataclass(frozen=True)
class Findings:
    """Everything the report says, before any layout."""

    start: str
    end: str
    history: pd.DataFrame
    change: pd.DataFrame
    drivers: pd.Series
    entities: pd.DataFrame
    scenarios: pd.DataFrame
    outflow_break_even: float
    hqla_break_even: float


def build_findings(
    history: pd.DataFrame, entities: pd.DataFrame, scenarios: list[Scenario]
) -> Findings:
    """Run the analysis that the report describes."""
    start, end = COMPARABLE_FROM, history.index[-1]
    hqla, net_outflows = history.loc[end, ["hqla", "net_outflows"]]
    return Findings(
        start=start,
        end=end,
        history=history,
        change=compare_periods(history, start, end),
        drivers=explain_lcr(history, start, end),
        entities=entities,
        scenarios=run_scenarios(hqla, net_outflows, scenarios),
        outflow_break_even=outflow_increase_to_minimum(hqla, net_outflows),
        hqla_break_even=hqla_reduction_to_minimum(hqla, net_outflows),
    )


def month(date: str) -> str:
    return f"{pd.Timestamp(date):%B %Y}"


def moved(change: float, unit: str, digits: int = 1) -> str:
    """Return wording such as "rose 5.2%" or "fell 6 points", or "was unchanged"."""
    size = f"{abs(change):.{digits}f}"
    if float(size) == 0:
        return "was unchanged"
    return f"{'rose' if change > 0 else 'fell'} {size}{unit}"


def summary_points(f: Findings) -> list[str]:
    """The three sentences a busy reader should see first."""
    lcr = f.change.loc["lcr"]
    hqla_growth = f.change.at["hqla", "percent_change"]
    outflow_growth = f.change.at["net_outflows", "percent_change"]
    largest = f.drivers.abs().idxmax()
    position = "above" if lcr["end"] >= 100 else "below"
    return [
        f"<b>The published Group LCR {moved(lcr['change'], ' points', 0)}, "
        f"from {lcr['start']:.0f}% to {lcr['end']:.0f}%,</b> between {month(f.start)} and "
        f"{month(f.end)}. It is {position} the usual 100% minimum.",
        f"<b>Liquid assets {moved(hqla_growth, '%')} while net cash outflows "
        f"{moved(outflow_growth, '%')}.</b> {largest} had the largest effect on LCR, at "
        f"{f.drivers[largest]:+.1f} points.",
        f"<b>In a simplified hypothetical model, LCR reaches 100% if net outflows rise "
        f"{f.outflow_break_even:.1f}% or liquid assets fall {f.hqla_break_even:.1f}%,</b> "
        "changing one thing at a time.",
    ]


def implication_points(f: Findings) -> list[str]:
    """Possible implications. Worded as conditions and questions, never as advice."""
    growth = f.change.at["net_outflows", "percent_change"]
    fell = int((f.entities["lcr_change"] < 0).sum())
    lowest = f.entities["lcr_end"].idxmin()
    return [
        f"<b>Pace matters as much as level.</b> Net outflows {moved(growth, '%')} over the "
        "period. Whenever they grow faster than liquid assets, LCR falls, even if the buffer "
        "itself is growing.",
        "<b>A larger buffer has a cost.</b> Liquid assets usually earn less than loans, so the "
        "aim is enough liquidity, not as much as possible.",
        f"<b>The Group figure can hide local differences.</b> LCR fell at {fell} of "
        f"{len(f.entities)} operating entities between {month(f.entities.attrs['start'])} and "
        f"{month(f.entities.attrs['end'])}. The lowest was {lowest} at "
        f"{f.entities['lcr_end'].min():.0f}%. Cash cannot always move between countries.",
        "<b>Questions to ask next:</b> which deposits or commitments drove the higher outflows, "
        "and is the change lasting or temporary? The public reports used here do not say.",
    ]


LIMITATIONS = [
    "LCR and NSFR are published as averages, so they do not show the position on one day.",
    "The driver analysis shows which figure moved the ratio, not why it changed.",
    "The published LCR already assumes a 30-day stress. The shocks here come on top of it.",
    "Scenarios are round numbers with no probability attached. They assume even shocks, no "
    "timing and no response from the bank.",
    "LCR below 100% does not mean a bank fails. The buffer exists to be used in a stress.",
]


def _trend_chart(history: pd.DataFrame) -> Drawing:
    height, left, right, bottom, top = 150, 34, 66, 20, 10
    drawing = Drawing(WIDTH, height)
    low, high = 95, 150
    plot_width, plot_height = WIDTH - left - right, height - bottom - top

    def y(value: float) -> float:
        return bottom + (value - low) / (high - low) * plot_height

    xs = [left + 14 + i * (plot_width - 14) / (len(history) - 1) for i in range(len(history))]
    first = list(history.index).index(COMPARABLE_FROM)
    edge = (xs[first - 1] + xs[first]) / 2
    drawing.add(
        Rect(
            left, bottom, edge - left, plot_height, fillColor=HexColor("#f3f3f3"), strokeColor=None
        )
    )
    drawing.add(
        String(left + 5, bottom + 14, "Affected by 2024 method change", fontSize=8, fillColor=MUTED)
    )
    for tick in (100, 120, 140):
        dash = [4, 3] if tick == 100 else None
        color = MUTED if tick == 100 else GRID
        drawing.add(
            Line(
                left,
                y(tick),
                left + plot_width,
                y(tick),
                strokeColor=color,
                strokeWidth=0.7,
                strokeDashArray=dash,
            )
        )
        drawing.add(
            String(left - 5, y(tick) - 3, f"{tick}%", fontSize=8, fillColor=MUTED, textAnchor="end")
        )
    for metric, name, color in (("nsfr", "NSFR", ORANGE), ("lcr", "LCR", BLUE)):
        values = list(history[metric])
        points = [coordinate for x, v in zip(xs, values, strict=True) for coordinate in (x, y(v))]
        drawing.add(PolyLine(points, strokeColor=color, strokeWidth=2))
        drawing.add(
            String(
                xs[-1] + 7,
                y(values[-1]) - 3,
                f"{name} {values[-1]:.0f}%",
                fontSize=9,
                fontName="Helvetica-Bold",
                fillColor=TEXT,
            )
        )
    for x, date in list(zip(xs, history.index, strict=True))[::2]:
        drawing.add(
            String(
                x,
                6,
                f"{pd.Timestamp(date):%b %Y}",
                fontSize=8,
                fillColor=MUTED,
                textAnchor="middle",
            )
        )
    return drawing


def _scenario_chart(scenarios: pd.DataFrame) -> Drawing:
    row, left, right, top = 17, 150, 45, 14
    height = row * len(scenarios) + top + 2
    drawing = Drawing(WIDTH, height)
    scale = (WIDTH - left - right) / max(scenarios["lcr"].max(), 100)
    for index, item in enumerate(scenarios.itertuples()):
        base = height - top - row * (index + 1)
        length = item.lcr * scale
        drawing.add(
            Rect(
                left,
                base + 3,
                length,
                11,
                fillColor=BLUE if item.above_minimum else RED,
                strokeColor=None,
            )
        )
        drawing.add(
            String(left - 7, base + 5, item.scenario, fontSize=9, fillColor=TEXT, textAnchor="end")
        )
        drawing.add(
            String(
                WIDTH, base + 5, f"{item.lcr:.1f}%", fontSize=9, fillColor=TEXT, textAnchor="end"
            )
        )
    minimum = left + 100 * scale
    drawing.add(
        Line(
            minimum,
            0,
            minimum,
            height - top,
            strokeColor=TEXT,
            strokeWidth=0.8,
            strokeDashArray=[4, 3],
        )
    )
    drawing.add(
        String(
            minimum,
            height - 9,
            "Usual minimum 100%",
            fontSize=8,
            fillColor=MUTED,
            textAnchor="middle",
        )
    )
    return drawing


def _table(rows: list[list[str]], widths: list[float]) -> Table:
    table = Table(rows, colWidths=[share * WIDTH for share in widths], rowHeights=17)
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 10),
                ("FONT", (0, 1), (-1, -1), "Helvetica", 10),
                ("TEXTCOLOR", (0, 0), (-1, -1), TEXT),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, MUTED),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, GRID),
                ("BACKGROUND", (0, 0), (-1, -1), white),
                ("LEFTPADDING", (0, 0), (0, -1), 0),
                ("RIGHTPADDING", (-1, 0), (-1, -1), 0),
            ]
        )
    )
    return table


def _key_figures(f: Findings) -> Table:
    rows = [["Group", month(f.start), month(f.end), "Change"]]
    for metric, label, digits in (
        ("lcr", "Liquidity coverage ratio (LCR)", 0),
        ("nsfr", "Net stable funding ratio (NSFR)", 0),
        ("cet1_ratio", "CET1 capital ratio", 1),
    ):
        item = f.change.loc[metric]
        rows.append(
            [
                label,
                f"{item['start']:.{digits}f}%",
                f"{item['end']:.{digits}f}%",
                f"{item['change']:+.{digits}f} points",
            ]
        )
    for metric, label in (
        ("hqla", "High-quality liquid assets, US$bn"),
        ("net_outflows", "Net cash outflows over 30 days, US$bn"),
        ("surplus", "Surplus, US$bn"),
    ):
        item = f.change.loc[metric]
        rows.append(
            [
                label,
                f"{item['start']:,.1f}",
                f"{item['end']:,.1f}",
                f"{item['percent_change']:+.1f}%",
            ]
        )
    return _table(rows, [0.49, 0.17, 0.17, 0.17])


def _driver_table(f: Findings) -> Table:
    rows = [["Driver", "Change, US$bn", "Effect on LCR"]]
    metrics = {
        "Liquid assets": "hqla",
        "Cash outflows": "cash_outflows",
        "Cash inflows": "cash_inflows",
    }
    for name, effect in f.drivers.items():
        amount = f.change.at[metrics[name], "change"]
        rows.append([name, f"{amount:+,.1f}", f"{effect:+.1f} points"])
    rows.append(["Total", "", f"{f.drivers.sum():+.1f} points"])
    return _table(rows, [0.49, 0.255, 0.255])


def _scenario_table(f: Findings) -> Table:
    rows = [["Hypothetical scenario", "Net outflows", "Liquid assets", "LCR", "Surplus, US$bn"]]
    for item in f.scenarios.itertuples():
        rows.append(
            [
                item.scenario,
                f"+{item.outflow_increase_pct:g}%" if item.outflow_increase_pct else "0%",
                f"-{item.hqla_reduction_pct:g}%" if item.hqla_reduction_pct else "0%",
                f"{item.lcr:.1f}%",
                f"{item.surplus:,.1f}",
            ]
        )
    return _table(rows, [0.36, 0.16, 0.16, 0.14, 0.18])


def _bullets(points: list[str]) -> list[Paragraph]:
    return [Paragraph(point, BULLET, bulletText="\u2022") for point in points]


def _footer(canvas, document) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(
        MARGIN + 6, 10 * mm, "Student project. Not affiliated with or endorsed by HSBC."
    )
    canvas.drawRightString(A4[0] - MARGIN - 6, 10 * mm, f"Page {document.page} of 2")
    canvas.restoreState()


def write_report(target: Path | BinaryIO, f: Findings) -> None:
    """Write the PDF to a file path or an open binary stream."""
    story = [
        Paragraph("TreasuryIQ liquidity review", TITLE),
        Paragraph(
            f"Student analysis of HSBC Group's public figures to {month(f.end)}. "
            f"Prepared by {AUTHOR}.",
            SMALL,
        ),
        Paragraph("Summary", HEADING),
        *_bullets(summary_points(f)),
        Paragraph("Key figures", HEADING),
        _key_figures(f),
        Paragraph("Trend", HEADING),
        _trend_chart(f.history),
        Spacer(1, 4),
        Paragraph(
            f"The comparison starts in {month(f.start)} because HSBC changed its method in 2024. "
            "HSBC says that change was the main reason both ratios rose up to June 2025.",
            BODY,
        ),
        Paragraph("What moved LCR", HEADING),
        _driver_table(f),
        Spacer(1, 4),
        Paragraph(
            "The total can differ slightly from the published change, which uses whole-number "
            "ratios.",
            SMALL,
        ),
        PageBreak(),
        Paragraph("Hypothetical stress tests", HEADING),
        Paragraph(
            f"Invented shocks applied to the Group position at {month(f.end)}. They are not a "
            "forecast, a regulatory calculation or an HSBC model.",
            BODY,
        ),
        Spacer(1, 5),
        _scenario_table(f),
        Spacer(1, 6),
        _scenario_chart(f.scenarios),
        Paragraph("Possible business implications", HEADING),
        *_bullets(implication_points(f)),
        Paragraph("Limitations", HEADING),
        *_bullets(LIMITATIONS),
        Paragraph("Sources", HEADING),
        Paragraph(
            "HSBC Holdings plc: Pillar 3 Disclosures at 30 June 2026 and 30 June 2025 (Table 1, "
            "p. 4); Interim Report 2026 on Form 6-K (p. 73). Links and page references for every "
            "figure are in the project repository.",
            SMALL,
        ),
    ]
    SimpleDocTemplate(
        str(target) if isinstance(target, Path) else target,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=15 * mm,
        bottomMargin=17 * mm,
        title="TreasuryIQ liquidity review",
        author=AUTHOR,
        # Leaves out the time of creation, so the same data always gives the same file.
        invariant=1,
    ).build(story, onFirstPage=_footer, onLaterPages=_footer)
