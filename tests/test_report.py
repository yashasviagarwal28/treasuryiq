"""Tests for the executive report: what it says, and the PDF itself."""

from io import BytesIO

import pytest
from pypdf import PdfReader

from treasuryiq.report import (
    build_findings,
    implication_points,
    moved,
    summary_points,
    write_report,
)
from treasuryiq.source_data import PROJECT_ROOT
from treasuryiq.stress import load_scenarios

COMMITTED = PROJECT_ROOT / "reports" / "executive_report.pdf"


@pytest.fixture
def findings(history, entities):
    return build_findings(history, entities, load_scenarios())


def pdf_bytes(findings):
    stream = BytesIO()
    write_report(stream, findings)
    return stream.getvalue()


def text_of(source):
    pages = PdfReader(source).pages
    return " ".join(" ".join(page.extract_text() for page in pages).split())


def test_report_is_exactly_two_pages(findings):
    assert len(PdfReader(BytesIO(pdf_bytes(findings))).pages) == 2


def test_report_states_the_main_results(findings):
    text = text_of(BytesIO(pdf_bytes(findings)))
    for expected in ("from 140% to 134%", "713.7", "534.5", "33.5%", "25.1%", "87.3%", "-88.2"):
        assert expected in text


def test_report_says_what_it_is_not(findings):
    text = text_of(BytesIO(pdf_bytes(findings)))
    assert "Not affiliated with or endorsed by HSBC" in text
    assert "not a forecast, a regulatory calculation or an HSBC model" in text
    assert "does not mean a bank fails" in text


@pytest.mark.parametrize(
    ("change", "expected"), [(5.24, "rose 5.2%"), (-6, "fell 6.0%"), (0.04, "was unchanged")]
)
def test_wording_follows_the_numbers(change, expected):
    assert moved(change, "%") == expected


def test_summary_changes_when_the_data_changes(history, entities):
    """If LCR rises, the report must say so."""
    history.loc[history.index[-1], "lcr"] = 150
    changed = build_findings(history, entities, load_scenarios())
    assert "LCR rose 10 points, from 140% to 150%" in summary_points(changed)[0]


def test_implications_use_entity_data(findings):
    text = " ".join(implication_points(findings))
    assert "fell at 6 of 10" in text
    assert "HSBC Bank plc at 139%" in text


def test_same_data_gives_an_identical_file(findings):
    assert pdf_bytes(findings) == pdf_bytes(findings)


def test_committed_report_is_up_to_date(findings):
    """Fails if the data changed but scripts/build_report.py was not run again."""
    assert text_of(COMMITTED) == text_of(BytesIO(pdf_bytes(findings)))
