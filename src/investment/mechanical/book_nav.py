"""The NAV of a book whose target changes over time, and the clock that steps it.

Every rotating portfolio is priced here: the market-signal stack and its
control arm, AAAF-R, the Worker's own book and the trend-filtered static
portfolios. One engine, so a ranking compares strategies priced on one set of
conventions: monthly rebalance on the first trading day, cash at the bill rate,
ADR-010's cost per order, an order filled the session after its decision.

These functions lived in `replay.py` until 2026-12-13, beside the M6 replay of
the Dalio bridge they were first written for. The owner retired the bridge and
its defender that day ("our strategy and priorities have moved towards more
value"); the engine stayed, because everything that rotates was already priced
on it.
"""

import dataclasses
from collections.abc import Iterable, Mapping
from datetime import date
from typing import cast

import numpy as np
import pandas as pd

from investment.mechanical import backtests, ratios


def priced_calendar(
    prices: Mapping[str, pd.Series],
    tickers: Iterable[str],
) -> pd.DatetimeIndex:
    """The dates on which EVERY named non-cash ticker is priced.

    One implementation of "when can this basket be valued at all", because there
    are now three callers who must answer it identically: the market-signal
    stack's own trading calendar (`market_signal.stack_calendar`), the replay's
    static reference books (`compute_context`), and — by the same rule stated in
    a different place — `ratios.synthesize_nav`, which drops any date where a
    constituent is missing. Cash is skipped: it needs no price.

    An EMPTY result means "this basket cannot be priced" — some named sleeve has
    no series at all. An ALL-CASH basket constrains nothing and is the caller's
    to special-case: "no dates" and "every date" are opposite answers, and an
    empty index cannot tell them apart."""
    named = [t for t in tickers if t != ratios.CASH_TICKER]
    frames = {t: prices[t] for t in named if t in prices and not prices[t].empty}
    if not frames or len(frames) < len(named):
        return pd.DatetimeIndex([])
    frame = pd.DataFrame(dict(frames))
    return pd.DatetimeIndex(frame.sort_index().dropna(how="any").index)


def _refuse_unpriced_sleeves(
    targets: Mapping[pd.Timestamp, Mapping[str, float]],
    prices: Mapping[str, pd.Series],
) -> None:
    """Raise if a target holds a sleeve whose series has not STARTED by then.

    THE SILENT DEFECT THIS REPLACES (measured 2026-08-15, docs/V1_STRATEGY.md
    "The calendar, and the frozen sleeve"). The stepper below applies a sleeve's
    return only `if pd.notna(r)`, so a sleeve with no price on a date was carried
    FROZEN — no gain, no loss, not even the risk-free rate — while still counting
    in the NAV. On the live database that hit 17 of the market-signal stack's 418
    monthly decisions (1991-10-29 to 1993-02-01): the `credit-spread-wide-yield-
    curve-flat` book is 50% IWN, and IWN's proxy starts 1993-03-01. Half the
    book was a constant, and the record read it as a result.

    `db/seed_data.py` said of that proxy: "a book holding IWN starts 1993, which
    the ragged-start NAV synthesis handles". True of `ratios.synthesize_nav`,
    which indexes from the first date ALL constituents are priced — and false
    here, because this engine takes its calendar as an argument. A sentence that
    was true of the only engine that existed when it was written.

    NOT every NaN is this defect, which is why the check is a precondition on
    the TARGETS rather than a test inside the day loop: a mid-series gap (an
    instrument that did not trade on a day the calendar has) is legitimately a
    0% day, and freezing it there is correct. What cannot be right is holding a
    sleeve that does not yet exist."""
    for when, target in sorted(targets.items()):
        for ticker, weight in target.items():
            if ticker == ratios.CASH_TICKER or not weight:
                continue
            series = prices.get(ticker)
            # `first_valid_index` is typed as a broad scalar union by
            # pandas-stubs; on a price series indexed by dates it is a Timestamp.
            first = (
                None
                if series is None or series.empty
                else cast("pd.Timestamp | None", series.first_valid_index())
            )
            if first is None or first > when:
                raise ValueError(
                    f"shadow_book_nav: target dated {when.date()} holds {weight:g}% "
                    f"{ticker}, whose series starts "
                    f"{'never' if first is None else first.date()} — a sleeve that "
                    "does not exist yet cannot be held, and carrying it frozen is "
                    "what this refusal replaces"
                )


# ONE SESSION BETWEEN A DECISION AND ITS TRADE (owner, 2026-11-01). A decision
# dated D reads the close before D; `shadow_book_nav` applies a target dated D
# to D's own return, which is a trade at that very close. No order placed by
# hand can do that: the owner places it during D at the earliest. Priced that
# way the stack earned 0.62 pp a year less over 1977-2026 (0.83 since 1993,
# Sortino -0.13), the cost spread over 34 of 50 years
# (docs/V1_STRATEGY.md "When the order is placed").
EXECUTION_LAG_SESSIONS = 1


def executed_targets(
    targets: Mapping[pd.Timestamp, Mapping[str, float]], calendar: pd.DatetimeIndex
) -> dict[pd.Timestamp, Mapping[str, float]]:
    """Each target re-dated to the session its order is filled on,
    `EXECUTION_LAG_SESSIONS` after its decision: the date `shadow_book_nav`
    must price it on for every strategy whose target comes from a signal read
    at a close. A static book's rebalance reads nothing and keeps its date.

    A target decided on the calendar's last session is not executed yet and is
    left out: the series is priced up to its last close, and that order fills
    on the session after it."""
    executed: dict[pd.Timestamp, Mapping[str, float]] = {}
    for decided, target in sorted(targets.items()):
        i = int(calendar.searchsorted(decided)) + EXECUTION_LAG_SESSIONS
        if i < len(calendar):
            executed[calendar[i]] = target
    return executed


def shadow_book_nav(
    targets: Mapping[pd.Timestamp, Mapping[str, float]],
    prices: Mapping[str, pd.Series],
    rf: pd.Series,
    cost_bps: float,
    calendar: pd.DatetimeIndex,
) -> tuple[pd.Series, float]:
    """NAV of a book whose TARGET allocation changes over time, net of trade
    costs — `ratios.synthesize_nav`'s pinned conventions (constant target
    weights, monthly rebalance on the first trading day, cash accrues at
    `rf_daily`, NAV(t0)=100) generalized to a time-varying target.

    `targets` maps an effective date -> percent weights summing to 100; the
    earliest one seeds the book. `ratios.synthesize_nav` is the special case of
    a single target with `cost_bps=0`, which `test_shadow_book_matches_synthesize_nav`
    pins exactly — that equality is what keeps this stepper from drifting away
    from the M4-validated NAV engine rather than a shared code path (the engine
    is validated against Portfolio Visualizer's golden numbers; re-cutting it
    to be generic would put that validation at risk for no gain).

    COST MODEL (docs/TASKS.md Task 9.1 step 4): `cost = sum(|delta weight|) x
    replay_cost_bps` — the UN-halved sum, "= 2 x turnover; do NOT also x2",
    because the bps are charged per ORDER. A full switch (sum|delta| = 2.0)
    costs 2 x the rate — 46 bps at ADR-010's 23. Deltas are measured against the
    book's ACTUAL drifted weights, not its previous target: that is the trade the
    owner would really place. The monthly drift-rebalance is billed too since
    ADR-010 (it used to be free here, which understated a static book against a
    rotating one). TRADE FEES ONLY — taxes are deliberately out of scope (assume
    a tax-advantaged wrapper).

    Returns (nav, total_turnover) where turnover is the summed `sum|delta|/2`
    over every rebalance to a NEW target (monthly drift-rebalances are not
    counted: they are the baseline both arms pay)."""
    change_dates = sorted(targets)
    if not change_dates or len(calendar) < 2:
        return pd.Series(dtype=float), 0.0
    index = calendar[calendar >= change_dates[0]]
    if len(index) < 2:
        return pd.Series(dtype=float), 0.0
    _refuse_unpriced_sleeves(targets, prices)

    returns = {t: p.reindex(index).pct_change() for t, p in prices.items()}
    rf_aligned = rf.reindex(index).ffill().fillna(0.0)

    weights = _fractions(targets[change_dates[0]])
    non_cash = [t for t in weights if t != ratios.CASH_TICKER]
    sleeve: dict[str, float] = {t: weights[t] * 100.0 for t in non_cash}
    cash_value = weights.get(ratios.CASH_TICKER, 0.0) * 100.0

    nav = pd.Series(0.0, index=index)
    nav.iloc[0] = 100.0
    prev_period = index[0].to_period("M")
    pending = [d for d in change_dates[1:]]
    total_turnover = 0.0

    for i in range(1, len(index)):
        today = index[i]
        # Rebalancing happens BEFORE the day's own return is applied, on the
        # PREVIOUS day's total — `ratios.synthesize_nav`'s pinned sequencing
        # ("the portfolio enters the month already rebalanced", Portfolio
        # Visualizer's convention). Applying the return first and rebalancing
        # after silently drifts away from the M4-validated engine, which is what
        # `test_shadow_book_matches_synthesize_nav` exists to catch.
        total = sum(sleeve.values()) + cash_value

        # 1. a NEW target effective today (or on a skipped non-trading day)
        #    -> trade into it and pay the cost.
        due = [d for d in pending if d <= today]
        if due:
            for d in due:
                pending.remove(d)
            weights = _fractions(targets[due[-1]])
            actual = _actual_fractions(sleeve, cash_value, total)
            turnover_sum = sum(
                abs(weights.get(t, 0.0) - actual.get(t, 0.0)) for t in set(weights) | set(actual)
            )
            total_turnover += turnover_sum / 2.0
            total *= 1.0 - turnover_sum * cost_bps / 10_000.0
            non_cash = [t for t in weights if t != ratios.CASH_TICKER]
            sleeve = {t: weights[t] * total for t in non_cash}
            cash_value = weights.get(ratios.CASH_TICKER, 0.0) * total
            prev_period = today.to_period("M")

        # 2. monthly drift-rebalance to the STANDING target — BILLED since
        #    ADR-010. It used to be free, on the reasoning that "both arms pay
        #    it equally, so charging it would only add noise to A - B". True
        #    within the replay, false once the stack is RANKED against static
        #    books: there, the stack was the only row paying for its trades
        #    while six books rebalanced monthly for nothing. A rebalance is a
        #    real order either way, so it is billed either way.
        elif today.to_period("M") != prev_period:
            if cost_bps and total > 0:
                actual = _actual_fractions(sleeve, cash_value, total)
                traded = sum(
                    abs(weights.get(t, 0.0) - actual.get(t, 0.0))
                    for t in set(weights) | set(actual)
                )
                total *= 1.0 - traded * cost_bps / 10_000.0
            sleeve = {t: weights[t] * total for t in non_cash}
            cash_value = weights.get(ratios.CASH_TICKER, 0.0) * total
            prev_period = today.to_period("M")

        # 3. the day's return, on the (possibly just rebalanced) sleeves.
        for t in list(sleeve):
            r = returns[t].iloc[i] if t in returns else np.nan
            if pd.notna(r):
                sleeve[t] *= 1.0 + r
        cash_value *= 1.0 + rf_aligned.iloc[i]

        nav.iloc[i] = sum(sleeve.values()) + cash_value

    return nav, total_turnover


def _fractions(allocation: Mapping[str, float]) -> dict[str, float]:
    total = sum(allocation.values())
    return {t: w / total for t, w in allocation.items()} if total else {}


def _actual_fractions(
    sleeve: Mapping[str, float], cash_value: float, total: float
) -> dict[str, float]:
    if total <= 0:
        return {}
    actual = {t: v / total for t, v in sleeve.items()}
    if cash_value:
        actual[ratios.CASH_TICKER] = cash_value / total
    return actual


# -- pure core: metrics -----------------------------------------------------


@dataclasses.dataclass(frozen=True)
class NavMetrics:
    cagr: float | None
    sortino: float | None
    calmar: float | None
    max_drawdown: float | None

    def as_map(self) -> dict[str, float | None]:
        return dataclasses.asdict(self)


def nav_metrics(nav: pd.Series, rf: pd.Series) -> NavMetrics:
    """Whole-window CAGR/sortino/calmar/max_drawdown as decimal fractions
    (docs/DATA_MODELS.md replay_report: "each: cagr, sortino, calmar,
    max_drawdown — decimal fractions"), reusing `backtests.period_metrics` so
    the replay's headline numbers come out of the same pinned formulas as every
    other measurement in the system (CLAUDE.md: "two implementations must
    produce the same numbers")."""
    if len(nav) < 2:
        return NavMetrics(None, None, None, None)
    period = backtests.period_metrics(nav, rf.reindex(nav.index).ffill())
    return NavMetrics(
        cagr=ratios.cagr(nav),
        sortino=period.sortino_rolling,
        calmar=period.calmar_rolling,
        max_drawdown=period.max_drawdown,
    )


# The three stress windows M8b names (docs/MILESTONES.md M8b Definition of
# Verified: "at 2008 / 2020 / stagflation"), sampled MONTHLY — 21 decision dates
# in total, which is the "≈20 LLM runs" the milestone budgets for.
#
# WHY THESE AND NOT A UNIFORM SAMPLE. An agentic run costs real money per date,
# so the dates have to earn their place: a screen that asks "would this agent
# have coped?" learns most where coping was hard and least in a calm quarter. The
# three windows are the regime transitions the corpus was written about — a
# credit crisis, a liquidity shock, an inflation shock — and each opens BEFORE
# the break so the run includes the decision not to act yet.
#
# WHY NOTHING BEFORE 2008. Measured on the live corpus over 139 quarterly dates:
# 20% of quarters have ZERO invariant citable under UC8-B gate 6, and they are
# massed on 1992-2002 (disinflation, a positive curve, and `gold_10y_dev` has no
# data before 1998-06). At those dates every Worker reallocation dies on gate 6
# for want of an ACTIVE invariant, so A' == A tells us nothing about the Worker
# and the run would have paid for an uninterpretable answer. All three windows
# below carry 2 citable invariants.
EPISODES: tuple[tuple[str, date, date], ...] = (
    ("global-financial-crisis", date(2008, 7, 1), date(2009, 1, 31)),
    ("covid-crash", date(2020, 1, 1), date(2020, 7, 31)),
    ("inflation-shock", date(2022, 1, 1), date(2022, 7, 31)),
)


def decision_dates(
    calendar: pd.DatetimeIndex, start: date, end: date, cadence: str
) -> list[pd.Timestamp]:
    """The simulated clock (docs/TASKS.md Task 9.4 "(a) a SIMULATED clock
    stepping `cadence` over [start,end]"). Anchored on the trading calendar:
    every week that is a trading day, or the first trading day of the week
    when Monday is a holiday — the live chain's Monday cadence, which is what
    the replay accelerates.

    `quarterly` exists to measure the cadence OPEN #2 needs (docs/V1_STRATEGY.md:
    the Swiss Circular-36 6-month safe harbour wants longer holdings). Faber's
    rebalancing evidence — monthly vs never differs by <0.50%/yr — says slowing
    a STATIC rebalance is nearly free; it says nothing about slowing a SIGNAL,
    which is why this is measured rather than assumed.

    `episodes` is M8b's cost-bounded cadence: the monthly dates inside the three
    stress windows above, intersected with [start, end] so the caller still owns
    the outer bounds. It is the one cadence that is not a fixed step — an agentic
    date costs an LLM call, so they are spent where the answer is informative
    (see `EPISODES`)."""
    window = calendar[(calendar >= pd.Timestamp(start)) & (calendar <= pd.Timestamp(end))]
    if window.empty:
        return []
    if cadence == "episodes":
        dates: list[pd.Timestamp] = []
        for _name, opens, closes in EPISODES:
            span = window[(window >= pd.Timestamp(opens)) & (window <= pd.Timestamp(closes))]
            if not span.empty:
                frame = pd.Series(span, index=span)
                dates += [pd.Timestamp(d) for d in frame.resample("ME").first().dropna()]
        return sorted(dates)
    frame = pd.Series(window, index=window)
    freq = {"weekly": "W", "monthly": "ME", "quarterly": "QE"}[cadence]
    return [pd.Timestamp(d) for d in frame.resample(freq).first().dropna()]
