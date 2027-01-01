"""Charts must plot the numbers they are given and make only true claims."""

from treasuryiq.analytics import explain_lcr
from treasuryiq.charts import buffer_and_need, entity_change, lcr_drivers, ratio_trend

START, END = "2025-06-30", "2026-06-30"


def test_ratio_trend_plots_the_published_ratios(history):
    traces = {trace.name: list(trace.y) for trace in ratio_trend(history).data}
    assert traces == {"LCR": list(history["lcr"]), "NSFR": list(history["nsfr"])}


def test_buffer_chart_plots_the_published_amounts(history):
    traces = {trace.name: list(trace.y) for trace in buffer_and_need(history).data}
    assert traces["Liquid assets"] == list(history["hqla"])
    assert traces["Net outflows"] == list(history["net_outflows"])


def test_driver_chart_plots_every_effect(history):
    effects = explain_lcr(history, START, END)
    [bars] = lcr_drivers(effects, START, END).data
    assert dict(zip(bars.y, bars.x, strict=True)) == effects.to_dict()


def test_entity_chart_shows_every_entity(entities):
    figure = entity_change(entities)
    assert figure.layout.showlegend, "the legend says which dot is which date"
    markers = [t for t in figure.data if t.mode == "markers"]
    assert [t.name for t in markers] == ["Dec 2025", "Jun 2026"]
    assert all(len(t.x) == 10 for t in markers)


def test_chart_titles_are_true(history, entities):
    """Titles state a finding. If new data makes one false, this test fails."""
    before, after = history.loc[START], history.loc[END]
    assert after["lcr"] < before["lcr"] and after["nsfr"] < before["nsfr"]
    assert after["hqla"] > before["hqla"]
    assert after["net_outflows"] / before["net_outflows"] > after["hqla"] / before["hqla"]
    effects = explain_lcr(history, START, END)
    assert (
        "Cash outflows had the largest effect" in lcr_drivers(effects, START, END).layout.title.text
    )
    assert "fell at 6 of 10" in entity_change(entities).layout.title.text
