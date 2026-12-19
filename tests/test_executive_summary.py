"""The digest in four plain lines (telegram/executive_summary.py)."""

from investment.telegram.executive_summary import holding, summary_lines

DECISION = {
    "decision_date": "2026-12-01",
    "held_book": "credit-spread-tight-yield-curve-steep",
    "held_allocation": {"cash": 100.0},
    "target_allocation": {"IEF": 100.0},
}
COMING = {
    "decision_date": "2027-01-01",
    "fixed": False,
    "target": {"IEF": 100.0},
    "book": "credit-spread-tight-yield-curve-flat",
    "flip_points": {"SPY": [0.065, 0.012], "GLD": [0.119, 0.171], "IEF": [-0.006, 0.003]},
}
REGIME = {"latest_growth": "flat", "latest_inflation": "rising", "latest_inflation_level": 3.73}
BREADTH = {"share": 0.875, "on": True, "fall_on": 0.27, "fall_usual": 0.15}


def test_an_allocation_reads_in_words_largest_first() -> None:
    assert holding({"GLD": 40.0, "SPY": 60.0}) == "60% US stocks (SPY) + 40% gold (GLD)"
    assert holding({"cash": 100.0}) == "100% cash"


def test_four_lines_order_why_next_weather() -> None:
    lines = summary_lines(DECISION, COMING, REGIME, BREADTH)
    assert lines == [
        "Order: hold 100% 7-10y Treasuries (IEF); last month 100% cash.",
        "Why: book 50% corporate bonds (VCIT) + 50% 7-10y Treasuries (IEF); VCIT under trend, "
        "its share waits in Treasuries or cash.",
        "Next 2027-01-01 (provisional): still 100% 7-10y Treasuries (IEF); book 60% US stocks "
        "(SPY) + 40% gold (GLD), bought after SPY +1-6%, GLD +12-17%.",
        "Weather: growth steady, inflation rising (3.7%); 88% of markets in a downtrend "
        "(10% fall risk 1.8x usual).",
    ]


def test_missing_inputs_drop_their_line_rather_than_guess() -> None:
    assert summary_lines(None, None, {}, None) == []
