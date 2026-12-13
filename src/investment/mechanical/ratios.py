"""NAV engine (docs/TASKS.md Phase 5bis `ratios.py`; pinned formulas in
docs/DATA_MODELS.md "Calculation conventions") — synthesizes PortfolioNAV per
the pinned conventions and values Portfolios (UC6).

Split the same way as `market/regime.py`: a PURE core (no I/O, directly
unit-testable against hand-computed golden numbers — docs/MILESTONES.md M4
"golden numbers vs an external source") and a thin async DB layer.
`backfill_nav` is the catch-up/UC0-step-12 WRITER (the only function that
appends to `portfolio_nav`); `value_portfolios` is the UC6 READER — it never
appends TS rows (docs/USE_CASES.md UC6: "PortfolioNAV TS is written by the
Monday 08:00 catch-up job only — UC6 reads it, it does not append").
"""

import dataclasses
import logging
import math
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, cast

import numpy as np
import pandas as pd

from investment.db.sqlite import InvestmentDB

logger = logging.getLogger(__name__)

ALL_WEATHER_ID = "all-weather-USD"
CASH_TICKER = "cash"
RF_TICKER = "^IRX"

# THE trading cost rate, in basis points PER SIDE — the one rate every NAV in
# the system is charged at since ADR-010, so that any two portfolios can be
# compared. `shadow_book_nav` and `synthesize_nav` both charge
# `sum|dW| x bps` with bps per SIDE, so a full switch (sum|dW| = 2.0) costs
# 2 x bps.
#
# 23 bps = Saxo's actual per-order commission on the owner's account
# (owner-supplied, 2026-08-02). No FX component: every portfolio in this system
# is USD-denominated and held in a USD account, so the CHF conversion the
# earlier estimate worried about does not occur on a rebalance.
#
# This replaces two disagreeing guesses. The stack ran at `COST_BPS = 20` per
# side while `system_thresholds.replay_cost_bps` said 10, and
# docs/V1_STRATEGY.md claimed "20 bps/rotation" — i.e. 10 per side — so the
# stack was paying double its own documented assumption while every static book
# paid nothing at all. One measured rate now bills all of them.
TRADING_COST_BPS = 23.0
TRADING_DAYS_PER_YEAR = 252
# 252/52 rounded — converts a threshold expressed in WEEKS (e.g.
# proposal_outcome_weeks) into the trading-day windows the rolling_* helpers
# take.
TRADING_DAYS_PER_WEEK = 5
# THE FEWEST SESSIONS OF RECORD A PORTFOLIO'S ANNUALIZED RATIOS ARE STORED ON —
# one quarter (owner, 2026-12-06, on the Worker's proposal
# inn-01M8K77BTRESPVNPHZS6MP4EKV). Two weeks of the Worker's book read Sortino
# -5.15 on 2026-12-06 and five sessions gave a Calmar of 5.5 on 2026-11-29: a
# few days scaled to a year say nothing. Applied in `persist_nav`, the one door
# every portfolio's series passes, so the digest, the mail, the dashboard and the
# Worker all read NULL ("warming up") together. Not in the rolling_* functions:
# those also serve windows a caller chose short on purpose (a proposal scored at
# +12 weeks, a backtest period), which a floor there would empty.
MIN_ANNUALIZED_OBS = 63
# A plain float (not np.sqrt(TRADING_DAYS_PER_YEAR)): multiplying a Series by
# a numpy scalar defeats pandas-stubs' overload resolution and mypy --strict
# reports "Returning Any" on every rolling_* function below.
_ANNUALIZATION = math.sqrt(TRADING_DAYS_PER_YEAR)

# docs/DATA_MODELS.md "Calculation conventions" return_3m/6m/1y/3y/5y windows,
# calendar days.
RETURN_WINDOWS_DAYS: dict[str, int] = {
    "return_3m": 91,
    "return_6m": 182,
    "return_1y": 365,
    "return_3y": 1095,
    "return_5y": 1826,
}

# -- pure core -------------------------------------------------------------


def rf_daily(irx_level: pd.Series) -> pd.Series:
    """`rf_daily = (1 + IRX_level/100)^(1/252) - 1` (latest available ^IRX)."""
    return (1.0 + irx_level / 100.0) ** (1.0 / TRADING_DAYS_PER_YEAR) - 1.0


def _normalize_weights(allocation: Mapping[str, float]) -> dict[str, float]:
    """`allocation` MAPs are percent weights summing to 100 (DATA_MODELS.md
    'Units convention'); ALL_WEATHER_BENCHMARK is already fractions summing
    to 1. Normalizing by the sum (not a hardcoded /100) makes `synthesize_nav`
    agnostic to which convention the caller used."""
    total = sum(allocation.values())
    return {ticker: weight / total for ticker, weight in allocation.items()}


def synthesize_nav(
    weights: Mapping[str, float],
    prices: Mapping[str, pd.Series],
    rf: pd.Series,
    cost_bps: float = 0.0,
) -> pd.Series:
    """docs/DATA_MODELS.md 'Calculation conventions' NAV synthesis: constant
    target weights, rebalanced monthly on the first trading day of each
    month, cash sleeve accrues daily at `rf_daily`, `NAV(t0)=100`. `weights`
    must be normalized fractions (see `_normalize_weights`); `prices` covers
    every non-'cash' key of `weights`. Returns a NAV series indexed from the
    first date ALL non-cash constituents have a price (docs/TASKS.md Task
    1ter.7 item 4) — empty if that never happens.

    Rebalance convention: on the first trading day of a new month, sleeves
    are reset to target weights of the PREVIOUS day's total BEFORE that
    day's own return is applied — i.e. the portfolio enters the month
    already rebalanced (Portfolio Visualizer's convention); this is a
    judgment call where the spec is silent on rebalance-day sequencing
    (CLAUDE.md 'state assumptions explicitly').

    `cost_bps` charges each monthly rebalance `sum(|delta weight|) x bps` —
    the SAME per-side formula `replay.shadow_book_nav` uses, deltas measured
    against the DRIFTED actual weights, i.e. the trade really placed. Owner
    decision 2026-08-02 (ADR-010): a static book's monthly rebalance is a real
    trade and must be billed, because otherwise the only portfolio in the
    ranking paying its costs is the market-signal stack, and it would be judged
    against six books trading for free. Defaults to 0.0 — the un-costed engine
    is still what `test_shadow_book_matches_synthesize_nav` pins against
    `shadow_book_nav(cost_bps=0)`, and the M4 Portfolio-Visualizer validation
    was performed gross."""
    non_cash = [t for t in weights if t != CASH_TICKER]
    if non_cash:
        price_df = pd.concat({t: prices[t] for t in non_cash}, axis=1, sort=False).sort_index()
        price_df = price_df.dropna(how="any")
    else:
        price_df = pd.DataFrame(index=rf.index[:0])
    if price_df.empty:
        return pd.Series(dtype=float)

    index = price_df.index
    returns = price_df.pct_change()
    rf_aligned = rf.reindex(index).ffill()
    cash_weight = weights.get(CASH_TICKER, 0.0)

    nav = pd.Series(0.0, index=index)
    nav.iloc[0] = 100.0
    sleeve = {t: weights[t] * 100.0 for t in non_cash}
    cash_value = cash_weight * 100.0
    prev_period = index[0].to_period("M")

    for i in range(1, len(index)):
        period = index[i].to_period("M")
        if period != prev_period:
            total_prev = sum(sleeve.values()) + cash_value
            if cost_bps and total_prev > 0:
                drifted = {t: v / total_prev for t, v in sleeve.items()}
                drifted[CASH_TICKER] = cash_value / total_prev
                traded = sum(
                    abs(weights.get(t, 0.0) - drifted.get(t, 0.0))
                    for t in set(weights) | set(drifted)
                )
                total_prev *= 1.0 - traded * cost_bps / 10_000.0
            sleeve = {t: weights[t] * total_prev for t in non_cash}
            cash_value = cash_weight * total_prev
            prev_period = period
        for t in non_cash:
            r = returns[t].iloc[i]
            if pd.notna(r):
                sleeve[t] *= 1.0 + r
        cash_value *= 1.0 + rf_aligned.iloc[i]
        nav.iloc[i] = sum(sleeve.values()) + cash_value

    return nav


def daily_returns(nav: pd.Series) -> pd.Series:
    """`NAV(t)/NAV(t-1) - 1`."""
    return nav.pct_change()


def rolling_sharpe(returns: pd.Series, rf: pd.Series, window: int) -> pd.Series:
    """`mean(r - rf_daily) / std(r - rf_daily, ddof=1) * sqrt(252)`.
    `min_periods=2` (not `window`): "if history < 756d, use all available
    history" (DATA_MODELS.md) — pandas' own growing-then-fixed rolling
    window already implements exactly that."""
    excess = returns - rf.reindex(returns.index).ffill()
    mean = excess.rolling(window, min_periods=2).mean()
    std = excess.rolling(window, min_periods=2).std(ddof=1)
    return mean / std * _ANNUALIZATION


def rolling_sortino(returns: pd.Series, rf: pd.Series, window: int) -> pd.Series:
    """`mean(r - rf_daily) / downside_dev * sqrt(252)`,
    `downside_dev = sqrt(mean(min(0, r - rf_daily)^2))` (MAR = rf)."""
    excess = returns - rf.reindex(returns.index).ffill()
    downside_sq = excess.clip(upper=0.0) ** 2
    # `** 0.5`, not `np.sqrt(...)`: a numpy ufunc on a Series defeats
    # pandas-stubs' overload resolution the same way as the annualization
    # constant above (see `_ANNUALIZATION`).
    downside_dev = downside_sq.rolling(window, min_periods=2).mean() ** 0.5
    mean = excess.rolling(window, min_periods=2).mean()
    return mean / downside_dev * _ANNUALIZATION


def rolling_volatility(returns: pd.Series, window: int) -> pd.Series:
    """`std(r, ddof=1) * sqrt(252)`."""
    return returns.rolling(window, min_periods=2).std(ddof=1) * _ANNUALIZATION


def rolling_max_drawdown(nav: pd.Series, window: int) -> pd.Series:
    """`min(NAV/cummax(NAV) - 1)` WITHIN the trailing window."""

    def _mdd(x: np.ndarray) -> float:
        cummax = np.maximum.accumulate(x)
        return float((x / cummax - 1.0).min())

    return nav.rolling(window, min_periods=1).apply(_mdd, raw=True)


def rolling_calmar(nav: pd.Series, max_drawdown: pd.Series, window: int) -> pd.Series:
    """`((NAV_end/NAV_start)^(252/window_days) - 1) / |max_drawdown|`,
    `window_days` = the ACTUAL observation count in the trailing window (may
    be < `window` early in the series)."""

    def _annualized_return(x: np.ndarray) -> float:
        n = len(x)
        if n < 2 or x[0] == 0:
            return float("nan")
        return float((x[-1] / x[0]) ** (TRADING_DAYS_PER_YEAR / n) - 1.0)

    annualized = nav.rolling(window, min_periods=2).apply(_annualized_return, raw=True)
    return annualized / max_drawdown.abs()


def cagr(nav: pd.Series) -> float | None:
    """`(NAV_end/NAV_start)^(252/n) - 1` on the WHOLE series' observation
    count — the since-inception counterpart to `rolling_calmar`'s windowed
    numerator, so CAGR and the reported Calmar cannot tell different stories
    about the same book. Moved here from `replay._cagr` (2026-08-18, the
    Ranking page's CAGR column) rather than imported from there: `replay.py`
    already imports THIS module, so the reverse import would be circular —
    and the formula was already reaching into `ratios.flt`/
    `ratios.TRADING_DAYS_PER_YEAR`, i.e. it belonged here from the start."""
    n = len(nav)
    if n < 2 or nav.iloc[0] == 0:
        return None
    return flt((nav.iloc[-1] / nav.iloc[0]) ** (TRADING_DAYS_PER_YEAR / n) - 1.0)


def rolling_total_return(nav: pd.Series, window: int) -> pd.Series:
    """Simple cumulative return over the trailing window — used for
    `vs_benchmark` (TASKS.md: "portfolio total_return - ALL_WEATHER_BENCHMARK
    total_return over the same window")."""

    def _total(x: np.ndarray) -> float:
        return float(x[-1] / x[0] - 1.0) if x[0] != 0 else float("nan")

    return nav.rolling(window, min_periods=2).apply(_total, raw=True)


def cumulative_return(nav: pd.Series, as_of: pd.Timestamp, calendar_days: int) -> float | None:
    """`NAV(t)/NAV(t-Nd) - 1` on a calendar window, nearest previous trading
    day (docs/DATA_MODELS.md). `None` if no observation exists that far
    back — "missing data" here means insufficient history, not a gap to
    forward-fill."""
    target = as_of - pd.Timedelta(days=calendar_days)
    eligible = nav.index[nav.index <= target]
    if eligible.empty:
        return None
    start_nav = nav.loc[eligible[-1]]
    end_nav = nav.loc[as_of]
    if start_nav == 0:
        return None
    return float(end_nav / start_nav - 1.0)


def flt(value: Any) -> float | None:
    """NaN-safe float coercion — shared by every mechanical module that reads
    a `.iloc[-1]` off a pandas Series (which is `np.float64`, not `float`,
    and may be NaN rather than a clean missing marker)."""
    if value is None:
        return None
    f = float(value)
    return None if np.isnan(f) else f


# -- async DB layer (writer path — agent-only, ADR-004/ADR-005) ------------


@dataclasses.dataclass(frozen=True)
class NavBackfillResult:
    portfolio_id: str
    rows_written: int
    start_date: str | None


@dataclasses.dataclass(frozen=True)
class PortfolioValuation:
    portfolio_id: str
    sharpe_rolling: float | None
    sortino_rolling: float | None
    calmar_rolling: float | None
    max_drawdown: float | None
    volatility: float | None
    cagr: float | None
    return_3m: float | None
    return_6m: float | None
    return_1y: float | None
    return_3y: float | None
    return_5y: float | None


async def _price_series(db: InvestmentDB, ticker: str) -> pd.Series:
    rows = await db.query(
        "SELECT ts, level FROM market_data WHERE ticker = :t AND level IS NOT NULL ORDER BY ts",
        t=ticker,
    )
    if not rows:
        return pd.Series(dtype=float)
    idx = pd.DatetimeIndex([r["ts"] for r in rows])
    return pd.Series([r["level"] for r in rows], index=idx, dtype=float)


async def _rf_daily_series(db: InvestmentDB) -> pd.Series:
    return rf_daily(await _price_series(db, RF_TICKER))


async def load_price(db: InvestmentDB, ticker: str) -> pd.Series:
    """Public wrapper around `_price_series` — the raw `level` column, for
    other mechanical modules (backtests.py benchmark-class construction)."""
    return await _price_series(db, ticker)


# The FX series that turns a price quoted in another currency into dollars, as
# the number of dollars one unit of that currency buys. USD end to end (owner,
# 2026-08-08): a portfolio holding a fund quoted in euros is valued in dollars.
USD_PER_UNIT: dict[str, str] = {"EUR": "DEXUSEU"}


async def load_price_usd(db: InvestmentDB, ticker: str) -> pd.Series:
    """`load_price` in dollars. A ticker quoted in another currency is multiplied
    by the latest FX rate known on each of its dates; the days before the FX
    series starts are dropped rather than guessed.

    The FX row is dated when it was published (ADR-003), a week or so after the
    rate it carries, so a converted daily return mixes today's price with a rate
    a few days old. Over the monthly cadence the filter decides on, that shifts
    timing by days, not level."""
    price = await _price_series(db, ticker)
    rows = await db.query("SELECT currency FROM allowed_tickers WHERE ticker = :t", t=ticker)
    currency = str(rows[0]["currency"]) if rows else "USD"
    if currency == "USD" or price.empty:
        return price
    if currency not in USD_PER_UNIT:
        raise ValueError(f"{ticker} is quoted in {currency}, which no FX series converts")
    fx = await _price_series(db, USD_PER_UNIT[currency])
    rate = fx.reindex(fx.index.union(price.index)).ffill().reindex(price.index)
    return (price * rate).dropna()


async def load_rf_daily(db: InvestmentDB) -> pd.Series:
    """Public wrapper around `_rf_daily_series`."""
    return await _rf_daily_series(db)


async def load_nav(db: InvestmentDB, portfolio_id: str) -> pd.Series:
    """Public wrapper around `_load_nav_column` — the already-backfilled
    `portfolio_nav.nav` series, for other mechanical modules."""
    return await _load_nav_column(db, portfolio_id, "nav")


async def _load_nav_column(db: InvestmentDB, portfolio_id: str, column: str) -> pd.Series:
    rows = await db.query(
        f"SELECT ts, {column} AS v FROM portfolio_nav WHERE portfolio_id = :pid "
        "AND v IS NOT NULL ORDER BY ts",
        pid=portfolio_id,
    )
    if not rows:
        return pd.Series(dtype=float)
    idx = pd.DatetimeIndex([r["ts"] for r in rows])
    return pd.Series([r["v"] for r in rows], index=idx, dtype=float)


def _nav_rows(portfolio_id: str, currency: str, frame: pd.DataFrame) -> list[dict[str, Any]]:
    df = frame.astype(object).where(pd.notna(frame), None)
    # pandas-stubs types to_dict("records") keys as Hashable (the general
    # case); every column here is a plain string.
    records = cast("list[dict[str, Any]]", df.to_dict("records"))
    return [
        {"portfolio_id": portfolio_id, "currency": currency, "ts": ts.date().isoformat(), **record}
        for ts, record in zip(df.index, records, strict=True)
    ]


async def _vs_benchmark(
    db: InvestmentDB, portfolio_id: str, nav: pd.Series, window: int
) -> pd.Series:
    if portfolio_id == ALL_WEATHER_ID:
        return pd.Series(np.nan, index=nav.index)
    benchmark_nav = await _load_nav_column(db, ALL_WEATHER_ID, "nav")
    if benchmark_nav.empty:
        return pd.Series(np.nan, index=nav.index)
    portfolio_total = rolling_total_return(nav, window)
    benchmark_total = rolling_total_return(benchmark_nav.reindex(nav.index).ffill(), window)
    return portfolio_total - benchmark_total


async def backfill_nav(
    db: InvestmentDB,
    portfolio_id: str,
    allocation: Mapping[str, float],
    window: int,
    cost_bps: float = 0.0,
) -> NavBackfillResult:
    """UC0 step 12 / Monday 08:00 catch-up writer. Idempotent (`append_ts_batch`
    is INSERT OR REPLACE). The ALL_WEATHER_BENCHMARK series (`portfolio_id=
    ALL_WEATHER_ID`) must be backfilled BEFORE any real portfolio so
    `vs_benchmark` can read it back — enforced by caller ordering
    (`seed._seed_portfolio_nav`), not here."""
    nav = await allocation_nav(db, allocation, cost_bps)
    return await persist_nav(db, portfolio_id, nav, window)


async def allocation_nav(
    db: InvestmentDB, allocation: Mapping[str, float], cost_bps: float
) -> pd.Series:
    """The NAV of `allocation` held at constant weights (`synthesize_nav`), on
    the stored prices in dollars."""
    weights = _normalize_weights(allocation)
    non_cash = [t for t in weights if t != CASH_TICKER]
    prices = {t: await load_price_usd(db, t) for t in non_cash}
    return synthesize_nav(weights, prices, await _rf_daily_series(db), cost_bps)


_ANNUALIZED_RATIOS = ["sharpe_rolling", "sortino_rolling", "calmar_rolling"]


async def persist_nav(
    db: InvestmentDB, portfolio_id: str, nav: pd.Series, window: int
) -> NavBackfillResult:
    """Derive the pinned rolling indicators over an ALREADY-BUILT NAV series and
    write the `portfolio_nav` rows.

    Split out of `backfill_nav` because a NAV can be built two ways and only one
    of them fits constant weights. `synthesize_nav` rebalances to a FIXED target
    every month, which cannot represent the market-signal stack: the stack's
    target changes with the signal and with the trend overlay, so its series comes
    from `replay.shadow_book_nav` (a change-point map) instead. Everything AFTER
    the series is built must stay identical for both, or the stack would be
    ranked on indicators computed differently from every row it is ranked
    against — which is exactly the unfair comparison persisting it is meant to
    end. One function, one set of formulas, two producers."""
    if nav.empty:
        return NavBackfillResult(portfolio_id, 0, None)
    rf = await _rf_daily_series(db)
    returns = daily_returns(nav)
    max_drawdown = rolling_max_drawdown(nav, window)
    frame = pd.DataFrame(
        {
            "nav": nav,
            "daily_return": returns,
            "sharpe_rolling": rolling_sharpe(returns, rf, window),
            "sortino_rolling": rolling_sortino(returns, rf, window),
            "calmar_rolling": rolling_calmar(nav, max_drawdown, window),
            "drawdown": max_drawdown,
            "vs_benchmark": await _vs_benchmark(db, portfolio_id, nav, window),
        }
    )
    frame.loc[frame.index[:MIN_ANNUALIZED_OBS], _ANNUALIZED_RATIOS] = float("nan")
    rows = _nav_rows(portfolio_id, "USD", frame)
    await db.append_ts_batch("portfolio_nav", rows)
    # PRUNE THE HEAD THIS REBUILD NO LONGER COVERS. The write is INSERT OR
    # REPLACE, so a series that now STARTS LATER than a previous run's leaves
    # the older rows behind — and they are not merely stale, they are a
    # different series: every NAV is indexed to 100 at its own first date, so
    # the join would show a fabricated jump back to 100 and every window
    # spanning it would measure a move nobody made.
    #
    # Real as of 2026-08-15: the market-signal stack's calendar moved from
    # 1991-10-29 to 1993-11-01 (`market_signal.stack_calendar`), leaving ~500
    # rows of a walk that priced a frozen IWN sleeve.
    #
    # THE HEAD ONLY, never the tail. A run that ends EARLY is a data outage —
    # `alerts.signal_freshness_alert` reports it — and deleting on that signal
    # would let one bad fetch erase good history. Truncation at the front is a
    # deliberate change of what the series IS; truncation at the back is a
    # symptom.
    #
    # AND IT IS LOGGED, because this function cannot tell a deliberate head from
    # an accidental one. A constituent whose fetch came back truncated makes the
    # synthesized NAV start later, and this would then delete real history — the
    # loss is recoverable (the series is wholly derived, so the next good run
    # rebuilds it) but a WEEK of rankings would read return_3y/5y off a stump. A
    # span guard cannot separate the two cases: the legitimate one that prompted
    # this — the stack's calendar moving to 1993-11-01 — is itself a shortening.
    # So the deletion is never silent, and the log line is what makes an
    # unexpected one findable (CLAUDE.md: "a bound whose consumption is not
    # logged cannot be re-derived").
    first = nav.index[0].date().isoformat()
    pruned = await db.query(
        "SELECT COUNT(*) AS n FROM portfolio_nav WHERE portfolio_id = :pid AND ts < :first",
        pid=portfolio_id,
        first=first,
    )
    if pruned and int(pruned[0]["n"]):
        logger.warning(
            "%s: NAV now starts %s — pruning %d earlier row(s) of a series indexed to a "
            "different base date",
            portfolio_id,
            first,
            int(pruned[0]["n"]),
        )
        await db.command(
            "DELETE FROM portfolio_nav WHERE portfolio_id = :pid AND ts < :first",
            pid=portfolio_id,
            first=first,
        )
    return NavBackfillResult(portfolio_id, len(rows), first)


def _warn_on_split_as_of(latest_ts: Mapping[str, str]) -> None:
    """Log the portfolios whose newest NAV row predates the newest one in the
    batch — the signature of a NAV producer running after this reader.

    Names the ids and the lag rather than counting them: the whole reason the
    original defect survived seventeen days is that the two dates were never put
    side by side anywhere a reader would see them (CLAUDE.md — "a bound whose
    consumption is not logged cannot be re-derived")."""
    if not latest_ts:
        return
    newest = max(latest_ts.values())
    behind = sorted((ts, pid) for pid, ts in latest_ts.items() if ts < newest)
    if behind:
        logger.warning(
            "valuation as-of split: newest NAV is %s but %s — the ranking that "
            "reads these indicators will compare portfolios across dates",
            newest,
            ", ".join(f"{pid} ends {ts}" for ts, pid in behind),
        )


async def value_portfolios(db: InvestmentDB, window: int) -> list[PortfolioValuation]:
    """UC6 — reads the latest PortfolioNAV row per enabled Portfolio (never
    appends), derives `volatility` and cumulative `return_*` from the
    already-persisted daily_return/nav series, and updates each Portfolio
    vertex's indicator fields. Appends ONE ValuationEvent for the batch,
    BEFORE the vertex updates (CLAUDE.md 'EventLog' rule).

    EVERY ENABLED PORTFOLIO MUST VALUE ON THE SAME DATE, and this WARNS when they
    do not (`_warn_on_split_as_of`). Nothing here can enforce it — the rule is an
    ordering property of the caller, not of this function — but a valuation that
    silently mixes as-of dates produces a ranking that compares portfolios across
    different days, which is what happened between 2026-08-13 and 2026-08-30:
    `seed_data.TIME_VARYING_PORTFOLIOS` had their NAV written by steps that ran
    AFTER this one, so `ms-stack` was ranked on a NAV row nine days older than
    every static portfolio's. It warns rather than raises because a producer is
    allowed to skip — `momentum_minvar.run_aaaf_r_cycle` deliberately warns and
    skips on a missing series rather than abort the owner's weekly chain, and
    turning its skip into a chain abort here would defeat that contract."""
    portfolio_rows = await db.query("SELECT id FROM portfolio WHERE enabled = 1")

    latest_ts: dict[str, str] = {}
    valuations: list[PortfolioValuation] = []
    for row in portfolio_rows:
        portfolio_id = str(row["id"])
        ts_rows = await db.query(
            "SELECT ts, nav, daily_return, sharpe_rolling, sortino_rolling, calmar_rolling, "
            "drawdown FROM portfolio_nav WHERE portfolio_id = :pid ORDER BY ts",
            pid=portfolio_id,
        )
        if not ts_rows:
            continue
        idx = pd.DatetimeIndex([r["ts"] for r in ts_rows])
        nav = pd.Series([r["nav"] for r in ts_rows], index=idx, dtype=float)
        returns = pd.Series([r["daily_return"] for r in ts_rows], index=idx, dtype=float)
        latest = ts_rows[-1]
        as_of = idx[-1]
        latest_ts[portfolio_id] = str(latest["ts"])
        volatility = rolling_volatility(returns, window).iloc[-1]

        valuations.append(
            PortfolioValuation(
                portfolio_id=portfolio_id,
                sharpe_rolling=flt(latest["sharpe_rolling"]),
                sortino_rolling=flt(latest["sortino_rolling"]),
                calmar_rolling=flt(latest["calmar_rolling"]),
                max_drawdown=flt(latest["drawdown"]),
                volatility=flt(volatility),
                cagr=cagr(nav),
                **{
                    field: cumulative_return(nav, as_of, days)
                    for field, days in RETURN_WINDOWS_DAYS.items()
                },
            )
        )

    if not valuations:
        return []

    _warn_on_split_as_of(latest_ts)

    async with db.transaction():
        await db.append_event(
            type="ValuationEvent",
            source_uc="UC6",
            source_id=None,
            payload={"portfolios": [dataclasses.asdict(v) for v in valuations]},
        )
        now = datetime.now(UTC).isoformat()
        for v in valuations:
            await db.command(
                "UPDATE portfolio SET sharpe_rolling = :sharpe, sortino_rolling = :sortino, "
                "calmar_rolling = :calmar, max_drawdown = :mdd, volatility = :vol, cagr = :cagr, "
                "return_3m = :r3m, return_6m = :r6m, return_1y = :r1y, return_3y = :r3y, "
                "return_5y = :r5y, updated_at = :now WHERE id = :id",
                sharpe=v.sharpe_rolling,
                sortino=v.sortino_rolling,
                calmar=v.calmar_rolling,
                mdd=v.max_drawdown,
                vol=v.volatility,
                cagr=v.cagr,
                r3m=v.return_3m,
                r6m=v.return_6m,
                r1y=v.return_1y,
                r3y=v.return_3y,
                r5y=v.return_5y,
                now=now,
                id=v.portfolio_id,
            )

    return valuations
