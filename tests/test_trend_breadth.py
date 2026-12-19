"""The trend-breadth gauge (mechanical/trend_breadth.py): the stack's trend
rule read on eight markets at once, information only."""

import numpy as np
import pandas as pd

from investment.mechanical import trend_breadth as tb


def _prices(falling: set[str], days: int = 900) -> dict[str, pd.Series]:
    index = pd.bdate_range("2020-01-01", periods=days)
    up = np.linspace(100, 200, days)
    # a market that rises, then falls for its last 200 sessions
    down = np.concatenate([np.linspace(100, 200, days - 200), np.linspace(200, 120, 200)])
    return {t: pd.Series(down if t in falling else up, index=index) for t in tb.MARKETS}


def test_no_market_falling_reads_zero_and_off() -> None:
    gauge = tb.measure(_prices(set()))
    assert gauge is not None
    assert gauge.share == 0.0 and not gauge.on and gauge.on_since is None
    assert "off" in tb.sentences(gauge)[0]


def test_six_of_eight_falling_turns_it_on_and_says_it_is_no_order() -> None:
    falling = {"SPY", "IWN", "EFA", "VCIT", "GLD", "DJP"}
    gauge = tb.measure(_prices(falling))
    assert gauge is not None
    assert gauge.share == 6 / 8 and gauge.on
    assert all(gauge.moved[t] == 1.0 for t in falling)
    lines = tb.sentences(gauge)
    assert lines[0].startswith("Markets in a downtrend: 75% ████████░░ — alert at 50%, ON")
    assert len(lines) <= 2  # the gauge, then what followed such weeks


def test_nothing_is_read_before_the_longest_average_has_warmed_up() -> None:
    assert tb.measure(_prices(set(), days=max(tb.MA_WINDOWS) - 1)) is None
