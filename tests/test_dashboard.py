"""Run the real dashboard without a browser and use it the way a visitor would."""

import pytest
from streamlit.testing.v1 import AppTest

from treasuryiq.source_data import PROJECT_ROOT


@pytest.fixture
def app():
    app = AppTest.from_file(str(PROJECT_ROOT / "streamlit_app.py"), default_timeout=60).run()
    assert not app.exception
    return app


def metrics(app):
    return {metric.label: metric.value for metric in app.metric}


def test_overview_shows_the_published_figures(app):
    shown = metrics(app)
    assert shown["LCR"] == "134%"
    assert shown["NSFR"] == "140%"
    assert shown["Liquid assets (HQLA)"] == "$713.7bn"
    assert shown["CET1 ratio"] == "14.1%"


def test_moving_the_sliders_changes_the_result(app):
    app.slider(key="outflow").set_value(30).run()
    app.slider(key="hqla").set_value(15).run()
    assert not app.exception
    shown = metrics(app)
    # (713.7 * 0.85) / (534.5 * 1.30) = 87.3%
    assert shown["LCR after stress"] == "87.3%"
    assert shown["Shortfall"] == "$88.2bn"
    assert shown["Room left before 100%"] == "None"
    assert app.selectbox(key="preset").value == "Custom"


def test_choosing_a_preset_moves_the_sliders(app):
    app.selectbox(key="preset").select("Severe combined").run()
    assert (app.slider(key="outflow").value, app.slider(key="hqla").value) == (30, 15)
    assert metrics(app)["LCR after stress"] == "87.3%"


@pytest.mark.parametrize(("outflow", "hqla"), [(0, 0), (60, 40)])
def test_slider_limits_work(app, outflow, hqla):
    app.slider(key="outflow").set_value(outflow).run()
    app.slider(key="hqla").set_value(hqla).run()
    assert not app.exception


def test_older_periods_show_a_comparability_warning(app):
    assert not app.warning
    app.selectbox(key="period_start").select("2024-06-30").run()
    assert "2024" in app.warning[0].value


def test_every_end_period_works(app):
    for date in app.selectbox(key="period_end").options:
        assert date
    for date in ("2024-09-30", "2025-06-30", "2025-09-30"):
        app.selectbox(key="period_end").select(date).run()
        assert not app.exception
        assert app.selectbox(key="period_start").value < date


def test_page_says_it_is_hypothetical_and_not_affiliated(app):
    assert "not affiliated" in app.markdown[0].value
    assert "Hypothetical" in app.info[0].value


def test_all_quality_rules_are_reported(app):
    assert metrics(app)["Data quality rules passed"] == "12 of 12"


def test_report_can_be_downloaded(app):
    assert app.get("download_button")[0].proto.label == "Download the two-page report"
