"""The stack's trend filter on every static portfolio: run once, per
docs/SAME_RULES_TREND_FILTER.md."""

import asyncio
import json
from pathlib import Path

import pandas as pd

from investment.db.seed_data import PORTFOLIOS
from investment.db.sqlite import InvestmentDB
from investment.mechanical import ratios, replay
from investment.mechanical.market_signal import (
    BOOKS,
    COST_BPS,
    MA_WINDOWS,
    STACK_PORTFOLIO_ID,
    TREND_BASELINE_BOOK,
    TREND_BASELINE_PORTFOLIO_ID,
    TREND_FALLBACK_HAVEN,
    TREND_HAVEN,
    _at,
    load_series,
    run_trend_baseline,
    trend_read,
)

LIVE = Path.home() / "data/investment/investment.db"
HERE = Path(__file__).parent
STATIC = (
    "spy-USD",
    "all-weather-USD",
    "permanent-balanced",
    "barbell-defensive",
    "4s-balanced-defender",
    "momentum-macro-rotation",
)
CASH = ratios.CASH_TICKER
RANK_SESSIONS = 756


def filtered_targets(book, dates, prices, mas):
    """The overlay on every non-cash sleeve: `apply_trend_overlay`'s rule with
    the redirectable set widened to the whole book."""
    targets, previous = {}, None
    for t in dates:
        share = {
            k: trend_read(_at(prices[k].shift(1), t), [_at(mas[w][k], t) for w in MA_WINDOWS]).share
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


def arms(book, prices, rf, calendar):
    tickers = {*book, TREND_HAVEN} - {CASH}
    mas = {
        w: {k: prices[k].rolling(w, min_periods=w).mean().shift(1) for k in tickers}
        for w in MA_WINDOWS
    }
    warm = max(mas[max(MA_WINDOWS)][k].first_valid_index() for k in tickers)
    cal = calendar[calendar >= warm]
    for k in tickers:
        cal = cal[cal.isin(prices[k].dropna().index)]
    dates = replay.decision_dates(cal, cal[0].date(), cal[-1].date(), "monthly")
    filt = replay.executed_targets(filtered_targets(book, dates, prices, mas), cal)
    raw_nav, _ = replay.shadow_book_nav({dates[0]: book}, prices, rf, COST_BPS, cal)
    filt_nav, turnover = replay.shadow_book_nav(filt, prices, rf, COST_BPS, cal)
    return raw_nav.dropna(), filt_nav.dropna(), dates, turnover


def metrics(nav, rf):
    whole = replay.nav_metrics(nav, rf).as_map()
    last = replay.nav_metrics(nav.iloc[-RANK_SESSIONS:], rf).as_map()
    r = lambda x: None if x is None else round(x, 4)  # noqa: E731
    return {
        "from": str(nav.index[0].date()),
        **{k: r(v) for k, v in whole.items()},
        "sortino_3y": r(last["sortino"]),
        "calmar_3y": r(last["calmar"]),
    }


async def main() -> None:
    db = InvestmentDB(LIVE.with_name("same-rules-copy.db"))
    try:
        rf = await ratios.load_rf_daily(db)
        books = {p["id"]: p["allocation"] for p in PORTFOLIOS if p["id"] in STATIC}
        tickers = {k for b in books.values() for k in b} | {TREND_HAVEN, "SPY", "GLD"}
        prices = {k: await ratios.load_price(db, k) for k in tickers - {CASH}}
        s = await load_series(db)

        # Guard: SPY 60 / GLD 40 reproduces the control arm on the stack's calendar.
        base = BOOKS[TREND_BASELINE_BOOK]
        _, mine, dates, _ = arms(base, s.prices, s.rf, s.calendar)
        ref = await run_trend_baseline(db, start=dates[0].date(), end=dates[-1].date(), series=s)
        ref_nav = ref.nav.dropna()
        common = mine.index.intersection(ref_nav.index)
        gap = float(
            ((mine[common] / mine[common].iloc[0]) - (ref_nav[common] / ref_nav[common].iloc[0]))
            .abs()
            .max()
        )
        print("guard gap:", gap)
        if gap > 1e-9:
            raise SystemExit(
                f"guard: the widened overlay does not reproduce the control arm ({gap})"
            )

        calendar = pd.DatetimeIndex(
            sorted(set().union(*(p.dropna().index for p in prices.values())))
        )
        result = {}
        for pid, book in books.items():
            raw, filt, _, turnover = arms(book, prices, rf, calendar)
            result[pid] = {
                "raw": metrics(raw, rf),
                "filtered": metrics(filt, rf),
                "filtered_turnover": round(turnover, 2),
            }
            print(pid, json.dumps(result[pid]))
        for pid in (STACK_PORTFOLIO_ID, TREND_BASELINE_PORTFOLIO_ID):
            rows = await db.query(
                "SELECT ts AS date, nav FROM portfolio_nav WHERE portfolio_id=:p ORDER BY ts", p=pid
            )
            nav = pd.Series({pd.Timestamp(r["date"]): r["nav"] for r in rows})
            result[pid] = {"stored": metrics(nav, rf)}
            print(pid, json.dumps(result[pid]))
    finally:
        await db.close()
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "same_rules.json").write_text(json.dumps(result, indent=2))


asyncio.run(main())
