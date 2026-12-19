"""How many markets are in a downtrend at once, and what that has meant for the
next quarter — the one risk gauge that held (research_findings.FINDINGS,
2026-12-19; docs/research/2026-12-19-risk-and-liquidity-gauges).

The stack's own trend rule (`market_signal.trend_read`: a price under each of
its 150- and 300-session averages moves half of the sleeve to safety) read on
eight broad markets at once, each weighing an eighth. The gauge is the share
that would be moved. At half or more it is ON.

INFORMATION, NEVER AN ORDER (owner, 2026-12-19). Measured, an ON gauge was
followed by a rougher quarter (a 10% fall of SPY within 63 sessions about twice
as often as usual) but NOT by more bear markets: it reads turbulence under way.
It changes no book, and the rates it prints are counted from the database each
time, so they follow the history rather than a figure frozen here.
"""

import dataclasses
from collections.abc import Mapping

import pandas as pd

from investment.db.sqlite import InvestmentDB
from investment.mechanical.market_signal import MA_WINDOWS, trend_read

MARKETS: dict[str, str] = {
    "SPY": "US equities",
    "IWN": "US small value",
    "EFA": "equities outside the US",
    "VCIT": "corporate bonds",
    "GLD": "gold",
    "DJP": "commodities",
    "TLT": "long Treasuries",
    "IEF": "7-10y Treasuries",
}
ALERT_SHARE = 0.5  # pre-registered in the study, not tuned
FALL, FALL_SESSIONS = 0.10, 63
BEAR, BEAR_SESSIONS = 0.20, 252


@dataclasses.dataclass(frozen=True)
class TrendBreadth:
    as_of: str
    share: float  # 0..1, the mean share the trend rule would move
    moved: dict[str, float]  # per market: 0, 0.5 or 1
    on: bool
    on_since: str | None  # first session of the current ON run
    fall_on: float  # P(10% fall within 63 sessions | ON), weekly samples
    fall_usual: float  # the same over every week
    bear_on: float  # P(20% fall within 252 sessions | ON)
    bear_usual: float
    weeks_on: int


def measure(prices: Mapping[str, pd.Series]) -> TrendBreadth | None:
    """The gauge on daily prices (one series per `MARKETS` ticker). None until
    every market has its longest average."""
    spy = prices["SPY"].dropna()
    days = spy.index
    moved = {}
    for ticker in MARKETS:
        p = prices[ticker].reindex(days).ffill()
        averages = [p.rolling(w, min_periods=w).mean() for w in MA_WINDOWS]
        ready = pd.concat(averages, axis=1).notna().all(axis=1)
        share = pd.Series(
            [
                trend_read(price, [a.iloc[i] for a in averages]).share
                for i, price in enumerate(p.to_numpy())
            ],
            index=days,
        )
        moved[ticker] = share.where(ready)
    breadth = pd.DataFrame(moved).mean(axis=1, skipna=False).dropna()
    if breadth.empty:
        return None
    on = breadth >= ALERT_SHARE

    def fall_within(depth: float, sessions: int) -> pd.Series:
        lowest = spy[::-1].rolling(sessions, min_periods=sessions).min()[::-1].shift(-1)
        return (lowest / spy - 1 <= -depth).where(lowest.notna())

    weeks = days[pd.Series(days, index=days).dt.to_period("W").duplicated(keep="last").eq(False)]

    def rates(outcome: pd.Series) -> tuple[float, float, int]:
        df = pd.DataFrame({"on": on, "y": outcome}).reindex(weeks).dropna()
        flagged = df.on.astype(bool)
        return float(df.y[flagged].mean()), float(df.y.mean()), int(flagged.sum())

    fall_on, fall_usual, weeks_on = rates(fall_within(FALL, FALL_SESSIONS))
    bear_on, bear_usual, _ = rates(fall_within(BEAR, BEAR_SESSIONS))
    today = breadth.index[-1]
    since = None
    if on.iloc[-1]:
        off = on[~on]
        since = str((on[off.index[-1] :].index[1] if len(off) else on.index[0]).date())
    return TrendBreadth(
        as_of=str(today.date()),
        share=float(breadth.iloc[-1]),
        moved={t: float(moved[t].loc[today]) for t in MARKETS},
        on=bool(on.iloc[-1]),
        on_since=since,
        fall_on=fall_on,
        fall_usual=fall_usual,
        bear_on=bear_on,
        bear_usual=bear_usual,
        weeks_on=weeks_on,
    )


INFO = (
    "Information, not an order. The stack's trend rule (a price under its 150- or "
    "300-day average moves half of that market to safety, under both all of it) read "
    "on eight markets at once; the gauge is the share it would move. It reads turbulence "
    "already under way and changes no book."
)


def _bar(share: float, width: int = 10) -> str:
    filled = round(share * width)
    return "█" * filled + "░" * (width - filled)


def sentences(b: TrendBreadth) -> list[str]:
    """Two lines, the same on every text front: the gauge, then what followed
    such weeks in the past (owner, 2026-12-19: the gauge and its history apart;
    the bear-market rate, no different from usual, is left out as saying nothing)."""
    state = f"ON since {b.on_since}" if b.on else "off"
    lines = [
        f"Markets in a downtrend: {b.share:.0%} {_bar(b.share)} — alert at "
        f"{ALERT_SHARE:.0%}, {state} ({b.as_of})"
    ]
    if b.on and b.fall_usual > 0:
        lines.append(
            f"Weeks like this, in the past: a {FALL:.0%} fall of the S&P 500 within 3 months "
            f"{b.fall_on:.0%} of the time, against {b.fall_usual:.0%} usually "
            f"({b.fall_on / b.fall_usual:.1f}x)."
        )
    return lines


async def load_trend_breadth(db: InvestmentDB) -> TrendBreadth | None:
    prices = {}
    for ticker in MARKETS:
        rows = await db.query(
            "SELECT ts, level FROM market_data WHERE ticker = :t AND level IS NOT NULL ORDER BY ts",
            t=ticker,
        )
        if not rows:
            return None
        prices[ticker] = pd.Series(
            [float(r["level"]) for r in rows], index=pd.DatetimeIndex([r["ts"] for r in rows])
        )
    return measure(prices)
