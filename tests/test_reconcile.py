"""Unit tests for the rounding-aware ratio check."""

import pytest

from treasuryiq.reconcile import check_ratio


def test_recomputes_the_ratio():
    result = check_ratio(150, 100, 150, amount_step=1, ratio_step=1)
    assert result.recomputed == pytest.approx(150)
    assert result.consistent


def test_accepts_a_gap_that_rounding_can_explain():
    # 9 / 5 is 180%, but 8.5 / 5.5 is 155%, so a published 170% is possible.
    assert check_ratio(9, 5, 170, amount_step=1, ratio_step=1).consistent


def test_rejects_a_gap_that_rounding_cannot_explain():
    assert not check_ratio(713.7, 534.5, 143, amount_step=0.1, ratio_step=1).consistent


def test_finer_rounding_gives_a_narrower_range():
    coarse = check_ratio(100, 50, 200, amount_step=1, ratio_step=1)
    fine = check_ratio(100, 50, 200, amount_step=0.1, ratio_step=1)
    assert (fine.high - fine.low) < (coarse.high - coarse.low)


@pytest.mark.parametrize("denominator", [0, -5, 0.5])
def test_rejects_an_unusable_denominator(denominator):
    with pytest.raises(ValueError, match="denominator"):
        check_ratio(10, denominator, 100, amount_step=1, ratio_step=1)


def test_rejects_a_negative_numerator():
    with pytest.raises(ValueError, match="numerator"):
        check_ratio(-1, 10, 100, amount_step=1, ratio_step=1)
