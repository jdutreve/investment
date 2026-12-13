"""The stack's trend filter applied to a static portfolio: same rules for every
competitor (owner, 2026-12-13: "the same rules, for a fairer competition").

A filtered portfolio keeps its seeded allocation as its BASE book. Each month,
on the stack's clock, every non-cash sleeve is read against its 150- and
300-day averages; each line breached moves half of that sleeve to the haven,
IEF, or to cash when IEF is itself below both lines. That is
`market_signal.apply_trend_overlay`'s rule with the redirectable set widened
from the stack's four sleeves to the whole book, which is what the measurement
docs/SAME_RULES_TREND_FILTER.md ran (its guard reproduced the stack's control
arm exactly) and what it found helps all six static portfolios over 33 years.

The NAV is priced on the engine every rotating book uses (`book_nav`): monthly
decision on the previous close, filled the session after, 23 bps per order.
It starts once the longest average of every sleeve has warmed up, so a filtered
series begins about a year after its raw one would.
"""

from collections.abc import Mapping, Sequence

import pandas as pd

from investment.db.seed_data import TREND_FILTERED_PORTFOLIOS
from investment.db.sqlite import InvestmentDB
from investment.mechanical import book_nav, ratios
from investment.mechanical.market_signal import (
    MA_WINDOWS,
    TREND_FALLBACK_HAVEN,
    TREND_HAVEN,
    _at,
    trend_read,
)

CASH = ratios.CASH_TICKER


def filtered_targets(
    book: Mapping[str, float],
    dates: Sequence[pd.Timestamp],
    decision_prices: Mapping[str, pd.Series],
    moving_averages: Mapping[int, Mapping[str, pd.Series]],
) -> dict[pd.Timestamp, dict[str, float]]:
    """The change-point map of `book` under the filter: the dates its target
    changed, and the target from each. Prices and averages are the ones known
    at the decision (both lagged one session by the caller)."""
    targets: dict[pd.Timestamp, dict[str, float]] = {}
    previous: dict[str, float] | None = None
    for t in dates:
        share = {
            k: trend_read(
                _at(decision_prices[k], t), [_at(moving_averages[w][k], t) for w in MA_WINDOWS]
            ).share
            for k in {*book, TREND_HAVEN} - {CASH}
        }
        haven = TREND_FALLBACK_HAVEN if share[TREND_HAVEN] >= 1.0 else TREND_HAVEN
        target: dict[str, float] = {}
        for k, w in book.items():
            moved = 0.0 if k == CASH else w * share[k]
            if w - moved:
                target[k] = target.get(k, 0.0) + w - moved
            if moved:
                target[haven] = target.get(haven, 0.0) + moved
        target = {k: round(v, 10) for k, v in target.items() if round(v, 10)}
        if target != previous:
            targets[t] = target
        previous = target
    return targets


def filtered_nav(
    book: Mapping[str, float],
    prices: Mapping[str, pd.Series],
    rf: pd.Series,
    cost_bps: float,
) -> pd.Series:
    """The filtered portfolio's NAV, from the first session every sleeve and the
    haven are priced with their longest average warm. Empty when that never
    happens."""
    tickers = sorted({*book, TREND_HAVEN} - {CASH})
    moving_averages = {
        w: {k: prices[k].rolling(w, min_periods=w).mean().shift(1) for k in tickers}
        for w in MA_WINDOWS
    }
    decision_prices = {k: prices[k].shift(1) for k in tickers}
    calendar = book_nav.priced_calendar(prices, tickers)
    longest = moving_averages[max(MA_WINDOWS)]
    if calendar.empty or any(longest[k].dropna().empty for k in tickers):
        return pd.Series(dtype=float)
    warm = max(longest[k].dropna().index[0] for k in tickers)
    calendar = calendar[calendar >= warm]
    if calendar.empty:
        return pd.Series(dtype=float)
    dates = book_nav.decision_dates(calendar, calendar[0].date(), calendar[-1].date(), "monthly")
    targets = filtered_targets(book, dates, decision_prices, moving_averages)
    executed = book_nav.executed_targets(targets, calendar)
    nav, _ = book_nav.shadow_book_nav(executed, prices, rf, cost_bps, calendar)
    return nav.dropna()


async def backfill_filtered_nav(
    db: InvestmentDB,
    portfolio_id: str,
    allocation: Mapping[str, float],
    window: int,
    cost_bps: float,
) -> ratios.NavBackfillResult:
    """Build and persist a filtered portfolio's NAV — the counterpart of
    `ratios.backfill_nav` for a static book, and called where it is."""
    book = {k: float(v) for k, v in allocation.items()}
    prices = {k: await ratios.load_price_usd(db, k) for k in {*book, TREND_HAVEN} - {CASH}}
    rf = await ratios.load_rf_daily(db)
    nav = filtered_nav(book, prices, rf, cost_bps)
    return await ratios.persist_nav(db, portfolio_id, nav, window)


async def backfill_seeded_nav(
    db: InvestmentDB,
    portfolio_id: str,
    allocation: Mapping[str, float],
    window: int,
    cost_bps: float,
) -> ratios.NavBackfillResult:
    """The NAV of a seeded portfolio that is not time-varying: filtered when it
    is in `TREND_FILTERED_PORTFOLIOS`, constant weights otherwise. The one
    choice both NAV builders (seed step 12, the weekly catch-up) make here."""
    if portfolio_id in TREND_FILTERED_PORTFOLIOS:
        return await backfill_filtered_nav(db, portfolio_id, allocation, window, cost_bps)
    return await ratios.backfill_nav(db, portfolio_id, allocation, window, cost_bps)
