"""Write charts and tables to a single web page that works offline."""

from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TreasuryIQ: {title}</title>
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
<h1>{title}</h1>
<p>{intro}</p>
{charts}
{tables}
</body>
</html>
"""


def write_page(
    path: Path,
    title: str,
    intro: str,
    figures: list[go.Figure],
    tables: dict[str, tuple[pd.DataFrame, str]],
) -> None:
    """Write the page. ``tables`` maps a heading to a table and its number format."""
    charts = "\n".join(
        # Plotly's script is embedded once, with the first chart.
        figure.to_html(
            full_html=False, include_plotlyjs=index == 0, config={"displayModeBar": False}
        )
        for index, figure in enumerate(figures)
    )
    sections = "\n".join(
        f"<h2>{escape(heading)}</h2>\n"
        f'<div class="scroll">{table.to_html(float_format=number_format.format)}</div>'
        for heading, (table, number_format) in tables.items()
    )
    path.parent.mkdir(exist_ok=True)
    page = PAGE.format(title=escape(title), intro=escape(intro), charts=charts, tables=sections)
    path.write_text(page, encoding="utf-8")
