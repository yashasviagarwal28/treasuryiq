"""Check published ratios against their published components.

A report prints rounded numbers. HQLA shown as 9 could be anything from 8.5 to 9.5,
so recomputing a ratio from printed figures rarely gives the printed ratio exactly.
Instead of choosing an arbitrary tolerance, these functions work out the range of
ratios the rounding allows and ask whether the published ratio fits inside it.
"""

from dataclasses import dataclass

# ratio: (numerator, denominator)
RATIO_COMPONENTS = {
    "lcr": ("hqla", "net_outflows"),
    "nsfr": ("available_stable_funding", "required_stable_funding"),
    "cet1_ratio": ("cet1_capital", "rwa"),
    "tier1_ratio": ("tier1_capital", "rwa"),
    "total_capital_ratio": ("total_capital", "rwa"),
}

# Guards against binary floating-point noise at the edge of a range.
_EPSILON = 1e-9


@dataclass(frozen=True)
class RatioCheck:
    """Result of comparing a published ratio with its components."""

    recomputed: float
    low: float
    high: float
    published: float
    consistent: bool


def check_ratio(
    numerator: float,
    denominator: float,
    published: float,
    *,
    amount_step: float,
    ratio_step: float,
) -> RatioCheck:
    """Test whether ``published`` (percent) is consistent with its components.

    ``amount_step`` and ``ratio_step`` are the smallest units printed: 0.1 for a
    figure shown to one decimal place, 1 for a whole number.
    """
    half = amount_step / 2
    if numerator < 0:
        raise ValueError("numerator must not be negative")
    if denominator <= half:
        raise ValueError("denominator must be larger than its own rounding error")

    low = 100 * max(numerator - half, 0) / (denominator + half)
    high = 100 * (numerator + half) / (denominator - half)
    half_ratio = ratio_step / 2
    consistent = (
        published + half_ratio >= low - _EPSILON and published - half_ratio <= high + _EPSILON
    )
    return RatioCheck(100 * numerator / denominator, low, high, published, consistent)
